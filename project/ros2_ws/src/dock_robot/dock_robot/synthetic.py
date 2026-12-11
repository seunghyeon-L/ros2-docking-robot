"""2D 기하: 충전대 모양, 빔 그리기(raycast), 시험용 가짜 장면·스캔.

V자 인식(검증 단계), 시험(test/), 가짜 스캔 노드(fake_scan_pub)가 같이 씀.

충전대 모양 (12/12 결정, 시뮬레이터와 같음, 값은 파라미터):
  충전대 좌표계 = 판 가운데가 원점, +x = 판에서 로봇 쪽으로 나오는 충전대 축.
  판:     (0, -w/2) ~ (0, +w/2)                       w = plate_width (0.08 m)
  왼 팔:  (0, +w/2) ~ (L cos h, +w/2 + L sin h)       L = arm_length (0.20 m)
  오른팔: (0, -w/2) ~ (L cos h, -w/2 - L sin h)       h = half_opening_deg (60도, 두 팔 사이 120도)
"""
import math

import numpy as np

PLATE_WIDTH = 0.08
ARM_LENGTH = 0.20
HALF_OPENING_DEG = 60.0


def _rot(x, y, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return c * x - s * y, s * x + c * y


def transform_segments(local, cx, cy, yaw):
    """(M,4) 선분 [x1,y1,x2,y2]를 회전 yaw, 이동 (cx, cy)."""
    local = np.asarray(local, dtype=np.float64).reshape(-1, 4)
    c, s = math.cos(yaw), math.sin(yaw)
    out = np.empty_like(local)
    for k in (0, 2):
        x, y = local[:, k], local[:, k + 1]
        out[:, k] = cx + c * x - s * y
        out[:, k + 1] = cy + s * x + c * y
    return out


def dock_local(plate_width=PLATE_WIDTH, arm_length=ARM_LENGTH, half_opening_deg=HALF_OPENING_DEG):
    """충전대 좌표계의 선분 3개: [판, 왼 팔, 오른팔]."""
    h = math.radians(half_opening_deg)
    w2 = plate_width / 2.0
    ex, ey = arm_length * math.cos(h), arm_length * math.sin(h)
    return np.array([
        [0.0, -w2, 0.0, w2],
        [0.0, w2, ex, w2 + ey],
        [0.0, -w2, ex, -w2 - ey],
    ])


def dock_segments(cx, cy, axis_yaw, plate_width=PLATE_WIDTH, arm_length=ARM_LENGTH,
                  half_opening_deg=HALF_OPENING_DEG):
    """판 가운데 (cx, cy), 축 방향 axis_yaw인 충전대의 선분 3개 (M=3, [판, 왼 팔, 오른팔])."""
    return transform_segments(dock_local(plate_width, arm_length, half_opening_deg), cx, cy, axis_yaw)


def box_segments(cx, cy, sx, sy, yaw=0.0):
    """가운데 (cx, cy), 크기 sx×sy인 상자의 선분 4개."""
    hx, hy = sx / 2.0, sy / 2.0
    c = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    local = [[*c[i], *c[(i + 1) % 4]] for i in range(4)]
    return transform_segments(local, cx, cy, yaw)


def raycast_each(origin, angles, segs):
    """빔마다 선분마다 거리 (N, M). 안 맞으면 inf."""
    ox, oy = origin
    a = np.asarray(angles, dtype=np.float64)
    segs = np.asarray(segs, dtype=np.float64).reshape(-1, 4)
    dx, dy = np.cos(a)[:, None], np.sin(a)[:, None]
    px, py = segs[None, :, 0], segs[None, :, 1]
    ex, ey = segs[None, :, 2] - px, segs[None, :, 3] - py
    wx, wy = px - ox, py - oy
    den = dx * ey - dy * ex
    with np.errstate(divide='ignore', invalid='ignore'):
        t = (wx * ey - wy * ex) / den
        s = (wx * dy - wy * dx) / den
    ok = (np.abs(den) > 1e-12) & (t > 1e-9) & (s >= 0.0) & (s <= 1.0)
    return np.where(ok, t, np.inf)


def raycast(origin, angles, segs):
    """빔마다 가장 가까운 선분까지 거리 (N,). 안 맞으면 inf."""
    if len(segs) == 0:
        return np.full(np.asarray(angles).shape, np.inf)
    return raycast_each(origin, angles, segs).min(axis=1)


# ---------------- 시험용 장면 ----------------

def make_scene(rng, dock=True, back_wall=True, side_wall=False, n_boxes=0, corridor=None,
               plate_width=PLATE_WIDTH, arm_length=ARM_LENGTH, half_opening_deg=HALF_OPENING_DEG):
    """세계 좌표 = 충전대 좌표 (판 가운데 원점, 축 +x). 선분 (M,4) 배열.

    corridor: (x, y) 로봇 위치. 주면 상자를 로봇~충전대 사이(가리는 자리)에 두지 않음.
    """
    segs = []
    if dock:
        segs.append(dock_segments(0.0, 0.0, 0.0, plate_width, arm_length, half_opening_deg))
    if back_wall:
        segs.append(np.array([[-0.03, -2.0, -0.03, 2.0]]))
    if side_wall:
        side = rng.choice([-1.0, 1.0])
        y = side * rng.uniform(0.6, 1.2)
        segs.append(np.array([[-0.03, y, 2.5, y]]))
    placed = 0
    tries = 0
    while placed < n_boxes and tries < 200:
        tries += 1
        bx, by = rng.uniform(-0.2, 1.8), rng.uniform(-1.4, 1.4)
        size = rng.uniform(0.08, 0.30)
        if math.hypot(bx, by) < 0.45 + size:          # 충전대에 붙이지 않음
            continue
        if bx < 0.0:                                  # 벽 뒤에 두지 않음
            continue
        if corridor is not None:
            rx, ry = corridor
            if math.hypot(bx - rx, by - ry) < 0.25 + size:
                continue
            # 로봇~충전대 선분과의 거리
            vx, vy = -rx, -ry
            L2 = vx * vx + vy * vy
            t = max(0.0, min(1.0, ((bx - rx) * vx + (by - ry) * vy) / L2))
            if math.hypot(rx + t * vx - bx, ry + t * vy - by) < 0.30 + size:
                continue
        segs.append(box_segments(bx, by, size, size * rng.uniform(0.6, 1.4), rng.uniform(0, math.pi)))
        placed += 1
    return np.vstack(segs) if segs else np.zeros((0, 4))


def robot_pose_for(r, beta_deg, alpha_deg, contact_offset=0.12):
    """접점이 판 가운데에서 거리 r, 축에서 beta만큼 돌아간 곳에 있고, 판 가운데를 alpha만큼 비켜 보는 로봇 자세.

    돌려줌 (x, y, th) 세계(충전대) 좌표. 로봇 원점 = 바퀴축 가운데(라이다 위치).
    """
    b = math.radians(beta_deg)
    cx, cy = r * math.cos(b), r * math.sin(b)
    th = math.atan2(-cy, -cx) - math.radians(alpha_deg)
    return cx - contact_offset * math.cos(th), cy - contact_offset * math.sin(th), th


def dock_in_robot(x, y, th):
    """세계(충전대) 좌표의 로봇 자세 -> 로봇 좌표의 충전대 판 가운데 (px, py)와 축 방향."""
    px, py = _rot(-x, -y, -th)
    axis = (0.0 - th + math.pi) % (2 * math.pi) - math.pi
    return px, py, axis


def simulate_scan(x, y, th, segs, rng=None, n_rays=500, noise=0.0, dropout=0.0, max_range=12.0,
                  laser_yaw=0.0, laser_flip=False):
    """로봇 자세 (x, y, th)에서 본 가짜 LaserScan (라이다는 로봇 원점).

    돌려줌 (ranges, angle_min, angle_increment). 라이다 좌표계 각도 = -pi + k*inc.
    laser_yaw/laser_flip: 라이다를 로봇 앞과 다르게 단 경우 (scan_yaw_offset/scan_flip 시험용).
    """
    inc = 2.0 * math.pi / n_rays
    a_laser = -math.pi + inc * np.arange(n_rays)
    a_robot = (-a_laser if laser_flip else a_laser) + laser_yaw
    r = raycast((x, y), th + a_robot, segs)
    if rng is not None and noise > 0:
        r = r + rng.normal(0.0, noise, r.shape)
    if rng is not None and dropout > 0:
        r = np.where(rng.random(r.shape) < dropout, np.inf, r)
    r = np.where((r > max_range) | (r <= 0.0), np.inf, r)
    return r, -math.pi, inc

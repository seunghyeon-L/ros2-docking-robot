"""2D 도킹 시뮬레이터 (차동 구동 + 360도 2D 라이다 + 앞이 잘린 V자 충전대 + 방 + 장애물).

좌표: 충전대 좌표계 = 세계 좌표계. 접점판 가운데가 원점, 충전대 축 = +x. 로봇은 +x 쪽에서 -x 쪽으로 들어온다.
치수는 dock_config.py. 결과는 시뮬레이션이며 실제 로봇 성능이 아니다(낙관적).

에피소드 출발: 바퀴축 x 0.5~1.2m, y -0.3~+0.3m, 방향 = 충전대 쪽(-x) +-30도.
성공: 접점 블록(바퀴축 앞 dock_config.CONTACT_X = 0.12m)이 접점판에 닿을 때 그 끝의 옆 어긋남 <= 2cm, 방향 오차 <= 10도.
실패: 'dock_arm'(팔에 닿음), 'misaligned'(판에 닿았지만 허용 범위 밖), 'collision'(벽·장애물), 'timeout'(30초).
"""
import math
import os
from collections import deque

import numpy as np

import dock_config as C
from datafmt import BEAM_CENTERS_RAD, BIN_DEG, N_BEAMS, bin_scan

DT = 0.02            # 적분 간격 [s]
CTRL_DT = 0.1        # 라이다·제어 주기 [s] (RPLIDAR C1 10Hz)
SUB = int(round(CTRL_DT / DT))
T_MAX = 30.0         # 시간 초과 [s]
LIDAR_SIGMA = 0.01   # 거리 잡음 표준편차 [m]
LIDAR_DROPOUT = 0.01 # 빔이 무효로 나올 확률
LIDAR_MAX = 12.0     # RPLIDAR C1 최대 거리 [m] (그 밖은 무효)
RAYS_PER_BIN = 1     # 칸마다 쏘는 빔 수 (1 = 180빔을 그대로)
# 실물 C1처럼 한 바퀴 약 500점을 쏘고 180칸으로 묶기(칸마다 최솟값 = policy_node 와 같은 전처리).
# 환경 변수 DOCK_SIM_BEAMS=500 일 때만. 값이 없으면 옛 방식(180점) 그대로라 지난 결과가 그대로 다시 나온다.
# 병렬 작업 프로세스도 환경 변수를 물려받는다.
RAW_BEAMS = int(os.environ.get("DOCK_SIM_BEAMS", "0"))
WHEEL_V_MAX = 0.30   # 바퀴 선속도 한계 [m/s] (가정)

WALL, OBST, PLATE, ARM = 0, 1, 2, 3
CONDITIONS = ("clean", "clutter")
WALL_MODES = ("near", "far", "mix", "rooms")


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


# ------------------------------------------------------------------ 세계 만들기
def _dock_segments():
    pl, pr, al, ar = C.PLATE_L, C.PLATE_R, C.ARM_L_TIP, C.ARM_R_TIP
    return [(pr, pl, PLATE), (pl, al, ARM), (pr, ar, ARM)]


def _rot(yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, -s], [s, c]])


def _make_obstacle(rng, kind, cx, cy):
    """반환: (선분 목록 [(a, b)], 원 목록 [(cx, cy, r)])"""
    yaw = rng.uniform(0, math.pi)
    R = _rot(yaw)
    if kind == "box":
        w, h = rng.uniform(0.08, 0.35, size=2)
        corners = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]]) @ R.T + [cx, cy]
        return [(corners[i], corners[(i + 1) % 4]) for i in range(4)], []
    if kind == "chair":
        s = rng.uniform(0.30, 0.45)
        r = rng.uniform(0.012, 0.025)
        legs = np.array([[-s / 2, -s / 2], [s / 2, -s / 2], [s / 2, s / 2], [-s / 2, s / 2]]) @ R.T + [cx, cy]
        return [], [(lx, ly, r) for lx, ly in legs]
    # corner: 가구 모서리 같은 L자 (두 선분이 직각)
    l1, l2 = rng.uniform(0.25, 0.6, size=2)
    o = np.array([cx, cy])
    a = o + R @ [l1, 0.0]
    b = o + R @ [0.0, l2]
    return [(o, a), (o, b)], []


def _sample_points(segs, circles, step=0.02):
    """장애물 모양 위의 점들과 각 점의 여유 반지름(원은 반지름)."""
    pts, rad = [], []
    for a, b in segs:
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(2, int(np.linalg.norm(b - a) / step) + 1)
        for k in np.linspace(0, 1, n):
            pts.append(a + k * (b - a)); rad.append(0.0)
    for cx, cy, r in circles:
        pts.append(np.array([cx, cy])); rad.append(r)
    return np.array(pts), np.array(rad)


def _point_seg_dist(p, a, b):
    """p (N,2) 와 선분 a-b 사이 거리 (N,)"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-12), 0.0, 1.0)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


class World:
    def __init__(self, seed, condition, wall_mode="near"):
        """wall_mode: 'near' = 충전대가 뒷벽 앞(틈 1~25cm, 옆벽 0.7~2m, 기본·주 결과),
        'far' = 뒷벽·옆벽 모두 충전대에서 1.5~3.5m (3m 넘으면 스캔에서는 벽이 없는 것과 같음),
        'mix' = 씨앗마다 반반 (별도 난수로 골라 나머지 무작위 값은 'near'와 같은 순서로 뽑힘),
        'rooms' = 벽마다 거리·길이를 따로 바꾸고 큰 가구를 놓은 여러 가지 방 (_random_room. 출발점은 'near'와 같음)."""
        assert condition in CONDITIONS
        assert wall_mode in WALL_MODES
        rng = np.random.default_rng(seed)
        self.seed, self.condition = seed, condition
        if wall_mode == "mix":
            wall_mode = "far" if np.random.default_rng([seed, 7]).random() < 0.5 else "near"
        self.wall_mode = wall_mode
        # 출발 자세
        self.x0 = rng.uniform(0.5, 1.2)
        self.y0 = rng.uniform(-0.3, 0.3)
        self.th0 = math.pi + math.radians(rng.uniform(-30, 30))
        # 방 (같은 횟수로 뽑아서 출발점·장애물·로봇 무작위 값이 두 방식에서 거의 같게)
        if wall_mode == "near":  # 충전대는 뒷벽 앞에 놓임 (뒷벽과 접점판 사이 틈 1~25cm)
            self.x_min = -rng.uniform(0.01, 0.25)
            self.x_max = rng.uniform(1.7, 4.0)
            self.y_min = -rng.uniform(0.7, 2.0)
            self.y_max = rng.uniform(0.7, 2.0)
        else:                    # 'far': 충전대가 방 가운데 (모든 벽에서 1.5m 이상)
            self.x_min = -rng.uniform(1.5, 3.5)
            self.x_max = rng.uniform(1.7, 4.0)
            self.y_min = -rng.uniform(1.5, 3.5)
            self.y_max = rng.uniform(1.5, 3.5)
        segs = [(np.array(a, float), np.array(b, float), k) for a, b, k in _dock_segments()]
        if wall_mode == "rooms":
            room = self._random_room(np.random.default_rng([seed, 11]))
        x0, x1, y0, y1 = self.x_min, self.x_max, self.y_min, self.y_max
        if wall_mode != "rooms":
            room = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
        segs += [(np.array(a, float), np.array(b, float), WALL) for a, b in room]
        circles = []
        self.obstacles = []  # 그림용: (kind, segs, circles)
        if condition == "clutter":
            n_obs = int(rng.integers(1, 5))  # 1~4개
            # 접근 통로: 출발점 -> 접점 위치, 그리고 충전대 축 위 0.08~0.7m. 이 근처엔 놓지 않음.
            corridor = [((self.x0, self.y0), (C.CONTACT_X + 0.01, 0.0)), ((0.08, 0.0), (0.7, 0.0))]
            clear = 0.17  # 바퀴축에서 차체 모서리까지 약 0.161m + 여유
            for _ in range(n_obs):
                for _try in range(60):
                    kind = rng.choice(["box", "chair", "corner"], p=[0.45, 0.30, 0.25])
                    if rng.random() < 0.6:  # 충전대 옆 10~40cm (README 10-1)
                        side = 1 if rng.random() < 0.5 else -1
                        cx = rng.uniform(-0.02, 0.45)
                        cy = side * (C.ARM_L_TIP[1] + rng.uniform(0.10, 0.40))
                    else:                   # 방 안, 접근 길 근처
                        cx = rng.uniform(0.3, 1.6)
                        cy = rng.uniform(-1.0, 1.0)
                    osegs, ocircs = _make_obstacle(rng, kind, cx, cy)
                    pts, rad = _sample_points(osegs, ocircs)
                    ok = True
                    for a, b in corridor:
                        if np.any(_point_seg_dist(pts, a, b) - rad < clear):
                            ok = False; break
                    if not ok:
                        continue
                    # 충전대와 겹치거나 V자 앞을 막지 않게
                    in_dock = (pts[:, 0] < C.DOCK_DEPTH + 0.05) & (np.abs(pts[:, 1]) < C.ARM_L_TIP[1] + 0.05)
                    if np.any(in_dock):
                        continue
                    if np.any(pts[:, 0] < x0 + 0.02) or np.any(pts[:, 0] > x1 - 0.02) \
                            or np.any(pts[:, 1] < y0 + 0.02) or np.any(pts[:, 1] > y1 - 0.02):
                        continue
                    segs += [(np.asarray(a, float), np.asarray(b, float), OBST) for a, b in osegs]
                    circles += ocircs
                    self.obstacles.append((kind, osegs, ocircs))
                    break
        self.seg_a = np.array([s[0] for s in segs])
        self.seg_b = np.array([s[1] for s in segs])
        self.kind = np.array([s[2] for s in segs])
        self.circ = np.array(circles, float).reshape(-1, 3)
        # 로봇·센서 무작위화 (바닥 마찰 -> 바퀴 미끄러짐, 모터 지연, 라이다 장착 각도)
        self.tau = rng.uniform(0.06, 0.15)         # 바퀴 속도 1차 응답 [s]
        self.delay_sub = int(rng.integers(0, 4))   # 명령 지연 0~60ms (DT 단위)
        self.gain_l, self.gain_r = rng.uniform(0.92, 1.0, size=2)  # 바퀴별 미끄러짐(유효 속도 비율)
        self.slip_sigma = 0.03                     # 순간 미끄러짐 잡음 (비율)
        self.lidar_yaw = math.radians(rng.uniform(-1.0, 1.0))  # 라이다 장착 각도 오차
        self.noise_seed = int(rng.integers(0, 2**31 - 1))

    def _random_room(self, r):
        """여러 가지 방의 벽·가구 선분 목록. 실제 방 크기를 모르므로 넓게 섞는다 (값은 가정).

        뒷벽: 75% 는 바로 뒤(틈 1~25cm), 25% 는 0.25~3.5m. 그중 40% 는 벽이 아니라 폭이 짧은 판·가구(양쪽 0.25~2m).
        옆벽: 양쪽 따로 0.55~3.5m, 15% 는 없음. 앞벽 1.7~5m. 방 전체를 충전대 축에서 +-4도 돌림(비뚤게 놓은 경우).
        큰 가구(0.3~1.2m 상자) 0~3개: 접근 길에서 0.55m 이상 떨어진 곳."""
        self.x_min = -(r.uniform(0.01, 0.25) if r.random() < 0.75 else r.uniform(0.25, 3.5))
        self.x_max = r.uniform(1.7, 5.0)
        self.y_min, self.y_max = (-6.0 if r.random() < 0.15 else -r.uniform(0.55, 3.5),
                                  6.0 if r.random() < 0.15 else r.uniform(0.55, 3.5))
        x0, x1, y0, y1 = self.x_min, self.x_max, self.y_min, self.y_max
        if r.random() < 0.4:                      # 짧은 판 + 그 뒤의 진짜 벽(2cm ~ 3m 뒤)
            xb = x0 - r.uniform(0.02, 3.0)
            room = [((x0, -min(-y0, r.uniform(0.25, 2.0))), (x0, min(y1, r.uniform(0.25, 2.0))))]
        else:
            xb, room = x0, []
        room += [((xb, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (xb, y1)), ((xb, y1), (xb, y0))]
        R = _rot(math.radians(r.uniform(-4.0, 4.0)))
        room = [(R @ np.array(a, float), R @ np.array(b, float)) for a, b in room]
        paths = [((self.x0, self.y0), (0.0, 0.0)), ((0.0, 0.0), (0.9, 0.0))]
        for _ in range(int(r.integers(0, 4))):
            for _try in range(30):
                w, h = r.uniform(0.3, 1.2, size=2)
                c = np.array([r.uniform(x0, min(x1, 3.0)), r.uniform(max(y0, -3.0), min(y1, 3.0))])
                p = np.array([[-w, -h], [w, -h], [w, h], [-w, h]]) / 2 @ _rot(r.uniform(-0.2, 0.2)).T + c
                box = [(p[i], p[(i + 1) % 4]) for i in range(4)]
                pts, _ = _sample_points(box, [])
                inside = np.all(np.abs(np.array([(0.0, 0.0), (self.x0, self.y0)]) - c) < [w / 2, h / 2], axis=1).any()
                if not inside and all(np.min(_point_seg_dist(pts, a, b)) > 0.55 for a, b in paths):
                    room += box
                    break
        return room

    # 라이다
    def raycast(self, ox, oy, angles):
        d = np.stack([np.cos(angles), np.sin(angles)], 1)            # R,2
        p = self.seg_a - [ox, oy]                                      # S,2
        e = self.seg_b - self.seg_a                                    # S,2
        den = d[:, :1] * e[None, :, 1] - d[:, 1:] * e[None, :, 0]      # R,S cross(d,e)
        num_t = p[:, 0] * e[:, 1] - p[:, 1] * e[:, 0]                  # S   cross(p,e)
        num_u = p[None, :, 0] * d[:, 1:] - p[None, :, 1] * d[:, :1]    # R,S cross(p,d)
        with np.errstate(divide="ignore", invalid="ignore"):
            t = num_t[None, :] / den
            u = num_u / den
        ok = (np.abs(den) > 1e-12) & (t > 1e-6) & (u >= 0.0) & (u <= 1.0)
        r = np.where(ok, t, np.inf).min(1)
        if len(self.circ):
            oc = self.circ[:, :2] - [ox, oy]                           # C,2
            b = d @ oc.T                                               # R,C
            cc = (oc ** 2).sum(1) - self.circ[:, 2] ** 2               # C
            disc = b ** 2 - cc
            with np.errstate(invalid="ignore"):
                t1 = b - np.sqrt(disc)
            t1 = np.where((disc >= 0) & (t1 > 1e-6), t1, np.inf)
            r = np.minimum(r, t1.min(1))
        return r


# ------------------------------------------------------------------ 충돌
def _seg_hits_rect(p, q, xmin, xmax, ymin, ymax):
    d = q - p
    t0 = np.zeros(len(p)); t1 = np.ones(len(p))
    for k, lo, hi in ((0, xmin, xmax), (1, ymin, ymax)):
        dk, pk = d[:, k], p[:, k]
        par = np.abs(dk) < 1e-12
        with np.errstate(divide="ignore", invalid="ignore"):
            ta = (lo - pk) / dk; tb = (hi - pk) / dk
        tmin, tmax = np.minimum(ta, tb), np.maximum(ta, tb)
        inside = (pk >= lo) & (pk <= hi)
        tmin = np.where(par, np.where(inside, -np.inf, np.inf), tmin)
        tmax = np.where(par, np.where(inside, np.inf, -np.inf), tmax)
        t0 = np.maximum(t0, tmin); t1 = np.minimum(t1, tmax)
    return t0 <= t1


def _seg_point_dist(a, b, c):
    """선분들 a,b (S,2) 와 점 c (2,) 사이 거리 (S,)"""
    ab = b - a
    t = np.clip(((c - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0.0, 1.0)
    return np.linalg.norm(a + t[:, None] * ab - c, axis=1)


def footprint_hits(world, x, y, th):
    """로봇 외곽(차체·범퍼·접점 블록 직사각형 3개, dock_config.FOOTPRINT_RECTS)이 닿은 선분 종류 집합."""
    c, s = math.cos(th), math.sin(th)
    Rt = np.array([[c, s], [-s, c]])  # 세계 -> 로봇
    a = (world.seg_a - [x, y]) @ Rt.T
    b = (world.seg_b - [x, y]) @ Rt.T
    hit = np.zeros(len(a), bool)
    for x0, x1, y0, y1 in C.FOOTPRINT_RECTS:
        hit |= _seg_hits_rect(a, b, x0, x1, y0, y1)
    kinds = set(world.kind[hit].tolist())
    if len(world.circ):
        cc = (world.circ[:, :2] - [x, y]) @ Rt.T
        r = world.circ[:, 2]
        for x0, x1, y0, y1 in C.FOOTPRINT_RECTS:
            qx = np.clip(cc[:, 0], x0, x1)
            qy = np.clip(cc[:, 1], y0, y1)
            if np.any(np.hypot(cc[:, 0] - qx, cc[:, 1] - qy) < r):
                kinds.add(OBST)
                break
    return kinds


# ------------------------------------------------------------------ 에피소드
class Episode:
    def __init__(self, seed, condition, keep_path=False, wall_mode="near"):
        self.w = World(seed, condition, wall_mode)
        self.rng = np.random.default_rng(self.w.noise_seed)
        self.x, self.y, self.th = self.w.x0, self.w.y0, self.w.th0
        self.vl = self.vr = 0.0
        self.odom = [0.0, 0.0, 0.0]  # 엔코더 오도메트리 (출발점 기준, 미끄러짐 모름)
        self.buf = deque([(0.0, 0.0)] * self.w.delay_sub)
        self.t = 0.0
        self.status = "running"
        self.lat = self.head = None
        self.keep_path = keep_path
        self.path = [(self.x, self.y, self.th)] if keep_path else None
        self.rays_robot = (np.repeat(BEAM_CENTERS_RAD - math.radians(BIN_DEG) / 2, RAYS_PER_BIN)
                           + math.radians(BIN_DEG) * (np.tile(np.arange(RAYS_PER_BIN), N_BEAMS) + 0.5)
                           / RAYS_PER_BIN)

    @property
    def contact(self):
        return (self.x + C.CONTACT_X * math.cos(self.th), self.y + C.CONTACT_X * math.sin(self.th))

    def scan(self):
        """정규화 180칸 스캔 (datafmt 형식)."""
        if RAW_BEAMS:  # 점 수 +-5%, 시작 각도는 스캔마다 무작위 (실물은 칸과 점이 딱 맞지 않음)
            n = int(self.rng.integers(round(0.95 * RAW_BEAMS), round(1.05 * RAW_BEAMS) + 1))
            self.rays_robot = -math.pi + 2 * math.pi / n * (np.arange(n) + self.rng.random())
        ox = self.x + C.LIDAR_X * math.cos(self.th)
        oy = self.y + C.LIDAR_X * math.sin(self.th)
        ang = self.th + self.w.lidar_yaw + self.rays_robot
        r = self.w.raycast(ox, oy, ang)
        r = r + self.rng.normal(0.0, LIDAR_SIGMA, size=r.shape)
        r[self.rng.random(r.shape) < LIDAR_DROPOUT] = np.inf
        r[r > LIDAR_MAX] = np.inf
        return bin_scan(self.rays_robot, r)

    def gt_inputs(self, lead):
        """정답 d [m], α [도] (project/sw/sim_docking.py 의 계산과 같음)."""
        fx, fy = self.contact
        d = math.hypot(fx, fy)
        gx = min(0.25, 0.6 * d) if (lead and d > 0.15) else 0.0
        a = math.degrees(wrap(math.atan2(0.0 - self.y, gx - self.x) - self.th))
        return d, a

    def step(self, v_cmd, w_cmd):
        """제어 한 주기(0.1s) 진행. 상태 문자열을 돌려준다."""
        if self.status != "running":
            return self.status
        w_ = self.w
        tl = float(np.clip(v_cmd - w_cmd * C.TRACK / 2, -WHEEL_V_MAX, WHEEL_V_MAX))
        tr = float(np.clip(v_cmd + w_cmd * C.TRACK / 2, -WHEEL_V_MAX, WHEEL_V_MAX))
        for _ in range(SUB):
            self.buf.append((tl, tr))
            dl, dr = self.buf.popleft()
            self.vl += (dl - self.vl) * DT / w_.tau
            self.vr += (dr - self.vr) * DT / w_.tau
            sl = self.vl * w_.gain_l * (1 + w_.slip_sigma * self.rng.standard_normal())
            sr = self.vr * w_.gain_r * (1 + w_.slip_sigma * self.rng.standard_normal())
            v = (sl + sr) / 2
            om = (sr - sl) / C.TRACK
            self.x += v * math.cos(self.th + om * DT / 2) * DT
            self.y += v * math.sin(self.th + om * DT / 2) * DT
            self.th = wrap(self.th + om * DT)
            vo, wo = (self.vl + self.vr) / 2, (self.vr - self.vl) / C.TRACK
            o = self.odom
            o[0] += vo * math.cos(o[2] + wo * DT / 2) * DT
            o[1] += vo * math.sin(o[2] + wo * DT / 2) * DT
            o[2] = wrap(o[2] + wo * DT)
            self.t += DT
            kinds = footprint_hits(w_, self.x, self.y, self.th)
            if kinds:
                fx, fy = self.contact
                self.lat = fy
                self.head = math.degrees(wrap(self.th - math.pi))
                if ARM in kinds:
                    self.status = "dock_arm"
                elif PLATE in kinds:
                    ok = abs(fy) <= C.SUCCESS_LAT and abs(self.head) <= C.SUCCESS_HEAD_DEG
                    self.status = "success" if ok else "misaligned"
                else:
                    self.status = "collision"
                break
        if self.keep_path:
            self.path.append((self.x, self.y, self.th))
        if self.status == "running" and self.t >= T_MAX - 1e-9:
            self.status = "timeout"
        return self.status


def start_is_free(seed, condition, wall_mode="near"):
    w = World(seed, condition, wall_mode)
    return not footprint_hits(w, w.x0, w.y0, w.th0)


def rollout(seed, condition, actor, labeler=None, record=False, keep_path=False, wall_mode="near"):
    """actor(ep, scan) -> (v, w) 로 한 에피소드를 돌린다.

    record=True 이면 매 제어 주기의 (scan, label) 을 모은다. label = labeler(ep, scan) 또는 actor 출력.
    """
    ep = Episode(seed, condition, keep_path=keep_path, wall_mode=wall_mode)
    if hasattr(actor, "reset"):
        actor.reset()
    scans, cmds, ts = [], [], []
    while ep.status == "running":
        s = ep.scan()
        v, w = actor(ep, s)
        if record:
            lab = labeler(ep, s) if labeler is not None else (v, w)
            scans.append(s); cmds.append(lab); ts.append(ep.t)
        ep.step(v, w)
    res = dict(seed=seed, condition=condition, status=ep.status, success=ep.status == "success",
               t=ep.t, lat=ep.lat, head=ep.head)
    if keep_path:
        res["path"] = np.array(ep.path)
    if record:
        res["scan"] = np.array(scans, np.float32).reshape(-1, N_BEAMS)
        res["cmd"] = np.array(cmds, np.float32).reshape(-1, 2)
        res["t_steps"] = np.array(ts, np.float32)
    return res


# ------------------------------------------------------------------ 그림
def draw_world(ax, world, lim=None):
    for a, b, k in zip(world.seg_a, world.seg_b, world.kind):
        col = {WALL: "#555555", OBST: "#7a5c3e", PLATE: "#d97706", ARM: "#111111"}[int(k)]
        lw = {WALL: 2.0, OBST: 1.6, PLATE: 3.5, ARM: 2.2}[int(k)]
        ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=lw, solid_capstyle="butt", zorder=2)
    for cx, cy, r in world.circ:
        ax.add_patch(__import__("matplotlib").patches.Circle((cx, cy), r, color="#7a5c3e", zorder=2))

"""Gazebo 시험에서 같이 쓰는 치수·판정 (월드 만들기, 접점 판정, 에피소드 실행, 그림).

좌표: 세계 = 충전대 좌표. 접점판 앞면 가운데가 원점, 충전대 축 = +x(입구 쪽, 로봇이 오는 쪽), +y = 왼쪽.
값은 project/learning/dock_config.py(12/12 결정)와 같게 둠. make_world.py가 dock_config와 같은지 확인함.
로봇 원점 = 바퀴축 가운데(두 바퀴 사이), 앞 = +x. 라이다도 바퀴축 가운데 위(가정, 실물 미확인).
"""
import math

# ---- 충전대: 앞이 잘린 V자 ----
PLATE_W = 0.08          # 뒤 접점판 폭 [m]
ARM_LEN = 0.20          # 날개 길이 [m]
ARM_ANGLE_DEG = 60.0    # 충전대 축에서 날개까지 [도] (양쪽 합 120도)
DOCK_H = 0.20           # 높이 [m]
DOCK_T = 0.01           # 판 두께 [m] (얇은 판, 안쪽 면이 위 치수에 맞음)

_CA, _SA = math.cos(math.radians(ARM_ANGLE_DEG)), math.sin(math.radians(ARM_ANGLE_DEG))
PLATE_L = (0.0, PLATE_W / 2)
PLATE_R = (0.0, -PLATE_W / 2)
ARM_L_TIP = (ARM_LEN * _CA, PLATE_W / 2 + ARM_LEN * _SA)    # (0.100, +0.2132)
ARM_R_TIP = (ARM_LEN * _CA, -(PLATE_W / 2 + ARM_LEN * _SA))
WINGS = ((PLATE_L, ARM_L_TIP), (PLATE_R, ARM_R_TIP))         # 날개 안쪽 면 선분

# ---- 성공 기준 (README 8-4) ----
SUCCESS_LAT = 0.02          # 접점 끝의 옆 어긋남 [m]
SUCCESS_HEAD_DEG = 10.0     # 로봇 방향과 충전대로 들어가는 방향(-x)의 차이 [도]
CONTACT_TOL = 0.004         # 접점 블록 앞면이 판 앞면에서 이 안이면 '닿음' [m] (물리 엔진의 파고듦 여유)
TOUCH_TOL = 0.004           # 차체가 날개에서 이 안이면 '날개에 닿음' [m]

# ---- 로봇 (12/12 결정값, 실물 미측정) ----
WHEEL_R = 0.0325            # 바퀴 반지름 (지름 65mm)
WHEEL_W = 0.026             # 바퀴 폭 (가정)
TRACK = 0.125               # 바퀴 간격
BODY_REAR = -0.13           # 차체 뒤끝 (바퀴축 기준)
BUMPER_REAR = 0.04          # 범퍼 뒤끝 = 차체 앞끝 (가정)
BUMPER_FRONT = 0.08         # 범퍼 앞면 (바퀴축 앞 0.08)
BODY_HALF_W = 0.075         # 차체·범퍼 폭 0.15의 절반
CONTACT_X = 0.12            # 접점 블록 끝 (범퍼 앞 0.04 돌출)
BLOCK_HALF_W = 0.02         # 접점 블록 폭 0.04의 절반
LIDAR_Z = 0.12              # 라이다 스캔면 높이 (바닥 기준, 가정 0.12~0.15)

# 충돌 외곽 직사각형 (xmin, xmax, ymin, ymax): 차체+범퍼 / 접점 블록 (바퀴는 차체 폭 안)
FOOTPRINT_RECTS = (
    (BODY_REAR, BUMPER_FRONT, -BODY_HALF_W, BODY_HALF_W),
    (BUMPER_FRONT, CONTACT_X, -BLOCK_HALF_W, BLOCK_HALF_W),
)

# ---- 시험 출발점 (project/experiments/make_schedule.py TEST_STARTS 그대로) ----
# x: 접점판 가운데에서 축을 따라 앞, y: 왼쪽 +, heading: '충전대를 똑바로 보는 방향'에서 왼쪽 + [도]
# 여기서는 heading 0 = 충전대 축과 나란히 충전대 쪽(-x)을 봄 (yaw = pi + heading). 2D 시뮬레이터와 같은 뜻.
TEST_STARTS = {
    "S1": (0.80, 0.00, 0.0),
    "S2": (0.80, 0.15, 0.0),
    "S3": (0.80, -0.15, 0.0),
    "S4": (0.60, 0.00, 20.0),
    "S5": (0.60, 0.00, -20.0),
    "S6": (1.00, 0.20, -15.0),
}


# ---- 어지러움 조건 물건 (실험_절차.md: 충전대 옆 10~40cm에 2~3개, 접근 길은 열어 둠) ----
# ("box", cx, cy, sx, sy, 높이, yaw) / ("cyl", cx, cy, 반지름, 높이)
CLUTTER = (
    ("box", 0.05, 0.45, 0.20, 0.20, 0.30, 0.2),        # 상자: 왼쪽 날개 끝에서 약 14cm 옆
    ("cyl", 0.30, -0.42, 0.035, 0.25),                 # 페트병: 오른쪽 날개 끝에서 약 25cm
    ("cyl", -0.225, -0.375, 0.015, 0.40),              # 의자 다리 4개 (간격 0.35m)
    ("cyl", 0.125, -0.375, 0.015, 0.40),               #   가장 가까운 다리가 오른쪽 날개 끝에서 약 17cm
    ("cyl", 0.125, -0.725, 0.015, 0.40),
    ("cyl", -0.225, -0.725, 0.015, 0.40),
)
CHAIR_SEAT = (-0.05, -0.55, 0.40, 0.40, 0.42)          # 의자 앉는 판 (cx, cy, sx, sy, 높이) - 라이다 높이보다 위
# 실물 실험 배치(충전대 뒤가 벽)용: 물건이 벽(x=-0.10)을 뚫지 않게 다시 놓음. 거리는 날개 끝에서 잰 것
CLUTTER_WALL = (
    ("box", 0.05, 0.45, 0.20, 0.20, 0.30, 0.2),        # 상자: 왼쪽 약 14cm
    ("cyl", 0.12, -0.36, 0.035, 0.25),                 # 페트병: 오른쪽 약 11cm
    ("cyl", 0.00, -0.50, 0.015, 0.40),                 # 의자 다리 4개: 가장 가까운 다리가 오른쪽 약 29cm
    ("cyl", 0.35, -0.50, 0.015, 0.40),
    ("cyl", 0.35, -0.85, 0.015, 0.40),
    ("cyl", 0.00, -0.85, 0.015, 0.40),
)
CHAIR_SEAT_WALL = (0.175, -0.675, 0.40, 0.40, 0.42)
WALL_BACK_X = -0.10                                    # 뒤 벽 앞면 (접점판 뒷면 x=-0.01 -> 틈 9cm, 실험 절차 10cm 이하)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def start_yaw(heading_deg):
    return wrap(math.pi + math.radians(heading_deg))


def to_world(x, y, yaw, px, py):
    c, s = math.cos(yaw), math.sin(yaw)
    return x + c * px - s * py, y + s * px + c * py


def tip_state(x, y, yaw):
    """로봇 자세 -> (접점 끝 x, 옆 어긋남 y, 방향 오차 [도], 블록 앞면 두 모서리 중 판에 가까운 x)."""
    tx, ty = to_world(x, y, yaw, CONTACT_X, 0.0)
    c1 = to_world(x, y, yaw, CONTACT_X, BLOCK_HALF_W)
    c2 = to_world(x, y, yaw, CONTACT_X, -BLOCK_HALF_W)
    head = math.degrees(wrap(yaw - math.pi))
    return tx, ty, head, min(tx, c1[0], c2[0])


def plate_contact(x, y, yaw):
    """접점 닿음 (ESP32 /dock_contact 흉내): 블록 앞면이 판 앞면(x=0)에 닿고, 끝 가운데가 판 폭 안.
    실물은 로봇 블록의 동테이프 2줄이 판에 감은 동테이프에 동시에 닿아야 함 -> 블록 가운데가 판 안이면 닿는다고 봄(가정)."""
    tx, ty, _, xmin = tip_state(x, y, yaw)
    return xmin <= CONTACT_TOL and abs(ty) <= PLATE_W / 2


def success(lat, head_deg):
    return abs(lat) <= SUCCESS_LAT and abs(head_deg) <= SUCCESS_HEAD_DEG


def footprint_polys(x, y, yaw):
    out = []
    for x0, x1, y0, y1 in FOOTPRINT_RECTS:
        out.append([to_world(x, y, yaw, px, py) for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    return out


def _seg_seg_dist(p1, p2, q1, q2):
    def pt_seg(p, a, b):
        ax, ay = b[0] - a[0], b[1] - a[1]
        L = ax * ax + ay * ay
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L))
        return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    d1, d2 = cross(q1, q2, p1), cross(q1, q2, p2)
    d3, d4 = cross(p1, p2, q1), cross(p1, p2, q2)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return 0.0
    return min(pt_seg(p1, q1, q2), pt_seg(p2, q1, q2), pt_seg(q1, p1, p2), pt_seg(q2, p1, p2))


def wing_gap(x, y, yaw):
    """로봇 외곽과 날개 안쪽 면 사이 최소 거리 [m] (0이면 겹침)."""
    best = 1e9
    for poly in footprint_polys(x, y, yaw):
        for i in range(4):
            a, b = poly[i], poly[(i + 1) % 4]
            for w0, w1 in WINGS:
                best = min(best, _seg_seg_dist(a, b, w0, w1))
    return best


def object_gap(items, x, y, yaw):
    """로봇 외곽과 물건(CLUTTER 꼴 목록) 사이 최소 거리 [m]. 물건이 없으면 큰 값."""
    best = 1e9
    c, s = math.cos(yaw), math.sin(yaw)
    for o in items:
        if o[0] == "cyl":
            _, cx, cy, r, _ = o
            px, py = c * (cx - x) + s * (cy - y), -s * (cx - x) + c * (cy - y)     # 로봇 좌표
            for x0, x1, y0, y1 in FOOTPRINT_RECTS:
                d = math.hypot(px - max(x0, min(x1, px)), py - max(y0, min(y1, py)))
                best = min(best, max(0.0, d - r))
        else:
            _, cx, cy, sx, sy, _, yw = o
            box = [to_world(cx, cy, yw, a * sx / 2, b * sy / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for poly in footprint_polys(x, y, yaw):
                for i in range(4):
                    for j in range(4):
                        best = min(best, _seg_seg_dist(poly[i], poly[(i + 1) % 4], box[j], box[(j + 1) % 4]))
    return best

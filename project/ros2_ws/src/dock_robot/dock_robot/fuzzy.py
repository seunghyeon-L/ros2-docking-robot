"""퍼지 도킹 제어기 (0차 스게노, 규칙 15개, 라이브러리 없음).

project/sw/fuzzy_docking.py 를 그대로 옮김 (README 8장, 11/15 초안). 경계값·싱글턴·규칙이 같아야 함
(test/test_fuzzy.py 가 원본과 비교).
입력: d = 접점(로봇 앞) ~ 충전대 판 가운데 거리 [m], a = 로봇 정면 기준 겨누는 점 방향 [도, +는 왼쪽]
출력: v [m/s], w [rad/s]
"""
import math


def tri(x, a, b, c):
    if x <= a or x >= c:
        return 0.0
    return (x - a) / (b - a) if x <= b else (c - x) / (c - b)


def ramp_up(x, a, b):      # a 이하 0, b 이상 1
    return 0.0 if x <= a else 1.0 if x >= b else (x - a) / (b - a)


def ramp_down(x, a, b):    # a 이하 1, b 이상 0
    return 1.0 - ramp_up(x, a, b)


D_SETS = {  # 거리 [m]
    '가까움': lambda d: ramp_down(d, 0.2, 0.3),
    '보통': lambda d: tri(d, 0.2, 0.4, 0.6),
    '멂': lambda d: ramp_up(d, 0.5, 0.7),
}
A_SETS = {  # 방향 오차 [도]
    '왼쪽큼': lambda a: ramp_up(a, 15, 25),
    '왼쪽': lambda a: tri(a, 0, 10, 20),
    '정면': lambda a: tri(a, -5, 0, 5),
    '오른쪽': lambda a: tri(a, -20, -10, 0),
    '오른쪽큼': lambda a: ramp_down(a, -25, -15),
}
V = {'후진': -0.05, '정지': 0.0, '느림': 0.05, '보통': 0.12}           # m/s
W = {'좌크게': 0.6, '좌': 0.25, '0': 0.0, '우': -0.25, '우크게': -0.6}  # rad/s

RULES = {  # (거리, 방향) -> (v, w)
    ('멂', '왼쪽큼'): ('느림', '좌크게'), ('멂', '왼쪽'): ('보통', '좌'), ('멂', '정면'): ('보통', '0'),
    ('멂', '오른쪽'): ('보통', '우'), ('멂', '오른쪽큼'): ('느림', '우크게'),
    ('보통', '왼쪽큼'): ('정지', '좌크게'), ('보통', '왼쪽'): ('느림', '좌'), ('보통', '정면'): ('느림', '0'),
    ('보통', '오른쪽'): ('느림', '우'), ('보통', '오른쪽큼'): ('정지', '우크게'),
    ('가까움', '왼쪽큼'): ('후진', '좌'), ('가까움', '왼쪽'): ('정지', '좌'), ('가까움', '정면'): ('느림', '0'),
    ('가까움', '오른쪽'): ('정지', '우'), ('가까움', '오른쪽큼'): ('후진', '우'),
}


def fuzzy_dock(d, a):
    """규칙 강도 = min(μ거리, μ방향), 출력 = Σ(강도×싱글턴) / Σ강도."""
    num_v = num_w = den = 0.0
    for (ds, as_), (vs, ws) in RULES.items():
        s = min(D_SETS[ds](d), A_SETS[as_](a))
        if s > 0:
            num_v += s * V[vs]
            num_w += s * W[ws]
            den += s
    if den == 0:
        return 0.0, 0.0  # 어떤 규칙도 안 걸리면 정지 (안전)
    return num_v / den, num_w / den


def wrap_deg(a):
    return (a + 180.0) % 360.0 - 180.0


def dock_errors(px, py, axis_yaw, contact_offset):
    """충전대 판 가운데 (px, py)와 축 방향 axis_yaw(판에서 로봇 쪽으로 나오는 방향, rad), 로봇 좌표.

    돌려줌: d [m] = 접점(로봇 원점 앞 contact_offset)에서 판 가운데까지,
            alpha [도] = 로봇 원점에서 본 판 가운데 방향 (+ 왼쪽),
            phi [도] = 충전대로 들어가는 방향(axis_yaw + 180도)의 로봇 정면 대비 각도 (+ 왼쪽, 0이면 축과 나란함)
    """
    d = math.hypot(px - contact_offset, py)
    alpha = math.degrees(math.atan2(py, px))
    phi = wrap_deg(math.degrees(axis_yaw) + 180.0)
    return d, alpha, phi


def aim_point(px, py, axis_yaw, d, aim_ahead, aim_max=0.25, aim_gain=0.6, aim_min_d=0.15):
    """겨눌 점 (로봇 좌표).

    aim_ahead=True: 멀 때(d > aim_min_d)는 충전대 축 위 앞쪽 점(min(aim_max, aim_gain*d))을 겨눔.
    project/sw/sim_docking.py 의 lead=True 와 같은 식. 가까우면 판 가운데를 겨눔.
    """
    if aim_ahead and d > aim_min_d:
        g = min(aim_max, aim_gain * d)
        return px + g * math.cos(axis_yaw), py + g * math.sin(axis_yaw)
    return px, py


def fuzzy_from_pose(px, py, axis_yaw, contact_offset, aim_ahead=False, **aim_kw):
    """충전대 자세 -> (v, w, d, alpha_aim_deg)."""
    d, _, _ = dock_errors(px, py, axis_yaw, contact_offset)
    gx, gy = aim_point(px, py, axis_yaw, d, aim_ahead, **aim_kw)
    a = math.degrees(math.atan2(gy, gx))
    v, w = fuzzy_dock(d, a)
    return v, w, d, a

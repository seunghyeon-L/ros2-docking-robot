"""라이다 스캔 -> 정책 입력 180칸 (시뮬레이터·학습과 같은 규칙).

규칙 (project/learning/datafmt.py 와 같음):
- 로봇 좌표계: 0도 = 앞(+x), 반시계가 +.
- 칸 i (0..n-1)의 가운데 각도 = -180 + b*i + b/2 [도], b = 360/n (n=180이면 2도).
  칸 i는 [-180 + b*i, -180 + b*(i+1)) 도.
- 값 = 칸 안 유효 거리 중 가장 작은 값. 유효 = 유한하고 0보다 큼(마스크 구간은 무효).
  유효값이 없으면 range_max.
- [range_min, range_max]로 자른 뒤 range_max로 나눔 (0.0167 ~ 1.0).

라이다 각도 -> 로봇 각도: robot = yaw_offset + (-raw if flip else raw)
  flip은 라이다를 뒤집어 단 경우. 정적 TF base_link->laser 의 roll=pi, yaw=yaw_offset 과 같은 뜻.
"""
import math
import re

import numpy as np

N_BEAMS = 180
RANGE_MIN = 0.05
RANGE_MAX = 3.0


def wrap_angle(a):
    """각도를 [-pi, pi)로 감음."""
    return (np.asarray(a, dtype=np.float64) + math.pi) % (2.0 * math.pi) - math.pi


def beam_centers_deg(n_beams=N_BEAMS):
    b = 360.0 / n_beams
    return -180.0 + b * np.arange(n_beams) + b / 2.0


def parse_mask(text):
    """'100,140; -140,-100' -> [(100.0, 140.0), (-140.0, -100.0)]  (도, 로봇 좌표).

    차체(Pi, 케이블)가 라이다를 가리는 방향을 무효로 만들 때 씀. 빈 문자열이면 [].
    바깥에 따옴표가 붙어 들어와도(명령줄 따옴표를 잘못 겹친 경우) 받아 줌.
    """
    out = []
    for part in re.sub(r'[\s"\']', '', str(text)).split(';'):
        if not part:
            continue
        lo, hi = (float(v) for v in part.split(','))
        out.append((lo, hi))
    return out


def in_mask(angles_rad, mask):
    """각도 배열 중 마스크 구간 안에 있는 것 (lo > hi면 180도를 넘어가는 구간)."""
    deg = np.degrees(wrap_angle(angles_rad))
    m = np.zeros(deg.shape, dtype=bool)
    for lo, hi in mask:
        if lo <= hi:
            m |= (deg >= lo) & (deg <= hi)
        else:
            m |= (deg >= lo) | (deg <= hi)
    return m


def scan_angles(n, angle_min, angle_increment, yaw_offset=0.0, flip=False):
    """LaserScan 빔 n개의 로봇 좌표 각도 [rad], [-pi, pi)."""
    a = angle_min + angle_increment * np.arange(n, dtype=np.float64)
    if flip:
        a = -a
    return wrap_angle(a + yaw_offset)


def shift_origin(angles, ranges, laser_x=0.0, laser_y=0.0):
    """라이다 위치 기준 (각도, 거리) -> 로봇 원점(바퀴축 가운데) 기준. 무효값은 그대로 둠."""
    a = np.asarray(angles, dtype=np.float64)
    r = np.asarray(ranges, dtype=np.float64)
    if laser_x == 0.0 and laser_y == 0.0:
        return a, r
    ok = np.isfinite(r) & (r > 0)
    rr = np.where(ok, r, 0.0)
    x = laser_x + rr * np.cos(a)
    y = laser_y + rr * np.sin(a)
    return np.where(ok, np.arctan2(y, x), a), np.where(ok, np.hypot(x, y), r)


def bin_scan(angles, ranges, n_beams=N_BEAMS, range_min=RANGE_MIN, range_max=RANGE_MAX, mask=()):
    """로봇 좌표 (각도, 거리) 점들 -> n_beams칸 정규화 스캔 (float32)."""
    a = wrap_angle(angles)
    r = np.asarray(ranges, dtype=np.float64)
    bin_deg = 360.0 / n_beams
    idx = np.floor((np.degrees(a) + 180.0) / bin_deg).astype(np.int64)
    idx = np.clip(idx, 0, n_beams - 1)
    valid = np.isfinite(r) & (r > 0.0)
    if mask:
        valid &= ~in_mask(a, mask)
    out = np.full(n_beams, np.inf)
    np.minimum.at(out, idx[valid], r[valid])
    out[~np.isfinite(out)] = range_max
    return (np.clip(out, range_min, range_max) / range_max).astype(np.float32)


def preprocess_scan(ranges, angle_min, angle_increment, yaw_offset=0.0, flip=False,
                    laser_x=0.0, laser_y=0.0, n_beams=N_BEAMS, range_min=RANGE_MIN,
                    range_max=RANGE_MAX, mask=()):
    """sensor_msgs/LaserScan 값 -> 정책 입력 (n_beams,) float32."""
    r = np.asarray(ranges, dtype=np.float64)
    a = scan_angles(r.size, angle_min, angle_increment, yaw_offset, flip)
    a, r = shift_origin(a, r, laser_x, laser_y)
    return bin_scan(a, r, n_beams, range_min, range_max, mask)

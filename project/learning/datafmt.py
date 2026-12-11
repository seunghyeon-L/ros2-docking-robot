"""데이터 형식 (README 9-2). 시뮬레이터와 실제 로봇(ROS 노드)이 같은 함수를 쓴다.

scan: 180칸, 칸마다 2도, 로봇 좌표계(0도 = 앞 +x, 반시계 +).
      칸 i의 가운데 각도 = -180 + 2*i + 1 [도] (i = 0..179), 칸 i는 [-180+2i, -180+2i+2) 도.
      값 = 칸 안의 유효 거리 중 가장 작은 값, 유효값이 없으면 3.0,
      [0.05, 3.0]으로 자른 뒤 3.0으로 나눔 (0.0167 ~ 1.0).
cmd:  [v, w] (m/s, rad/s).
meta: 줄마다 (episode_id, source, condition, obstacle_seed, t).
      source: 'sim_teacher' / 'sim_dagger' (실제 로봇은 'real' / 'real_intervention' 예정).
저장: numpy .npz, 키 scan (N,180 float32), cmd (N,2 float32), meta (N, 구조체 배열).
"""
import numpy as np

N_BEAMS = 180
BIN_DEG = 2.0
RANGE_MIN = 0.05
RANGE_MAX = 3.0
BEAM_CENTERS_DEG = -180.0 + BIN_DEG * np.arange(N_BEAMS) + BIN_DEG / 2
BEAM_CENTERS_RAD = np.radians(BEAM_CENTERS_DEG)

META_DTYPE = np.dtype([
    ("episode_id", "<i4"),
    ("source", "<U16"),
    ("condition", "<U8"),
    ("obstacle_seed", "<i8"),
    ("t", "<f4"),
])


def bin_scan(angles_rad, ranges_m):
    """임의 각도의 라이다 점들을 180칸 정규화 스캔으로 바꾼다.

    angles_rad: 로봇 좌표계 각도 (0 = 앞, 반시계 +). 범위 밖이면 [-pi, pi)로 감는다.
    ranges_m:   거리 [m]. 0 이하, inf, nan은 무효.
    """
    a = np.asarray(angles_rad, dtype=np.float64)
    r = np.asarray(ranges_m, dtype=np.float64)
    a = (a + np.pi) % (2 * np.pi) - np.pi
    idx = np.floor((np.degrees(a) + 180.0) / BIN_DEG).astype(np.int64)
    idx = np.clip(idx, 0, N_BEAMS - 1)
    valid = np.isfinite(r) & (r > 0.0)
    out = np.full(N_BEAMS, np.inf)
    np.minimum.at(out, idx[valid], r[valid])
    out[~np.isfinite(out)] = RANGE_MAX
    out = np.clip(out, RANGE_MIN, RANGE_MAX) / RANGE_MAX
    return out.astype(np.float32)


def laserscan_to_bins(angle_min, angle_increment, ranges, yaw_offset_rad=0.0):
    """ROS sensor_msgs/LaserScan 값으로 180칸을 만든다 (실제 로봇 노드용).

    yaw_offset_rad: 라이다 0도가 로봇 앞과 다르게 달렸을 때 더할 각도 (라이다 좌표 -> 로봇 좌표).
    """
    r = np.asarray(ranges, dtype=np.float64)
    a = angle_min + angle_increment * np.arange(len(r)) + yaw_offset_rad
    return bin_scan(a, r)


def make_meta(n, episode_id, source, condition, obstacle_seed, t):
    m = np.zeros(n, dtype=META_DTYPE)
    m["episode_id"] = episode_id
    m["source"] = source
    m["condition"] = condition
    m["obstacle_seed"] = obstacle_seed
    m["t"] = t
    return m


def save_dataset(path, scan, cmd, meta):
    scan = np.asarray(scan, dtype=np.float32).reshape(-1, N_BEAMS)
    cmd = np.asarray(cmd, dtype=np.float32).reshape(-1, 2)
    meta = np.asarray(meta, dtype=META_DTYPE)
    assert len(scan) == len(cmd) == len(meta)
    np.savez_compressed(path, scan=scan, cmd=cmd, meta=meta)


def load_dataset(path):
    z = np.load(path, allow_pickle=False)
    return z["scan"], z["cmd"], z["meta"]


def concat(parts):
    """[(scan, cmd, meta), ...] -> (scan, cmd, meta)"""
    parts = [p for p in parts if len(p[0])]
    if not parts:
        return (np.zeros((0, N_BEAMS), np.float32), np.zeros((0, 2), np.float32),
                np.zeros(0, META_DTYPE))
    return (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]),
            np.concatenate([p[2] for p in parts]))

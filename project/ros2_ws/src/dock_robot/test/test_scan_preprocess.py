"""스캔 전처리 시험 (180칸, 2도, 로봇 좌표, 무효 -> 3.0, [0.05, 3.0] / 3.0)."""
import importlib.util
import math
import os
from pathlib import Path

import numpy as np
import pytest

from dock_robot.scan_preprocess import (beam_centers_deg, bin_scan, in_mask, parse_mask, preprocess_scan,
                                        scan_angles)
from dock_robot.synthetic import dock_in_robot, make_scene, robot_pose_for, simulate_scan


def repo_file(rel):
    roots = [os.environ.get('DOCK_REPO_ROOT', ''), str(Path(__file__).resolve().parents[5])]
    for r in roots:
        if r and (Path(r) / rel).exists():
            return Path(r) / rel
    return None


def one_point(angle_deg, r, **kw):
    return bin_scan(np.radians([angle_deg]), [r], **kw)


def test_beam_centers():
    c = beam_centers_deg()
    assert c.shape == (180,)
    assert c[0] == pytest.approx(-179.0)
    assert c[89] == pytest.approx(-1.0)
    assert c[90] == pytest.approx(1.0)
    assert c[179] == pytest.approx(179.0)


def test_bins_and_min():
    x = one_point(0.0, 1.5)              # 0도 = 칸 90 ([0, 2) 도)
    assert x.dtype == np.float32 and x.shape == (180,)
    assert x[90] == pytest.approx(0.5)
    assert np.all(np.delete(x, 90) == 1.0)
    assert one_point(-0.5, 1.5)[89] == pytest.approx(0.5)
    assert one_point(179.9, 1.5)[179] == pytest.approx(0.5)
    assert one_point(-180.0, 1.5)[0] == pytest.approx(0.5)
    assert one_point(180.0, 1.5)[0] == pytest.approx(0.5)   # 180 = -180
    x = bin_scan(np.radians([10.2, 11.5, 10.9]), [2.0, 1.2, 0.9])   # 같은 칸 [10, 12) -> 최솟값
    assert x[95] == pytest.approx(0.3)


def test_invalid_and_clip():
    x = bin_scan(np.radians([0.5, 2.5, 4.5, 6.5, 8.5, 10.5]), [np.inf, np.nan, 0.0, -1.0, 0.01, 10.0])
    assert np.all(x[90:94] == 1.0)       # 무효 -> 3.0 -> 1.0
    assert x[94] == pytest.approx(0.05 / 3.0)
    assert x[95] == pytest.approx(1.0)
    assert x.min() >= 0.05 / 3.0 - 1e-7 and x.max() <= 1.0


def test_yaw_offset_flip_and_shift():
    # 라이다 0도 = 로봇 왼쪽(+90도)으로 단 경우
    x = preprocess_scan([1.5], 0.0, 0.01, yaw_offset=math.pi / 2)
    assert x[135] == pytest.approx(0.5)  # +90도 칸 = (90+180)/2
    # 뒤집어 단 경우: 라이다 +30도 -> 로봇 -30도
    x = preprocess_scan([1.5], math.radians(30.0), 0.01, flip=True)
    assert x[75] == pytest.approx(0.5)
    # 라이다가 바퀴축 앞 0.1m: 앞 0.5m 점 -> 로봇 원점에서 0.6m
    x = preprocess_scan([0.5], 0.0, 0.01, laser_x=0.1)
    assert x[90] == pytest.approx(0.2)


def test_scan_angles_wrap():
    a = scan_angles(4, math.pi, math.pi / 2)   # 180, 270, 360, 450 -> -180, -90, 0, 90
    assert np.allclose(np.degrees(a), [-180, -90, 0, 90])


def test_mask():
    m = parse_mask('100,140; 170,-170')
    assert m == [(100.0, 140.0), (170.0, -170.0)]
    assert in_mask(np.radians([120, 90, 175, -175, 0]), m).tolist() == [True, False, True, True, False]
    x = bin_scan(np.radians([120.5, 0.5]), [0.3, 0.3], mask=m)
    assert x[150] == 1.0 and x[90] == pytest.approx(0.1)
    assert parse_mask('') == []


def test_synthetic_dock_scan_looks_right():
    rng = np.random.default_rng(3)
    x, y, th = robot_pose_for(0.5, 0.0, 0.0)
    segs = make_scene(rng, back_wall=True)
    r, amin, inc = simulate_scan(x, y, th, segs, rng=None, noise=0.0)
    s = preprocess_scan(r, amin, inc)
    px, py, _ = dock_in_robot(x, y, th)
    # 앞 칸(89, 90)은 판까지 거리 = 0.5 + contact_offset(0.12)
    assert s[89] * 3.0 == pytest.approx(px, abs=0.01)
    assert s[90] * 3.0 == pytest.approx(px, abs=0.01)
    # 팔 때문에 옆 칸은 판보다 가까움
    assert s[80] < s[90] and s[100] < s[90]


def test_matches_learning_datafmt():
    """학습 쪽 project/learning/datafmt.py 와 같은 결과인지 (저장소가 있을 때만)."""
    f = repo_file('project/learning/datafmt.py')
    if f is None:
        pytest.skip('project/learning/datafmt.py 없음 (DOCK_REPO_ROOT로 저장소 위치를 줄 수 있음)')
    spec = importlib.util.spec_from_file_location('datafmt', f)
    dfm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dfm)
    rng = np.random.default_rng(0)
    for n in (360, 500, 720, 1000):
        r = rng.uniform(0.0, 5.0, n)
        r[rng.random(n) < 0.1] = np.inf
        r[rng.random(n) < 0.05] = 0.0
        yaw = rng.uniform(-3, 3)
        amin, inc = -math.pi, 2 * math.pi / n
        ours = preprocess_scan(r, amin, inc, yaw_offset=yaw)
        theirs = dfm.laserscan_to_bins(amin, inc, r, yaw_offset_rad=yaw)
        assert np.array_equal(ours, theirs)

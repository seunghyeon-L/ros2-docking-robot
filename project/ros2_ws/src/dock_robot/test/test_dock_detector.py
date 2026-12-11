"""V자 충전대 인식 시험 (가짜 스캔: 잡음, 빠진 빔, 벽, 상자, 여러 자세). pytest -s 로 보면 숫자가 나옴.

가짜 라이다: 한 바퀴 500빔(0.72도, RPLIDAR C1 10Hz 근사 - 실제 빔 수는 미확인), 거리 잡음 가우스.
맞음 기준: |d 오차| < 5cm, |alpha 오차| < 5도, |phi 오차| < 10도.
"""
import math

import numpy as np
import pytest

from dock_robot.fuzzy import dock_errors
from dock_robot.scan_preprocess import scan_angles
from dock_robot.synthetic import box_segments, dock_in_robot, make_scene, robot_pose_for, simulate_scan
from dock_robot.v_detector import DetectorParams, DockCandidate, DockTracker, detect

C_OFF = 0.12      # 바퀴축~앞 접점 (12/12 결정 기본값)


def run_batch(seed, n, noise, dropout=0.02, r_range=(0.05, 1.2), beta=25, alpha=25, boxes=(0, 5),
              corridor=True, laser_yaw=0.0, laser_flip=False):
    rng = np.random.default_rng(seed)
    P = DetectorParams()
    good, errs, wrong, miss = 0, [], 0, 0
    for _ in range(n):
        r = rng.uniform(*r_range)
        x, y, th = robot_pose_for(r, rng.uniform(-beta, beta), rng.uniform(-alpha, alpha), C_OFF)
        segs = make_scene(rng, back_wall=rng.random() < 0.7, side_wall=rng.random() < 0.3,
                          n_boxes=int(rng.integers(*boxes)), corridor=(x, y) if corridor else None)
        rr, amin, inc = simulate_scan(x, y, th, segs, rng, noise=noise, dropout=dropout,
                                      laser_yaw=laser_yaw, laser_flip=laser_flip)
        a = scan_angles(rr.size, amin, inc, laser_yaw, laser_flip)
        c = detect(a, rr, P)
        px, py, ax = dock_in_robot(x, y, th)
        d0, a0, p0 = dock_errors(px, py, ax, C_OFF)
        if not c:
            miss += 1
            continue
        d1, a1, p1 = dock_errors(c[0].x, c[0].y, c[0].yaw, C_OFF)
        e = (abs(d1 - d0), abs(a1 - a0), abs((p1 - p0 + 180) % 360 - 180))
        if e[0] < 0.05 and e[1] < 5 and e[2] < 10:
            good += 1
            errs.append(e)
        else:
            wrong += 1
    errs = np.array(errs) if errs else np.zeros((0, 3))
    return good, wrong, miss, errs


def report(name, n, good, wrong, miss, errs):
    med = np.median(errs, axis=0) if len(errs) else [np.nan] * 3
    p95 = np.percentile(errs, 95, axis=0) if len(errs) else [np.nan] * 3
    print(f'\n[{name}] {n}회: 맞음 {good} ({100 * good / n:.1f}%), 틀림 {wrong}, 못 찾음 {miss} | '
          f'오차 중앙값 d {med[0] * 100:.2f}cm alpha {med[1]:.2f}도 phi {med[2]:.2f}도 | '
          f'95% d {p95[0] * 100:.2f}cm alpha {p95[1]:.2f}도 phi {p95[2]:.2f}도')


def test_accuracy_noise_1cm():
    n = 300
    g, w, m, e = run_batch(10, n, noise=0.01)
    report('잡음 1cm, 거리 0.05~1.2m, 축에서 ±25도, 비켜봄 ±25도, 상자 0~4', n, g, w, m, e)
    assert g >= 0.95 * n
    assert np.median(e[:, 0]) < 0.01 and np.median(e[:, 2]) < 2.0


def test_accuracy_noise_2cm():
    n = 200
    g, w, m, e = run_batch(11, n, noise=0.02)
    report('잡음 2cm', n, g, w, m, e)
    assert g >= 0.85 * n


def test_accuracy_far_and_oblique():
    n = 150
    g, w, m, e = run_batch(12, n, noise=0.01, r_range=(0.8, 1.4), beta=35, alpha=30)
    report('멀고 비스듬함: 0.8~1.4m, 축에서 ±35도, 비켜봄 ±30도', n, g, w, m, e)
    assert g >= 0.8 * n


def test_mounting_yaw_and_flip():
    n = 80
    g, w, m, e = run_batch(13, n, noise=0.01, laser_yaw=math.radians(-90), laser_flip=True)
    report('라이다를 -90도 돌리고 뒤집어 단 경우(파라미터로 보정)', n, g, w, m, e)
    assert g >= 0.95 * n


def test_occlusion_report():
    """상자가 로봇~충전대 사이에도 놓일 수 있음 (일부 가려짐). 비율만 보고, 느슨하게 확인."""
    n = 150
    g, w, m, e = run_batch(14, n, noise=0.01, boxes=(2, 6), corridor=False)
    report('가려짐 허용(상자 2~5개가 아무 데나)', n, g, w, m, e)
    assert w <= 0.1 * n      # 가려져서 못 찾는 것은 괜찮지만 엉뚱한 곳을 찾으면 안 됨


def _corner_scene(rng, opening_deg, arm=1.5):
    """충전대 없이 로봇 쪽으로 열린 긴 벽 모서리 (방 모서리)."""
    dist = rng.uniform(0.5, 1.4)
    bear = math.radians(rng.uniform(-30, 30))
    ax, ay = dist * math.cos(bear), dist * math.sin(bear)
    axis = math.atan2(-ay, -ax) + math.radians(rng.uniform(-20, 20))
    h = math.radians(opening_deg / 2)
    segs = []
    for s in (1, -1):
        segs.append([ax, ay, ax + arm * math.cos(axis + s * h), ay + arm * math.sin(axis + s * h)])
    return np.array(segs)


def test_false_positives():
    """충전대가 없는 장면: 90도 방 모서리, 120도 긴 모서리(팔 길이만 다름), 상자 여러 개, 평평한 벽."""
    rng = np.random.default_rng(20)
    P = DetectorParams()
    counts = {}
    n = 100
    for kind in ('corner90', 'corner120_long', 'boxes', 'wall_boxes'):
        fp = 0
        for _ in range(n):
            if kind == 'corner90':
                segs = _corner_scene(rng, 90)
            elif kind == 'corner120_long':
                segs = _corner_scene(rng, 120)
            else:
                segs = [] if kind == 'boxes' else [np.array([[rng.uniform(0.6, 1.5), -2, rng.uniform(0.6, 1.5), 2]])]
                for _ in range(int(rng.integers(3, 8))):
                    s = rng.uniform(0.08, 0.35)
                    segs.append(box_segments(rng.uniform(0.2, 1.4), rng.uniform(-1, 1), s, s * rng.uniform(0.5, 2),
                                             rng.uniform(0, math.pi)))
                segs = np.vstack(segs)
            rr, amin, inc = simulate_scan(0.0, 0.0, 0.0, segs, rng, noise=0.01, dropout=0.02)
            if detect(scan_angles(rr.size, amin, inc), rr, P):
                fp += 1
        counts[kind] = fp
    print(f'\n[오인식] 충전대 없는 장면 각 {n}개에서 (한 프레임) 찾았다고 한 수: {counts}')
    # 방 모서리·긴 벽은 거의 안 잡아야 함. 상자를 1.4m 안에 3~7개 빽빽이 무작위로 두면 우연히 V자가 생겨
    # 몇 %는 잡힘(모양으로는 못 가림) -> 지금 수준을 기록해 두고 나빠지지 않는지만 봄
    assert counts['corner90'] <= 3
    assert counts['corner120_long'] <= 3
    assert counts['boxes'] <= 15
    assert counts['wall_boxes'] <= 20


def _cand(x, y, yaw):
    return DockCandidate(x, y, yaw, 20, 20, 0, 0.005, 20.0, 'pair')


def test_tracker_confirm_hold_and_spike():
    tr = DockTracker(alpha=0.5, gate_dist=0.12, confirm=2, hold_sec=0.3)
    tr.update(0.0, [_cand(1.0, 0.0, math.pi)])
    assert not tr.found(0.0)                         # 한 번만으로는 안 믿음
    tr.update(0.1, [_cand(1.01, 0.0, math.pi)])
    assert tr.found(0.1)
    tr.update(0.2, [_cand(0.3, 0.5, math.pi)])       # 한 번 튄 값 -> 무시
    assert tr.track[0] == pytest.approx(1.01, abs=0.02)
    tr.update(0.3, [])                               # 못 봄 -> hold 안에서는 found
    assert tr.found(0.35)
    assert not tr.found(0.5)
    # 오도메트리로 옮기기: 로봇이 앞으로 0.1m 가면 충전대는 0.1m 가까워짐
    tr.predict(0.1, 0.0, 0.0)
    assert tr.track[0] == pytest.approx(0.91, abs=0.02)
    # 로봇이 왼쪽으로 10도 돌면 충전대는 오른쪽(-)으로 보임
    tr.predict(0.0, 0.0, math.radians(10))
    assert math.atan2(tr.track[1], tr.track[0]) == pytest.approx(math.radians(-10), abs=1e-6)


def test_tracker_switches_after_switch_frames():
    tr = DockTracker(confirm=2)                      # 기본 switch=5 (시뮬레이터와 같음)
    for t in (0.0, 0.1):
        tr.update(t, [_cand(1.0, 0.0, math.pi)])
    for k in range(4):
        tr.update(0.2 + 0.1 * k, [_cand(0.5, 0.4, math.pi)])
    assert tr.track[0] == pytest.approx(1.0)         # 4번으로는 안 바뀜
    tr.update(0.6, [_cand(0.5, 0.4, math.pi)])       # 5번째 -> 갈아탐
    assert tr.track[0] == pytest.approx(0.5) and tr.found(0.6)


def test_tracker_hold_with_and_without_odom():
    tr = DockTracker(confirm=1)                      # 기본 hold 3초 (오도메트리로 옮기는 동안)
    tr.update(0.0, [_cand(1.0, 0.0, math.pi)])
    assert tr.found(2.9) and not tr.found(3.1)
    assert not tr.found(0.5, hold=0.3)               # 오도메트리가 없을 때 노드가 쓰는 짧은 유지

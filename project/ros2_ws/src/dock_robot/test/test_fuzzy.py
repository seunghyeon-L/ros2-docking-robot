"""퍼지 제어기가 원본 project/sw/fuzzy_docking.py 와 같은 값을 내는지."""
import importlib.util
import math
import os
from pathlib import Path

import numpy as np
import pytest

from dock_robot import fuzzy


def repo_file(rel):
    roots = [os.environ.get('DOCK_REPO_ROOT', ''), str(Path(__file__).resolve().parents[5])]
    for r in roots:
        if r and (Path(r) / rel).exists():
            return Path(r) / rel
    return None


@pytest.fixture(scope='module')
def original():
    f = repo_file('project/sw/fuzzy_docking.py')
    if f is None:
        pytest.skip('project/sw/fuzzy_docking.py 없음 (DOCK_REPO_ROOT로 저장소 위치를 줄 수 있음)')
    spec = importlib.util.spec_from_file_location('fuzzy_docking_original', f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_same_tables(original):
    assert fuzzy.V == original.V
    assert fuzzy.W == original.W
    assert fuzzy.RULES == original.RULES
    assert set(fuzzy.D_SETS) == set(original.D_SETS)
    assert set(fuzzy.A_SETS) == set(original.A_SETS)


def test_same_outputs_on_grid(original):
    n, worst = 0, 0.0
    for d in np.linspace(-0.1, 1.3, 141):
        for a in np.linspace(-45, 45, 181):
            v0, w0 = original.fuzzy_dock(float(d), float(a))
            v1, w1 = fuzzy.fuzzy_dock(float(d), float(a))
            worst = max(worst, abs(v0 - v1), abs(w0 - w1))
            n += 1
    print(f'\n퍼지 원본 비교: {n}점, 최대 차이 {worst:.2e}')
    assert worst == 0.0


def test_known_points(original):
    # 원본 __main__ 예시와 같은 값
    for d, a in [(0.9, 0), (0.9, 12), (0.45, -8), (0.15, 0), (0.15, 22)]:
        assert fuzzy.fuzzy_dock(d, a) == original.fuzzy_dock(d, a)
    assert fuzzy.fuzzy_dock(0.9, 0) == pytest.approx((0.12, 0.0))
    assert fuzzy.fuzzy_dock(0.15, 0) == pytest.approx((0.05, 0.0))
    assert fuzzy.fuzzy_dock(0.9, 40)[1] > 0     # 왼쪽 -> 왼쪽으로 돎(+)
    assert fuzzy.fuzzy_dock(0.9, -40)[1] < 0


def test_dock_errors_and_aim():
    # 판 가운데가 로봇 앞 1m, 축이 로봇을 똑바로 봄
    d, alpha, phi = fuzzy.dock_errors(1.0, 0.0, math.pi, 0.075)
    assert d == pytest.approx(0.925) and alpha == pytest.approx(0.0) and abs(phi) == pytest.approx(0.0, abs=1e-9)
    # 왼쪽에 있으면 alpha +
    _, alpha, _ = fuzzy.dock_errors(1.0, 0.2, math.pi, 0.075)
    assert alpha > 0
    # 축이 로봇 쪽에서 반시계로 10도 돌아가 있으면 phi = +10 (들어가는 방향이 왼쪽)
    _, _, phi = fuzzy.dock_errors(1.0, 0.0, math.pi + math.radians(10), 0.075)
    assert phi == pytest.approx(10.0)
    # aim_ahead: 축 위 앞쪽 min(0.25, 0.6 d)
    gx, gy = fuzzy.aim_point(1.0, 0.0, math.pi / 2, 1.0, True)
    assert (gx, gy) == pytest.approx((1.0, 0.25))
    gx, gy = fuzzy.aim_point(1.0, 0.0, math.pi / 2, 0.3, True)
    assert (gx, gy) == pytest.approx((1.0, 0.18))
    assert fuzzy.aim_point(1.0, 0.0, math.pi / 2, 0.1, True) == (1.0, 0.0)
    assert fuzzy.aim_point(1.0, 0.0, math.pi / 2, 1.0, False) == (1.0, 0.0)


def test_aim_matches_learning_simulator():
    """겨누는 점·d·alpha가 2D 시뮬레이터 기준선(learning/vdetect.dock_to_inputs)과 같은지 (저장소가 있을 때만)."""
    import sys
    f = repo_file('project/learning/vdetect.py')
    if f is None:
        pytest.skip('project/learning/vdetect.py 없음')
    sys.path.insert(0, str(f.parent))
    try:
        import dock_config
        import vdetect
    finally:
        sys.path.pop(0)
    rng = np.random.default_rng(3)
    for _ in range(300):
        cx, cy = rng.uniform(0.1, 1.5), rng.uniform(-0.6, 0.6)
        phi = math.pi + rng.uniform(-0.8, 0.8)
        for lead in (True, False):
            d0, a0 = vdetect.dock_to_inputs({'c': (cx, cy), 'phi': phi}, lead)
            v1, w1, d1, a1 = fuzzy.fuzzy_from_pose(cx, cy, phi, dock_config.CONTACT_X, aim_ahead=lead)
            assert d1 == pytest.approx(d0, abs=1e-9) and a1 == pytest.approx(a0, abs=1e-9)
            assert (v1, w1) == pytest.approx(fuzzy.fuzzy_dock(max(d0, 0.0), a0))


def test_closed_loop_kinematic_sim():
    """단순 운동학 + 이상적 인식으로 정면 근처에서 붙는지 (sim_docking.py와 같은 조건 일부)."""
    rng = np.random.default_rng(1)
    ok = 0
    N = 60
    for _ in range(N):
        r = rng.uniform(0.4, 1.0)
        b = math.radians(rng.uniform(-5, 5))
        al = math.radians(rng.uniform(-30, 30))
        c_off = 0.12
        cx, cy = r * math.cos(b), r * math.sin(b)
        th = math.atan2(-cy, -cx) - al
        x, y = cx - c_off * math.cos(th), cy - c_off * math.sin(th)
        for _ in range(4000):
            fx, fy = x + c_off * math.cos(th), y + c_off * math.sin(th)
            if fx <= 0.0:
                ang = (th - math.pi + math.pi) % (2 * math.pi) - math.pi
                ok += abs(fy) <= 0.02 and abs(math.degrees(ang)) <= 10
                break
            # 로봇 좌표 판 가운데
            c, s = math.cos(-th), math.sin(-th)
            px, py = c * (-x) - s * (-y), s * (-x) + c * (-y)
            v, w, _, _ = fuzzy.fuzzy_from_pose(px, py, -th, c_off)
            x += v * math.cos(th) * 0.01
            y += v * math.sin(th) * 0.01
            th += w * 0.01
    print(f'\n퍼지 닫힌 고리(이상적 인식, 출발 ±5도): {ok}/{N}')
    assert ok >= 0.9 * N

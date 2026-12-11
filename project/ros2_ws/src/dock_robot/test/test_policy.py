"""정책(numpy MLP) 시험: 무작위 .npz로 앞먹임 계산."""
import time

import numpy as np
import pytest

from dock_robot.mlp_policy import MlpPolicy, save_random_policy
from dock_robot.scan_preprocess import preprocess_scan
from dock_robot.synthetic import make_scene, robot_pose_for, simulate_scan


def test_forward_matches_manual(tmp_path):
    path = save_random_policy(str(tmp_path / 'p.npz'), seed=5, v_max=0.12, w_max=0.6)
    pol = MlpPolicy(path)
    assert pol.n_beams == 180 and pol.range_max == pytest.approx(3.0)
    z = np.load(path)
    x = np.random.default_rng(0).uniform(0.0167, 1.0, 180).astype(np.float32)
    h = np.maximum(x @ z['W1'] + z['b1'], 0)
    h = np.maximum(h @ z['W2'] + z['b2'], 0)
    y = np.tanh(h @ z['W3'] + z['b3']) * np.array([0.12, 0.6])
    out = pol(x)
    assert out.shape == (2,)
    assert np.allclose(out, y, atol=1e-6)
    assert abs(out[0]) <= 0.12 + 1e-7 and abs(out[1]) <= 0.6 + 1e-7


def test_batch_and_bounds(tmp_path):
    pol = MlpPolicy(save_random_policy(str(tmp_path / 'p.npz'), seed=1, v_max=0.1, w_max=0.5))
    X = np.random.default_rng(1).uniform(0, 1, (64, 180)).astype(np.float32)
    Y = pol(X)
    assert Y.shape == (64, 2)
    assert np.all(np.abs(Y[:, 0]) <= 0.1 + 1e-7) and np.all(np.abs(Y[:, 1]) <= 0.5 + 1e-7)
    assert np.allclose(Y[3], pol(X[3]), atol=1e-6)


def test_bad_files(tmp_path):
    p = tmp_path / 'bad.npz'
    np.savez(p, W1=np.zeros((180, 4), np.float32))
    with pytest.raises(ValueError):
        MlpPolicy(str(p))
    good = dict(np.load(save_random_policy(str(tmp_path / 'g.npz'))))
    good['W2'] = np.zeros((10, 256), np.float32)
    np.savez(tmp_path / 'shape.npz', **good)
    with pytest.raises(ValueError):
        MlpPolicy(str(tmp_path / 'shape.npz'))


def test_on_synthetic_scan_and_speed(tmp_path):
    pol = MlpPolicy(save_random_policy(str(tmp_path / 'p.npz')))
    rng = np.random.default_rng(2)
    x, y, th = robot_pose_for(0.6, 5, -5)
    r, amin, inc = simulate_scan(x, y, th, make_scene(rng), rng, noise=0.01)
    s = preprocess_scan(r, amin, inc, n_beams=pol.n_beams, range_min=pol.range_min, range_max=pol.range_max)
    t0 = time.perf_counter()
    for _ in range(200):
        out = pol(s)
    ms = (time.perf_counter() - t0) / 200 * 1000
    print(f'\n정책 앞먹임 1회 {ms:.3f} ms (이 컴퓨터)')
    assert np.all(np.isfinite(out))
    assert ms < 5.0

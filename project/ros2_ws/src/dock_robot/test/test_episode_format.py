"""에피소드 기록 형식이 학습 쪽 project/learning/datafmt.py 와 합쳐지는지."""
import importlib.util
import os
from pathlib import Path

import numpy as np
import pytest

rclpy = pytest.importorskip('rclpy')   # 노드 모듈이 rclpy를 가져옴 (ROS 환경에서만)
from dock_robot.episode_recorder_node import META_DTYPE  # noqa: E402


def repo_file(rel):
    roots = [os.environ.get('DOCK_REPO_ROOT', ''), str(Path(__file__).resolve().parents[5])]
    for r in roots:
        if r and (Path(r) / rel).exists():
            return Path(r) / rel
    return None


def test_meta_dtype_matches_learning(tmp_path):
    f = repo_file('project/learning/datafmt.py')
    if f is None:
        pytest.skip('project/learning/datafmt.py 없음')
    spec = importlib.util.spec_from_file_location('datafmt', f)
    dfm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dfm)
    assert META_DTYPE == dfm.META_DTYPE
    # 기록기처럼 만든 파일을 학습 쪽 load_dataset/concat으로 읽기
    n = 5
    meta = np.zeros(n, dtype=META_DTYPE)
    meta['episode_id'] = 3
    meta['source'] = np.where([0, 1, 1, 0, 0], 'real_interv', 'real_fuzzy')
    meta['condition'] = 'clutter'
    meta['obstacle_seed'] = -1
    meta['t'] = np.arange(n) * 0.1
    p = tmp_path / 'ep.npz'
    np.savez_compressed(p, scan=np.ones((n, 180), np.float32), cmd=np.zeros((n, 2), np.float32), meta=meta,
                        intervention=np.array([0, 1, 1, 0, 0], bool), info=np.array('{"result": "success"}'))
    s, c, m = dfm.load_dataset(p)
    sim = (np.ones((2, 180), np.float32), np.zeros((2, 2), np.float32),
           dfm.make_meta(2, 0, 'sim_teacher', 'clean', 7, np.zeros(2)))
    S, C, M = dfm.concat([sim, (s, c, m)])
    assert S.shape == (7, 180) and M.shape == (7,)
    # source 글자가 잘리지 않고 그대로 저장되는지 (<U16)
    assert sorted(set(M['source'].tolist())) == ['real_fuzzy', 'real_interv', 'sim_teacher']

"""에피소드 기록 형식이 학습 쪽 project/learning/datafmt.py 와 합쳐지는지."""
import importlib.util
import os
from pathlib import Path

import numpy as np
import pytest

rclpy = pytest.importorskip('rclpy')   # 노드 모듈이 rclpy를 가져옴 (ROS 환경에서만)
from dock_robot.episode_recorder_node import META_DTYPE, EpisodeRecorder, episode_arrays  # noqa: E402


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


def _fake_rec(n=6):
    return dict(id=4, controller='fuzzy', condition='clutter', t=[0.1 * k for k in range(n)],
                scan=[np.full(180, 0.5, np.float32)] * n, cmd=[(0.1, 0.2)] * n, cmd_sent=[(0.0, 0.0)] * n,
                interv=[False, True, True, False, False, False], contact=[False] * (n - 1) + [True],
                odom=[(0.0, 0.0, 0.0)] * n)


def test_finetune_real_reads_recorder_file(tmp_path):
    """기록기가 실제로 쓰는 배열(episode_arrays)을 학습 쪽 finetune_real.load_real_episode가 읽는지."""
    f = repo_file('project/learning/finetune_real.py')
    if f is None:
        pytest.skip('project/learning/finetune_real.py 없음')
    import sys
    sys.path.insert(0, str(f.parent))
    try:
        spec = importlib.util.spec_from_file_location('finetune_real', f)
        ftr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ftr)
    finally:
        sys.path.pop(0)
    # 접점으로 끝났지만 사람이 아직 판정 안 함 -> success 키 없음 -> finetune_real은 '모름'(성공으로 안 씀)
    p = tmp_path / 'ep_0004_fuzzy_clutter_x.npz'
    np.savez_compressed(p, **episode_arrays(_fake_rec(), contact=True, success=None), info=np.array('{}'))
    ep, notes = ftr.load_real_episode(str(p))
    assert ep is not None, notes
    assert ep['n'] == 6 and ep['inter'].tolist() == [False, True, True, False, False, False]
    assert ep['success'] is None
    assert "key 'intervention'" in notes[-1] and '성공 출처 없음' in notes[-1]
    z = np.load(p)
    assert set(z.files) >= {'scan', 'cmd', 'cmd_sent', 'meta', 'intervention', 'contact_flags', 'contact', 'odom', 't'}
    assert 'success' not in z.files and 'dock_contact' not in z.files and bool(z['contact'])
    # 사람이 판정한 경우만 success
    for verdict in (True, False):
        f2 = tmp_path / f'v_{verdict}.npz'
        np.savez_compressed(f2, **episode_arrays(_fake_rec(), contact=True, success=verdict))
        ep, notes = ftr.load_real_episode(str(f2))
        assert ep['success'] is verdict and "key 'success'" in notes[-1]


@pytest.fixture(scope='module')
def ros():
    rclpy.init()
    yield
    rclpy.shutdown()


def test_csv_rows_contact_fail_abort(ros, tmp_path):
    """접점 -> result=contact, success_manual 빈칸 / fail -> 0 / abort -> npz 없이 한 줄."""
    import csv
    from rclpy.parameter import Parameter
    from std_msgs.msg import Bool
    from std_srvs.srv import Trigger
    node = EpisodeRecorder(parameter_overrides=[Parameter('data_dir', value=str(tmp_path)),
                                                Parameter('enable_controller', value=False)])
    try:
        def start():
            assert node._srv_start(Trigger.Request(), Trigger.Response()).success
            for _ in range(3):
                node.scan, node.t_scan = np.full(180, 0.5, np.float32), node.now()
                node._on_tick()
        start()
        for _ in range(3):
            m = Bool()
            m.data = True
            node._on_contact(m)
        m.data = False
        node._on_contact(m)
        start()
        node._srv_end(Trigger.Response(), 'fail')
        start()
        node._srv_abort(Trigger.Request(), Trigger.Response())
        with open(tmp_path / 'episodes.csv', encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh))
        assert [r['result'] for r in rows] == ['contact', 'fail', 'abort']
        assert [r['contact'] for r in rows] == ['1', '0', '0']
        assert [r['success_manual'] for r in rows] == ['', '0', '']
        assert rows[2]['file'] == '' and rows[0]['file'].endswith('.npz')
        assert {'lateral_cm', 'heading_deg', 'failure_cause', 'time_to_dock', 'start_pose'} <= set(rows[0])
        assert len(list((tmp_path / 'episodes').glob('*.npz'))) == 2
    finally:
        node.destroy_node()


def test_intervention_rows_keep_last_human_command(ros, tmp_path):
    from rclpy.parameter import Parameter
    node = EpisodeRecorder(parameter_overrides=[Parameter('data_dir', value=str(tmp_path))])
    try:
        t0 = node.now()
        node.teleop_cmd, node.t_teleop = (0.08, 0.3), t0          # 사람이 키를 누름
        node.cmd, node.t_cmd = (0.08, 0.3), t0                    # twist_mux가 그대로 내보냄
        cmd, sent, interv = node.row_commands(t0 + 0.4)           # 0.4초 뒤: /cmd_vel은 0.3초 넘어 0
        assert interv and cmd == (0.08, 0.3) and sent == (0.0, 0.0)
        cmd, sent, interv = node.row_commands(t0 + 0.6)           # 0.5초 넘음 -> 개입 끝
        assert not interv and cmd == (0.0, 0.0)
        node.cmd, node.t_cmd = (0.12, -0.1), t0 + 0.6             # 자동 명령
        cmd, sent, interv = node.row_commands(t0 + 0.65)
        assert not interv and cmd == (0.12, -0.1) == sent
    finally:
        node.destroy_node()

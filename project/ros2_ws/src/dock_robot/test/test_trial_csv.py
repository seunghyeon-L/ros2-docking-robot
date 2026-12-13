"""실험 진행기 기록표 로직(trial_csv): 원자적 저장·.bak·이어 하기·판정·통계, 그리고 기록기·분석 스크립트와의 호환."""
import importlib.util
import os
from pathlib import Path

import pytest

from dock_robot import trial_csv as tc


def repo_module(rel, name):
    roots = [os.environ.get('DOCK_REPO_ROOT', ''), str(Path(__file__).resolve().parents[5])]
    for r in roots:
        f = Path(r) / rel if r else None
        if f is not None and f.exists():
            spec = importlib.util.spec_from_file_location(name, f)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    pytest.skip(f'{rel} 없음 (DOCK_REPO_ROOT로 저장소 위치를 줄 수 있음)')


FIELDS = ['trial', 'round', 'condition', 'controller', 'start_id', 'start_x_m', 'start_y_m', 'start_heading_deg',
          'success', 'time_s', 'collision', 'interventions', 'failure_cause', 'notes']


def sched(n=4):
    ctrl = ['fuzzy', 'policy_A', 'policy_C_real', 'policy_A']
    return [dict(trial=str(i + 1), round='1', condition='clean', controller=ctrl[i % 4], start_id=f'S{i + 1}',
                 start_x_m='0.8', start_y_m='0.0', start_heading_deg='0', success='', time_s='', collision='',
                 interventions='', failure_cause='', notes='') for i in range(n)]


def test_atomic_write_keeps_bom_and_backup(tmp_path, monkeypatch):
    p = str(tmp_path / 's.csv')
    rows = sched()
    tc.write_csv_atomic(p, FIELDS, rows, 'utf-8-sig')
    assert open(p, 'rb').read(3) == b'\xef\xbb\xbf'
    fields, got, enc = tc.read_csv(p)
    assert fields == FIELDS and enc == 'utf-8-sig' and got == rows
    first = open(p, 'rb').read()
    got[0]['notes'] = '한글 메모, 쉼표'
    tc.write_csv_atomic(p, fields, got, enc)
    assert open(p + '.bak', 'rb').read() == first                     # 직전 판
    assert tc.read_csv(p)[1][0]['notes'] == '한글 메모, 쉼표'
    # 바꿔치기 직전에 죽어도 원래 파일은 그대로
    before = open(p, 'rb').read()

    def boom(*a):
        raise OSError('꺼짐')
    monkeypatch.setattr(tc.os, 'replace', boom)
    got[0]['success'] = '1'
    with pytest.raises(OSError):
        tc.write_csv_atomic(p, fields, got, enc)
    monkeypatch.undo()
    assert open(p, 'rb').read() == before


def test_number_requires_explicit_value():
    assert tc.parse_number('') is None and tc.parse_number('   ') is None   # 그냥 Enter는 0이 아님
    assert tc.parse_number('0') == 0.0 and tc.parse_number('-1.5') == -1.5 and tc.parse_number('+0,8') == 0.8
    for bad in ('x', 'abc', '1cm', '--2', 'nan', 'inf', '1e3'):
        assert tc.parse_number(bad) is None


def test_judge_and_cause():
    assert tc.judge(2.0, -10.0, False)
    assert not tc.judge(2.01, 0.0, False) and not tc.judge(0.0, 10.1, False) and not tc.judge(0.0, 0.0, True)
    assert tc.suggest_cause('timeout') == '4'
    assert tc.suggest_cause('contact', 0.5, 1.0, wing_first=True) == '1'
    assert tc.suggest_cause('contact', 3.0, 1.0) == '5'
    assert tc.suggest_cause('fail') == '6'


def test_pending_resume_and_rows():
    rows = sched()
    tc.fill_schedule_row(rows[0], True, '12.5', False, 0, None, 'ep 3')
    tc.fill_schedule_row(rows[1], False, None, True, 2, '물건 충돌', 'ep 4; 메모')
    rows[2]['notes'] = 'ep 5 진행 중'
    assert tc.pending_indices(rows) == [2, 3]
    assert tc.episode_in_notes(rows[2]) == 5
    assert rows[0]['success'] == '1' and rows[0]['time_s'] == '12.50' and rows[0]['failure_cause'] == ''
    assert rows[1]['success'] == '0' and rows[1]['collision'] == '1' and rows[1]['interventions'] == '2'
    tc.clear_schedule_row(rows[0], 'ep3 다시 함')
    assert tc.is_pending(rows[0]) and tc.episode_in_notes(rows[0]) is None   # 'ep3'은 이어 붙이지 않음


def test_episode_rows_and_collect_stats():
    ep = [dict(episode='1', controller='policy_A', start_pose='T1', result='contact', intervention_steps='35'),
          dict(episode='2', controller='policy_A', start_pose='T2', result='timeout', intervention_steps='0'),
          dict(episode='3', controller='policy_A', start_pose='T3', result='abort', intervention_steps='50'),
          dict(episode='4', controller='policy_A', start_pose='S1', result='contact', intervention_steps='10'),
          dict(episode='5', controller='policy_C_real', start_pose='T1', result='contact', intervention_steps='10')]
    st = tc.collect_stats(ep, 'policy_A', 10.0)
    assert st == dict(episodes=2, with_intervention=1, intervention_sec=3.5)
    r = tc.find_episode(ep, 4)
    tc.fill_episode_row(r, False, 3.2, -4.0, '어긋나게 닿음')
    got = (r['success_manual'], r['lateral_cm'], r['heading_deg'], r['failure_cause'])
    assert got == ('0', '3.20', '-4.0', '어긋나게 닿음')
    tc.mark_episode_redo(r, '다시')
    assert r['result'] == 'abort' and r['success_manual'] == ''
    assert tc.find_episode(ep, 99) is None


def test_episode_judged_ignores_recorder_prefill():
    """기록기가 미리 채운 fail/timeout 줄은 '판정 끝'이 아님 -> 이어 할 때 사람에게 물어봄."""
    assert not tc.episode_judged(dict(result='contact', success_manual='', failure_cause=''))
    assert tc.episode_judged(dict(result='contact', success_manual='0', failure_cause='어긋나게 닿음'))
    assert not tc.episode_judged(dict(result='timeout', success_manual='0', failure_cause='timeout'))
    assert tc.episode_judged(dict(result='timeout', success_manual='0', failure_cause='시간 초과'))
    assert not tc.episode_judged(dict(result='fail', success_manual='0', failure_cause=''))
    assert tc.episode_judged(dict(result='fail', success_manual='0', failure_cause='오인식'))


def test_train_starts_match_make_schedule():
    ms = repo_module('project/experiments/make_schedule.py', 'make_schedule_x')
    assert tc.TRAIN_STARTS == ms.TRAIN_STARTS


def test_schedule_round_trip_with_analyze_trials(tmp_path):
    """make_schedule 순서표를 진행기처럼 채우면 analyze_trials가 그대로 세는지."""
    ms = repo_module('project/experiments/make_schedule.py', 'make_schedule_y')
    an = repo_module('project/experiments/analyze_trials.py', 'analyze_trials_y')
    rows = ms.make('clean', 1, 12)
    p = str(tmp_path / 'schedule_clean.csv')
    tc.write_csv_atomic(p, list(rows[0].keys()), [{k: str(v) for k, v in r.items()} for r in rows], 'utf-8-sig')
    fields, rows, enc = tc.read_csv(p)
    tc.fill_schedule_row(rows[0], True, '14.2', False, 0, None, 'ep 1; 옆 +0.5cm 각도 -3도')
    tc.fill_schedule_row(rows[1], False, '30.0', False, 0, '시간 초과', 'ep 2')
    tc.fill_schedule_row(rows[2], True, '11.0', False, 2, None, 'ep 3')          # 개입이 있는 성공 -> 실패로 셈
    tc.write_csv_atomic(p, fields, rows, enc)
    got, notes = an.load([p])
    assert len(got) == 3 and sum(r['success'] for r in got) == 1
    assert {r['controller'] for r in got} <= set(an.ORDER_CTRL)
    assert any('아직 안 한 시도' in n and f'{len(rows) - 3}회' in n for n in notes)
    an.summarize(got)


def test_recorder_can_append_after_our_rewrite(tmp_path):
    """우리가 고쳐 쓴 episodes.csv의 머리줄이 기록기와 같아서 기록기가 그대로 이어 쓰는지 (옛 형식으로 안 봄)."""
    rclpy = pytest.importorskip('rclpy')
    from dock_robot.episode_recorder_node import CSV_FIELDS, EpisodeRecorder
    rclpy.init()
    try:
        from rclpy.parameter import Parameter
        node = EpisodeRecorder(parameter_overrides=[Parameter('data_dir', value=str(tmp_path)),
                                                    Parameter('enable_controller', value=False)])
        rec = dict(id=1, controller='fuzzy', mode='m', condition='clean', start_pose='S1', start_time='t',
                   interv=[True, True, False])
        node._append_csv(rec, 'contact', 3, 10.0, 'a.npz', contact=True, ttd=9.5)
        p = str(tmp_path / 'episodes.csv')
        fields, rows, enc = tc.read_csv(p)
        assert fields == CSV_FIELDS and enc == 'utf-8'
        tc.fill_episode_row(tc.find_episode(rows, 1), True, 0.5, 2.0, '')
        tc.write_csv_atomic(p, fields, rows, enc)
        rec['id'] = 2
        node._append_csv(rec, 'timeout', 3, 30.0, 'b.npz')
        node.destroy_node()
        rows = tc.read_csv(p)[1]
        assert [r['episode'] for r in rows] == ['1', '2'] and rows[0]['success_manual'] == '1'
        assert not list(tmp_path.glob('episodes_old_*'))
    finally:
        rclpy.shutdown()


def test_describe_start_is_seen_by_person_facing_dock():
    """좌표 +y = 충전대를 마주 본 사람의 오른쪽 (gz_geom.start_yaw = pi + heading 과 같은 좌표)."""
    assert tc.describe_start(0.80, 0, 0) == '충전대를 마주 보고, 판에서 80 cm 앞, 가운데, 충전대 축과 나란히'
    assert '오른쪽으로 15 cm' in tc.describe_start('0.8', '0.15', '0')
    s6 = tc.describe_start(1.00, 0.20, -15)
    assert '오른쪽으로 20 cm' in s6 and '오른쪽으로 15도 돌리기' in s6
    assert '왼쪽으로 20도 돌리기' in tc.describe_start(0.60, 0, 20)

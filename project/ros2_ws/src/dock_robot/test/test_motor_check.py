"""첫 모터 시험 도우미의 판정 (ROS 없이)."""
from dock_robot import motor_check as mc


def test_constants_match_guide_table():
    """안내서 7-5 표: (앞으로?, 카운트 +?) -> (dir, enc)"""
    assert mc.constants(True, True) == (1, 1)
    assert mc.constants(True, False) == (1, -1)
    assert mc.constants(False, True) == (-1, -1)
    assert mc.constants(False, False) == (-1, 1)


def test_judge_spin():
    assert mc.judge_spin('left', 300, 0)[0] and mc.judge_spin('right', 2, -300)[0]
    assert '줄어듦' in mc.judge_spin('right', 0, -300)[1]
    for case in (('left', 0, 0), ('left', 0, 300), ('right', 300, 0), ('left', 300, 300)):
        assert not mc.judge_spin(*case)[0], case


def test_cpr_and_describe():
    assert mc.cpr(100, 25300, 10) == 2520
    d = [1, 0, 0, 0, 0, 0, 0, float('nan'), 1, 60, 1, 4, 0, 0, 90.2, 0, 1]
    assert '이상 없음' in mc.describe(d)[1] and '읽힘' in mc.describe(d)[1]
    d[15] = 1
    assert 'EN 버튼' in mc.describe(d)[1]

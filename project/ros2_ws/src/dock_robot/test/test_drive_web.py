"""휴대폰 조종의 판정 (ROS 없이): 값 제한, 시간 초과 정지, 늦게 온 명령 버리기."""
import pytest

pytest.importorskip('termios')          # drive_keys 를 같이 쓰기 때문 (Windows에서는 건너뜀)
from dock_robot import drive_web as dw  # noqa: E402


def test_to_speed_limits():
    assert dw.to_speed(1, 0, 2) == (0.15, 0.0) and dw.to_speed(1, 0.5, 3) == (0.22, 0.6)
    assert dw.to_speed(9, -9, 1) == (0.10, -0.6) and dw.to_speed(1, 0, 99) == (0.10, 0.0)
    for bad in (None, 'x', float('nan'), float('inf'), [1]):
        assert dw.to_speed(bad, bad, 1) == (0.0, 0.0)


def test_gate_stops_then_goes_silent():
    g = dw.Gate()
    assert g.out(0.0) is None                       # 켠 뒤 명령이 없으면 아무것도 안 보냄
    g.put(0.1, 0.0, 10.0, 'a', 1)
    assert g.out(10.0) == (0.1, 0.0) and g.out(10.34) == (0.1, 0.0)
    assert g.out(10.36) == (0.0, 0.0) and g.out(10.80) == (0.0, 0.0)
    assert g.out(10.90) is None


def test_release_stops_and_late_command_is_dropped():
    g = dw.Gate()
    g.put(0.1, 0.0, 1.0, 'a', 1)
    assert g.out(1.0) == (0.1, 0.0)
    assert g.put(0.0, 0.0, 1.1, 'a', 3) and g.out(1.1) == (0.0, 0.0)
    assert not g.put(0.1, 0.0, 1.2, 'a', 2) and g.out(1.2) == (0.0, 0.0)


def test_page_has_no_outside_resource():
    assert 'http://' not in dw.PAGE and 'https://' not in dw.PAGE and '//cdn' not in dw.PAGE

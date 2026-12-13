"""방향키 조종의 판정 (ROS·터미널 없이)."""
import math

import pytest

pytest.importorskip('termios')
from dock_robot import drive_keys as dk  # noqa: E402


def test_decode_takes_last_key():
    assert dk.decode('\x1b[A\x1b[A\x1b[D') == '\x1b[D' and dk.decode('ww ') == ' '
    assert dk.KEYS[dk.decode('\x1b[A')] == (1, 0) and dk.KEYS['a'] == (0, 1)


def test_blocked_looks_only_where_it_goes():
    wall_front, side, body = (0.2, 0.05), (0.2, 0.3), (0.05, 0.0)
    assert dk.blocked([wall_front, side, body], 1) == 0.2
    assert dk.blocked([wall_front], -1) == math.inf and dk.blocked([(-0.2, 0.0)], -1) == 0.2
    assert dk.blocked([side, body], 1) == math.inf

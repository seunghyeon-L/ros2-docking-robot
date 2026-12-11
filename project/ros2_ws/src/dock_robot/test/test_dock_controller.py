"""DockController / FuzzyDock 동작 시험: 켜기·끄기, 접점 디바운스, /dock/state 끊김, 마지막 직진 뒤 정지,
찾기 회전, 멈춤(밀기) 감시, 접점이 닿아 있을 때 켜기 거절. (노드를 돌리지 않고 메서드를 직접 부름)"""
import pytest

rclpy = pytest.importorskip('rclpy')
from std_msgs.msg import Bool  # noqa: E402
from std_srvs.srv import SetBool  # noqa: E402

from dock_robot.fuzzy_dock_node import FuzzyDock  # noqa: E402

FAR = [1.0, 0.8, 0.0, 0.0, 0.92, 0.0, 180.0, 30.0]     # 앞 0.8m, 정면
NEAR = [1.0, 0.05, 0.0, 0.0, 0.17, 0.0, 180.0, 30.0]   # 접점 앞 5cm
LOST = [0.0] + [float('nan')] * 7


@pytest.fixture(scope='module')
def ros():
    rclpy.init()
    yield
    rclpy.shutdown()


@pytest.fixture
def node(ros):
    n = FuzzyDock()
    n.out = []
    n.publish = lambda v, w: (n.out.append((v, w)), setattr(n, 'last_out', (v, w)))
    yield n
    n.destroy_node()


def enable(n, on):
    req = SetBool.Request()
    req.data = on
    return n._on_enable(req, SetBool.Response())


def state(n, s, t):
    n.state, n.t_state = list(s), t


def contact(n, value, times=1):
    for _ in range(times):
        m = Bool()
        m.data = value
        n._on_contact(m)


def odom(n, v, t):
    n.odom_v, n.t_odom = v, t


def test_enable_disable_and_mode_text(node):
    r = enable(node, True)
    assert r.success and node.mode == 'ACTIVE' and 'mode=fuzzy15 aim_ahead' in r.message
    r = enable(node, False)
    assert r.success and node.mode == 'STOPPED' and node.out[-1] == (0.0, 0.0)
    node.tick(node.t_stop + 0.5)
    assert node.mode == 'STOPPED' and node.out[-1] == (0.0, 0.0)   # 1초 동안 0을 계속 보냄
    node.tick(node.t_stop + 1.1)
    assert node.mode == 'DISABLED'
    n_before = len(node.out)
    node.tick(node.t_stop + 2.0)
    assert len(node.out) == n_before                               # 꺼진 뒤로는 안 보냄


def test_disable_right_after_contact_keeps_zeros(node):
    """기록기가 접점 직후 바로 /dock/enable false를 불러도 0 명령을 1초 동안 보냄."""
    enable(node, True)
    contact(node, True, 3)
    assert node.mode == 'DOCKED'
    r = enable(node, False)
    assert r.success and node.mode == 'DOCKED'
    for dt in (0.1, 0.5, 0.9):
        n_before = len(node.out)
        node.tick(node.t_stop + dt)
        assert len(node.out) == n_before + 1 and node.out[-1] == (0.0, 0.0)
    node.tick(node.t_stop + 1.1)
    assert node.mode == 'DISABLED'


def test_contact_debounce_then_docked_then_disabled(node):
    enable(node, True)
    contact(node, True, 2)
    assert node.mode == 'ACTIVE'               # 2번으로는 아직
    contact(node, False)
    contact(node, True, 2)
    assert node.mode == 'ACTIVE'               # 중간에 false가 끼면 다시 셈
    contact(node, True)
    assert node.mode == 'DOCKED' and node.out[-1] == (0.0, 0.0)
    node.tick(node.t_stop + 0.5)
    assert node.mode == 'DOCKED' and node.out[-1] == (0.0, 0.0)
    node.tick(node.t_stop + 1.1)
    assert node.mode == 'DISABLED'
    r = enable(node, True)                     # 접점이 아직 닿아 있으면 켜기 거절
    assert not r.success and node.mode == 'DISABLED'


def test_stale_state_stops_without_search(node):
    enable(node, True)
    t0 = node.now()
    state(node, FAR, t0)
    assert node.compute(t0 + 0.1)[0] > 0       # 앞으로 감
    v, w = node.compute(t0 + 1.0)              # 0.5초 넘게 /dock/state 없음
    assert (v, w) == (0.0, 0.0) and node.note == 'stale'


def test_lost_far_searches_by_rotation(node):
    enable(node, True)
    t0 = node.now()
    state(node, FAR, t0)
    node.compute(t0)
    state(node, LOST, t0 + 0.2)                # 인식 노드는 살아 있지만 못 찾음
    v, w = node.compute(t0 + 0.3)
    assert v == 0.0 and abs(w) == pytest.approx(0.3) and node.note == 'search'


def test_final_approach_then_stop_latched(node):
    enable(node, True)
    t0 = node.now()
    state(node, NEAR, t0)
    node.compute(t0)
    state(node, LOST, t0 + 0.5)
    assert node.compute(t0 + 0.5) == (pytest.approx(0.04), 0.0)   # 마지막 직진
    state(node, LOST, t0 + 2.4)
    assert node.compute(t0 + 2.5) == (0.0, 0.0)                    # 2초 넘음 -> 정지
    state(node, NEAR, t0 + 2.9)
    assert node.compute(t0 + 3.0) == (0.0, 0.0)                    # 다시 보여도 켤 때까지 정지 (회전 없음)
    enable(node, False)
    enable(node, True)
    state(node, FAR, t0 + 3.1)
    assert node.compute(t0 + 3.1)[0] > 0                           # 다시 켜면 이어감


def run_ticks(n, t0, steps, odom_v, mux='mine'):
    """0.1초마다 tick. mux: 'mine'=twist_mux가 내 명령을 내보냄, 'human'=사람 명령(0)이 나감, 'locked'=아무것도 안 나감."""
    t = t0
    for k in range(steps):
        t = t0 + 0.1 * k
        state(n, FAR, t)
        if odom_v is not None:
            odom(n, odom_v, t)
        if mux == 'mine':
            n.cmd_vel_v, n.t_cmd_vel = n.last_out[0], t
        elif mux == 'human':
            n.cmd_vel_v, n.t_cmd_vel = 0.0, t
        n.tick(t)
        if n.mode != 'ACTIVE':
            break
    return t


def test_stall_guard_stops_when_pushing(node):
    enable(node, True)
    t0 = node.now()
    t = run_ticks(node, t0, 25, odom_v=0.0)    # 내 명령이 나가는데 /odom 속도 0 (막힘)
    assert node.mode == 'STOPPED' and node.out[-1] == (0.0, 0.0)
    assert 1.5 < t - t0 < 1.9


def test_stall_guard_quiet_when_moving_no_odom_or_not_mine(node):
    enable(node, True)
    t0 = node.now()
    run_ticks(node, t0, 30, odom_v=0.1)                       # 잘 움직임
    assert node.mode == 'ACTIVE'
    node.odom_v = None
    run_ticks(node, t0 + 3.0, 30, odom_v=None)                # /odom 없음 -> 감시 안 함
    assert node.mode == 'ACTIVE'
    run_ticks(node, t0 + 6.0, 30, odom_v=0.0, mux='human')    # 사람이 넘겨받아 제자리 회전 중
    assert node.mode == 'ACTIVE'
    run_ticks(node, t0 + 9.0, 30, odom_v=0.0, mux='locked')   # /dock_stop 잠금 중
    assert node.mode == 'ACTIVE'


@pytest.mark.parametrize('name,value', [('speed_scale', 1.5), ('speed_scale', 0.0), ('rate_hz', 0.0),
                                        ('contact_debounce', 0), ('final_approach_speed', 0.5)])
def test_bad_params_rejected(ros, name, value):
    from rclpy.parameter import Parameter
    with pytest.raises(ValueError):
        FuzzyDock(parameter_overrides=[Parameter(name, value=value)])

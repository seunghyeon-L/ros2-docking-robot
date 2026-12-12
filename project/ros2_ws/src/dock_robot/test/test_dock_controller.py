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


def make(**params):
    """publish를 가로채(scale 곱해서) 기록하고, 모드 변화 이유를 모으는 노드."""
    from rclpy.parameter import Parameter
    n = FuzzyDock(parameter_overrides=[Parameter(k, value=v) for k, v in params.items()])
    n.out, n.why = [], []

    def publish(v, w):
        v, w = v * n.speed_scale, w * n.speed_scale
        n.out.append((v, w))
        n.last_out = (v, w)
    n.publish = publish
    set_mode = n._set_mode
    n._set_mode = lambda mode, why='': (n.why.append((mode, why)), set_mode(mode, why))
    return n


@pytest.fixture
def node(ros):
    n = make()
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


def odom(n, x, t):
    n.odom_xy, n.t_odom = (x, 0.0), t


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
    state(node, LOST, t0 + 3.4)
    assert node.compute(t0 + 3.5) == (0.0, 0.0)                    # 3초 넘음 -> 정지
    state(node, NEAR, t0 + 3.9)
    assert node.compute(t0 + 4.0) == (0.0, 0.0)                    # 다시 보여도 켤 때까지 정지 (회전 없음)
    enable(node, False)
    enable(node, True)
    state(node, FAR, t0 + 3.1)
    assert node.compute(t0 + 3.1)[0] > 0                           # 다시 켜면 이어감


DT = 1.0 / 15.0


def simulate(n, dur, state_fn, blocked=False, start_delay=0.0, mux='mine', t0=None):
    """15Hz로 tick. 로봇은 보낸 v만큼 앞으로 감(blocked면 안 감, start_delay초 동안은 안 움직임: 정지 마찰).
    mux: 'mine' 내 명령이 나감 / 'human' 사람 명령(v=0)이 나감 / 'locked' 아무것도 안 나감. 돌려줌: 끝난 시각."""
    t0 = n.now() if t0 is None else t0
    x, t = getattr(n, 'sim_x', 0.0), t0
    for k in range(int(dur / DT)):
        t = n.sim_now = t0 + k * DT
        state(n, state_fn(t - t0), t)
        odom(n, x, t)
        n.tick(t)
        if n.mode != 'ACTIVE':
            break
        if mux == 'mine':
            n.cmd_vel_v, n.t_cmd_vel = n.last_out[0], t
            if not blocked and t - t0 >= start_delay:
                x += n.last_out[0] * DT
        elif mux == 'human':
            n.cmd_vel_v, n.t_cmd_vel = 0.0, t
    n.sim_x = x
    return t - t0


def near(alpha_deg, d=0.08):
    import math
    r = 0.12 + d
    a = math.radians(alpha_deg)
    return [1.0, d, alpha_deg, alpha_deg, r * math.cos(a), r * math.sin(a), 180.0 + alpha_deg, 30.0]


@pytest.mark.parametrize('scale', [1.0, 0.5])
@pytest.mark.parametrize('alpha', [0.0, 1.0, 2.0, 3.0])
def test_stall_blocked_near_dock(ros, scale, alpha):
    """충전대 앞에서 막힘(접점 없이 미는 중): 1배속·0.5배속, 방향 0~3도 -> 몇 초 안에 정지."""
    n = make(speed_scale=scale)
    try:
        enable(n, True)
        t = simulate(n, 10.0, lambda _: near(alpha), blocked=True)
        assert n.mode == 'STOPPED' and n.why[-1][1] == '멈춤 감시', n.why
        assert t < 4.5, t
    finally:
        n.destroy_node()


@pytest.mark.parametrize('scale', [1.0, 0.5])
def test_stall_in_final_straight(ros, scale):
    """마지막 직진 중에 막힘: 직진 시간이 끝나기 전에 멈춤 감시로 정지."""
    n = make(speed_scale=scale)
    try:
        enable(n, True)
        t = simulate(n, 12.0, lambda t: near(0.0, 0.05) if t < 0.2 else LOST, blocked=True)
        assert n.mode == 'STOPPED' and n.why[-1][1] == '멈춤 감시', n.why
        assert t < n.final_sec
    finally:
        n.destroy_node()


@pytest.mark.parametrize('scale', [1.0, 0.5])
def test_normal_slow_docking_is_not_stall(ros, scale):
    """막히지 않고 천천히 들어가는 동안은(방향 2도) 멈추지 않음. 로봇이 간 만큼 d가 줄어듦."""
    n = make(speed_scale=scale)
    try:
        enable(n, True)
        n.sim_x = 0.0
        simulate(n, 20.0, lambda t: near(2.0, max(0.02, 0.6 - n.odom_xy[0] if n.odom_xy else 0.6)))
        assert n.mode == 'ACTIVE' and not [w for w in n.why if w[1] == '멈춤 감시']
    finally:
        n.destroy_node()


def lidar_d(n, d, t):
    n.dock_d, n.t_dock_d = d, t


@pytest.mark.parametrize('scale', [1.0, 0.5])
def test_spinning_wheels_stop_by_lidar(ros, scale):
    """바퀴가 헛돌아 /odom은 앞으로 가는데 라이다로 본 거리는 그대로 -> 정지."""
    n = make(speed_scale=scale)
    try:
        enable(n, True)

        def st(t):
            lidar_d(n, 0.03, n.sim_now)
            return near(0.0, 0.03)
        t = simulate(n, 12.0, st)            # blocked=False: /odom은 명령대로 움직임
        assert n.mode == 'STOPPED' and n.why[-1][1] == '멈춤 감시', n.why
        assert t < 5.0, t
    finally:
        n.destroy_node()


@pytest.mark.parametrize('scale', [1.0, 0.5])
def test_lidar_guard_quiet_while_approaching(ros, scale):
    """정상으로 다가가는 동안(라이다 거리도 줄어듦, 5 mm 떨림)에는 조용함."""
    n = make(speed_scale=scale)
    try:
        enable(n, True)
        k = [0]

        def st(t):
            k[0] += 1
            d = max(0.02, 0.6 - (n.odom_xy[0] if n.odom_xy else 0.0))
            lidar_d(n, d + 0.005 * (-1) ** k[0], n.sim_now)
            return near(2.0, d)
        simulate(n, 12.0, st)
        assert n.mode == 'ACTIVE' and not [w for w in n.why if w[1] == '멈춤 감시'], n.why
    finally:
        n.destroy_node()


def test_start_from_rest_with_delay_is_not_stall(ros):
    """0.5배속(0.025 m/s)에서 바퀴가 1.3초 늦게 돌기 시작해도 멈추지 않음."""
    n = make(speed_scale=0.5)
    try:
        enable(n, True)
        simulate(n, 6.0, lambda t: near(0.0, 0.1), start_delay=1.3)
        assert n.mode == 'ACTIVE', n.why
    finally:
        n.destroy_node()


def test_stall_guard_quiet_when_not_mine_or_no_odom(node):
    enable(node, True)
    simulate(node, 6.0, lambda _: FAR, blocked=True, mux='human')     # 사람이 넘겨받아 제자리 회전 중
    assert node.mode == 'ACTIVE'
    simulate(node, 6.0, lambda _: FAR, blocked=True, mux='locked')    # /dock_stop 잠금 중
    assert node.mode == 'ACTIVE'


def test_stale_input_stops_for_good_after_1s(node):
    """/dock/state가 끊겨 1초 넘게 서 있으면 STOPPED -> 다시 들어와도 저절로 안 움직임."""
    enable(node, True)
    t0 = node.now()
    state(node, FAR, t0)
    node.tick(t0)
    for k in range(40):                         # 2.6초 동안 새 /dock/state 없음
        node.tick(t0 + 0.1 + k * DT)
    assert node.mode in ('STOPPED', 'DISABLED') and any('끊김' in w for _, w in node.why)
    for k in range(60):                         # 인식이 돌아옴
        t = t0 + 4.0 + k * DT
        state(node, FAR, t)
        node.tick(t)
    assert node.mode == 'DISABLED' and node.out[-1] == (0.0, 0.0)
    assert enable(node, True).success            # 다시 켜면 정말로 움직임
    t = t0 + 10.0
    state(node, FAR, t)
    node.tick(t)
    assert node.out[-1][0] > 0


def test_brief_dropout_resumes(node):
    enable(node, True)
    t0 = node.now()
    state(node, FAR, t0)
    node.tick(t0)
    t = t0 + 1.2                                 # 0.5초 뒤부터 stale -> 0.7초 동안 정지
    for k in range(int(0.7 / DT)):
        node.tick(t0 + 0.5 + k * DT)
    assert node.out[-1] == (0.0, 0.0) and node.mode == 'ACTIVE'
    state(node, FAR, t)
    node.tick(t)
    assert node.mode == 'ACTIVE' and node.out[-1][0] > 0


def test_failed_search_stops_for_good(node):
    node.search_max_sec = 3.0
    enable(node, True)
    simulate(node, 8.0, lambda _: LOST)
    assert node.mode == 'STOPPED' and any('못 찾음' in w for _, w in node.why)


def test_enable_again_while_active_restarts(node):
    """멈춰 있던 이유(마지막 직진 실패)를 지우고 다시 시작 -> 정말로 움직임."""
    enable(node, True)
    node.final_failed = True
    t0 = node.now()
    state(node, FAR, t0)
    assert node.compute(t0) == (0.0, 0.0)
    assert enable(node, True).success and not node.final_failed
    assert node.compute(t0)[0] > 0


def test_old_contact_is_unknown(node):
    """접점이 닿은 채 ESP32가 끊기면(1초 넘게 신호 없음) '이미 닿아 있음'으로 막지 않음. 다시 오면 새로 셈."""
    contact(node, True, 3)
    assert not enable(node, True).success
    node.t_contact -= 5.0
    assert enable(node, True).success and node.mode == 'ACTIVE'
    contact(node, True, 2)
    assert node.mode == 'ACTIVE'
    contact(node, True)
    assert node.mode == 'DOCKED'


@pytest.mark.parametrize('name,value', [('speed_scale', 1.5), ('speed_scale', 0.0), ('rate_hz', 0.0),
                                        ('contact_debounce', 0), ('final_approach_speed', 0.5)])
def test_bad_params_rejected(ros, name, value):
    from rclpy.parameter import Parameter
    with pytest.raises(ValueError):
        FuzzyDock(parameter_overrides=[Parameter(name, value=value)])

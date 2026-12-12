"""퍼지 노드와 정책 노드가 같이 쓰는 부분: 켜기/끄기, 접점 정지, 멈춤(밀기) 감시, 일정 주기 발행.

- 서비스 /dock/enable (std_srvs/SetBool): true = 자동 도킹 시작, false = 멈춤
  (한 번에 컨트롤러 하나만 띄우므로 두 노드가 같은 이름을 씀). 응답 message에 'mode=<설정>'을 붙임(기록기가 읽음)
- /dock_contact (std_msgs/Bool, ESP32 best-effort): contact_debounce번(기본 3, 50Hz면 60ms) 연속 true면 닿음
  -> 0 명령을 docked_stop_sec 동안 보내고 꺼짐
- 멈춤 감시(stall_guard): 거리로 봄. 명령한 거리(∫|v|dt)가 stall_dist(0.045 m)를 넘는 동안 /odom으로 움직인 거리가
  그 stall_ratio(10%)도 안 되면(접점 없이 충전대·벽을 미는 경우) 정지하고 꺼짐. 천천히(speed_scale 0.5) 밀어도,
  마지막 직진 중에도 잡힘. 멈춰 있다 출발할 때 바퀴가 1초 남짓 늦게 도는 것은 봐줌(stall_min_sec, 거리 여유).
  실제로 나간 /cmd_vel(twist_mux 출력)이 이 컨트롤러의 명령과 같을 때만 셈 -> 사람 개입·/dock_stop 잠금 중에는 안 셈.
  /odom이 없으면 감시 안 함(경고 한 번)
  바퀴가 바닥에서 헛돌면 /odom은 계속 움직이므로 라이다로도 봄: 명령한 거리가 progress_dist(0.08 m)를 넘는 동안
  충전대까지 거리(/dock/state의 d)가 1 cm도 안 변하면 정지
- 스스로 다시 움직이지 않음: 입력이 끊기거나(stale), 찾기에 실패하거나, 마지막 직진이 끝나서 halt_sec(1초) 넘게
  서 있으면 STOPPED -> 다시 /dock/enable true를 해야 움직임 (1초 안에 돌아오면 이어 감)
- /dock_contact가 1초 넘게 안 오면(ESP32 끊김) 접점은 '모름'으로 봄
- 켜져 있는 동안 rate_hz(기본 15Hz)로 /cmd_vel_auto 발행 (ESP32 워치독 0.2초보다 촘촘하게)
- 꺼져 있으면 아무것도 보내지 않음 -> twist_mux가 낮은 우선순위(Nav2)로 넘어감
"""
import math

from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Bool, Float32MultiArray
from std_srvs.srv import SetBool


class DockController(Node):
    def __init__(self, name, **kwargs):
        super().__init__(name, **kwargs)
        p = self.declare_parameter
        self.rate_hz = float(p('rate_hz', 15.0).value)
        self.speed_scale = float(p('speed_scale', 1.0).value)
        self.max_v = float(p('max_v', 0.15).value)
        self.max_w = float(p('max_w', 1.0).value)
        self.stop_on_contact = bool(p('stop_on_contact', True).value)
        self.contact_debounce = int(p('contact_debounce', 3).value)
        self.docked_stop_sec = float(p('docked_stop_sec', 1.0).value)
        self.stall_guard = bool(p('stall_guard', True).value)
        self.stall_dist = float(p('stall_dist', 0.045).value)        # 명령한 거리 [m]
        self.stall_ratio = float(p('stall_ratio', 0.10).value)       # 실제로 움직인 비율이 이보다 작으면 막힘
        self.stall_min_sec = float(p('stall_min_sec', 1.0).value)    # 빠른 명령에서 너무 일찍 판단하지 않게
        self.progress_dist = float(p('progress_dist', 0.08).value)   # 라이다 감시: 이만큼 가라고 했는데 d가 그대로면 정지
        self.halt_sec = float(p('halt_sec', 1.0).value)
        self.contact_timeout = float(p('contact_timeout', 1.0).value)
        start_enabled = bool(p('start_enabled', False).value)
        self.check_param(self.rate_hz > 0, 'rate_hz > 0 이어야 함')
        self.check_param(0.0 < self.speed_scale <= 1.0, '0 < speed_scale <= 1 이어야 함')
        self.check_param(self.max_v > 0 and self.max_w > 0, 'max_v, max_w > 0 이어야 함')
        self.check_param(self.contact_debounce >= 1, 'contact_debounce >= 1 이어야 함')
        self.check_param(self.docked_stop_sec >= 0 and self.halt_sec >= 0, 'docked_stop_sec, halt_sec >= 0')
        self.check_param(self.stall_dist > 0 and 0 < self.stall_ratio < 1, 'stall_dist > 0, 0 < stall_ratio < 1')

        self.pub = self.create_publisher(Twist, 'cmd_vel_auto', 10)
        self.create_service(SetBool, '/dock/enable', self._on_enable)
        self.create_subscription(Bool, 'dock_contact', self._on_contact, qos_profile_sensor_data)
        self.create_subscription(Odometry, 'odom', self._on_odom, qos_profile_sensor_data)
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd_vel, qos_profile_sensor_data)
        self.create_subscription(Float32MultiArray, 'dock/state', self._on_dock_d, 10)
        self.create_timer(1.0 / self.rate_hz, self._on_timer)

        self.mode = 'DISABLED'     # DISABLED / ACTIVE / DOCKED / STOPPED
        self.contact = False
        self.contact_count = 0
        self.t_contact = None
        self.t_stop = None
        self.odom_xy = None
        self.t_odom = None
        self.cmd_vel_v = None      # 실제로 나간 /cmd_vel (twist_mux 출력)
        self.t_cmd_vel = None
        self.stall_win = None      # 멈춤 감시 창: (시작 위치 x, y, 명령 거리, 명령 시간)
        self.dock_d = None         # 라이다로 본 충전대까지 거리 (/dock/state)
        self.t_dock_d = None
        self.lidar_win = None      # 라이다 감시 창: (시작 d, 명령 거리)
        self.t_tick = None
        self.halt_reason = None    # compute()가 '멈춰 있어야 하는 이유'를 적음
        self.t_halt = None
        self.no_odom_warned = False
        self.last_out = (0.0, 0.0)
        if start_enabled:
            self._set_mode('ACTIVE', 'start_enabled=true')

    def check_param(self, ok, text):
        if not ok:
            self.get_logger().error(f'파라미터 오류: {text}')
            raise ValueError(text)

    # ---- 하위 클래스가 채움 ----
    def compute(self, now):
        """켜져 있을 때 주기마다 부름. (v, w) 돌려줌. 멈춰 있어야 하면 self.halt_reason에 이유를 적음."""
        return 0.0, 0.0

    def on_activate(self):
        pass

    def can_enable(self):
        return True, ''

    def describe_mode(self):
        """에피소드 기록에 남길 컨트롤러 설정 (한 줄)."""
        return ''

    # ---- 공통 ----
    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _set_mode(self, mode, why=''):
        if mode == self.mode:
            return
        self.get_logger().info(f'모드 {self.mode} -> {mode} ({why})')
        self.mode = mode
        if mode == 'ACTIVE':
            self._restart()

    def _restart(self):
        self.stall_win = self.lidar_win = None
        self.halt_reason = self.t_halt = None
        self.on_activate()

    def contact_now(self, now=None):
        """접점이 닿아 있는가. 메시지가 contact_timeout 넘게 안 왔으면 모름(False)."""
        now = self.now() if now is None else now
        return self.contact and self.t_contact is not None and now - self.t_contact <= self.contact_timeout

    def _stop(self, mode, why, now=None):
        """0을 보내고 DOCKED/STOPPED로: docked_stop_sec 동안 0을 더 보낸 뒤 DISABLED."""
        self.publish(0.0, 0.0)
        self.t_stop = self.now() if now is None else now
        self._set_mode(mode, why)

    def publish(self, v, w):
        v = max(-self.max_v, min(self.max_v, v * self.speed_scale))
        w = max(-self.max_w, min(self.max_w, w * self.speed_scale))
        if not (math.isfinite(v) and math.isfinite(w)):
            v = w = 0.0
        msg = Twist()
        msg.linear.x = float(v)
        msg.angular.z = float(w)
        self.pub.publish(msg)
        self.last_out = (v, w)

    def _on_enable(self, req, res):
        if req.data:
            ok, why = self.can_enable()
            if not ok:
                res.success, res.message = False, why
                self.get_logger().error(f'켜기 거절: {why}')
                return res
            if self.contact_now() and self.stop_on_contact:
                res.success = False
                res.message = '접점이 이미 닿아 있음(/dock_contact=true). 로봇을 충전대에서 뗀 뒤 다시 켜기'
                self.get_logger().warn(res.message)
                return res
            if self.contact and self.stop_on_contact:
                self.get_logger().warn('/dock_contact가 1초 넘게 안 옴(ESP32 연결 확인) -> 접점 모름으로 보고 켬')
            if self.mode == 'ACTIVE':      # 이미 켜져 있어도 처음 상태부터 (멈춰 있던 이유를 지움)
                self.get_logger().info('이미 켜져 있음 -> 처음부터 다시 시작')
                self._restart()
            self._set_mode('ACTIVE', '/dock/enable true')
        elif self.mode == 'ACTIVE':
            # 끌 때도 0을 docked_stop_sec 동안 보낸 뒤 조용해짐 (한 번만 보내면 놓칠 수 있음)
            self._stop('STOPPED', '/dock/enable false')
        # DOCKED/STOPPED 중이면 그대로 둠: 접점 직후 기록기가 바로 꺼도 0 명령을 끝까지 보냄
        res.success, res.message = True, f'{self.mode} | mode={self.describe_mode()}'
        return res

    def _on_contact(self, msg):
        now = self.now()
        if self.t_contact is not None and now - self.t_contact > self.contact_timeout:
            self.contact, self.contact_count = False, 0     # 끊겼다 다시 온 신호는 처음부터 셈
        self.t_contact = now
        if msg.data:
            self.contact_count += 1
        else:
            self.contact_count = 0
            self.contact = False
        if not self.contact and self.contact_count >= self.contact_debounce:
            self.contact = True
            if self.mode == 'ACTIVE' and self.stop_on_contact:
                self._stop('DOCKED', f'/dock_contact = true {self.contact_debounce}번 연속 -> 정지')

    def _on_odom(self, msg):
        p = msg.pose.pose.position
        self.odom_xy = (float(p.x), float(p.y))
        self.t_odom = self.now()

    def _on_cmd_vel(self, msg):
        self.cmd_vel_v = float(msg.linear.x)
        self.t_cmd_vel = self.now()

    def _on_dock_d(self, msg):
        if len(msg.data) >= 2 and msg.data[0] > 0.5 and math.isfinite(msg.data[1]):
            self.dock_d, self.t_dock_d = float(msg.data[1]), self.now()

    def no_progress(self, now, step):
        """step = 이번 주기에 가라고 한 거리 [m]. 충전대가 보이는데 그만큼 가까워지지 않으면 True."""
        if self.dock_d is None or now - self.t_dock_d > 0.5:
            self.lidar_win = None
            return False
        if self.lidar_win is None or abs(self.dock_d - self.lidar_win[0]) > 0.01:
            self.lidar_win = [self.dock_d, 0.0]
        self.lidar_win[1] += step
        return self.lidar_win[1] >= self.progress_dist

    def stall_check(self, now, v):
        """명령한 거리만큼 안 움직이면 True (정지해야 함). v = 실제로 보낼 값(speed_scale 곱한 뒤)."""
        dt = 0.0 if self.t_tick is None else max(0.0, min(0.2, now - self.t_tick))
        self.t_tick = now
        if not self.stall_guard:
            return False
        # 지금 로봇이 받는 명령이 내 명령인가 (사람 개입·잠금 중이면 아님)
        mine = (self.cmd_vel_v is not None and now - self.t_cmd_vel < 0.3
                and abs(self.cmd_vel_v - self.last_out[0]) < 0.005)
        if not mine:
            self.stall_win = self.lidar_win = None
            return False
        if self.no_progress(now, abs(v) * dt):
            return True
        if self.odom_xy is None or now - self.t_odom > 0.5:
            if not self.no_odom_warned:
                self.get_logger().warn('/odom이 없어 멈춤(밀기) 감시를 못 함')
                self.no_odom_warned = True
            self.stall_win = None
            return False
        self.no_odom_warned = False
        x, y = self.odom_xy
        if self.stall_win is None:
            self.stall_win = [x, y, 0.0, 0.0]
        win = self.stall_win
        if abs(v) >= 0.003:
            win[2] += abs(v) * dt
            win[3] += dt
        moved = math.hypot(x - win[0], y - win[1])
        cmd = win[2]
        if cmd >= self.stall_dist and win[3] >= self.stall_min_sec and moved < self.stall_ratio * cmd:
            return True
        # 잘 움직이고 있거나 창이 길어지면 여기서부터 새로 셈 (앞서 움직인 거리가 뒤의 막힘을 가리지 않게)
        if (cmd >= 0.02 and moved >= 3.0 * self.stall_ratio * cmd) or (cmd >= 0.10 and win[3] >= self.stall_min_sec):
            self.stall_win = [x, y, 0.0, 0.0]
        return False

    def _on_timer(self):
        self.tick(self.now())

    def tick(self, now):
        if self.mode == 'DISABLED':
            return
        if self.mode in ('DOCKED', 'STOPPED'):
            self.publish(0.0, 0.0)
            if now - self.t_stop > self.docked_stop_sec:
                self._set_mode('DISABLED', f'정지 뒤 {self.docked_stop_sec:.1f}초 0 명령 끝')
            return
        self.halt_reason = None
        v, w = self.compute(now)
        if self.halt_reason:
            # 멈춰 있어야 하는 상태가 halt_sec 넘게 이어지면 정말로 끔 -> 입력이 돌아와도 저절로 움직이지 않음
            if self.t_halt is None:
                self.t_halt = now
            elif now - self.t_halt >= self.halt_sec:
                self._stop('STOPPED', f'{self.halt_reason} -> 다시 하려면 /dock/enable true', now)
                return
        else:
            self.t_halt = None
        if self.stall_check(now, v * self.speed_scale):
            self.get_logger().warn(f'가라고 했는데 /odom이나 라이다로 거의 안 움직임(충전대까지 {self.dock_d}) -> 정지 '
                                   f'(충전대·벽을 접점 없이 미는 중? 안 풀리면 /esp32_status [15] 확인)')
            self._stop('STOPPED', '멈춤 감시', now)
            return
        self.publish(v, w)

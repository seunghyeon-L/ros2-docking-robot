"""퍼지 노드와 정책 노드가 같이 쓰는 부분: 켜기/끄기, 접점 정지, 멈춤(밀기) 감시, 일정 주기 발행.

- 서비스 /dock/enable (std_srvs/SetBool): true = 자동 도킹 시작, false = 멈춤
  (한 번에 컨트롤러 하나만 띄우므로 두 노드가 같은 이름을 씀). 응답 message에 'mode=<설정>'을 붙임(기록기가 읽음)
- /dock_contact (std_msgs/Bool, ESP32 best-effort): contact_debounce번(기본 3, 50Hz면 60ms) 연속 true면 닿음
  -> 0 명령을 docked_stop_sec 동안 보내고 꺼짐
- 멈춤 감시(stall_guard): 앞으로 가라고(v > stall_v_cmd) 하는데 /odom 속도가 stall_v_odom보다 작은 채
  stall_sec 넘게 가면(접점 없이 충전대·벽을 미는 경우) 정지하고 꺼짐. /odom이 없으면 감시 안 함(경고 한 번).
  실제로 나간 /cmd_vel(twist_mux 출력)이 이 컨트롤러의 명령과 같을 때만 셈 -> 사람 개입·/dock_stop 잠금 중에는 안 셈
- 켜져 있는 동안 rate_hz(기본 15Hz)로 /cmd_vel_auto 발행 (ESP32 워치독 0.2초보다 촘촘하게)
- 꺼져 있으면 아무것도 보내지 않음 -> twist_mux가 낮은 우선순위(Nav2)로 넘어감
"""
import math

from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Bool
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
        self.stall_v_cmd = float(p('stall_v_cmd', 0.02).value)
        self.stall_v_odom = float(p('stall_v_odom', 0.005).value)
        self.stall_sec = float(p('stall_sec', 1.5).value)
        start_enabled = bool(p('start_enabled', False).value)
        self.check_param(self.rate_hz > 0, 'rate_hz > 0 이어야 함')
        self.check_param(0.0 < self.speed_scale <= 1.0, '0 < speed_scale <= 1 이어야 함')
        self.check_param(self.max_v > 0 and self.max_w > 0, 'max_v, max_w > 0 이어야 함')
        self.check_param(self.contact_debounce >= 1, 'contact_debounce >= 1 이어야 함')
        self.check_param(self.docked_stop_sec >= 0 and self.stall_sec > 0, 'docked_stop_sec >= 0, stall_sec > 0')

        self.pub = self.create_publisher(Twist, 'cmd_vel_auto', 10)
        self.create_service(SetBool, '/dock/enable', self._on_enable)
        self.create_subscription(Bool, 'dock_contact', self._on_contact, qos_profile_sensor_data)
        self.create_subscription(Odometry, 'odom', self._on_odom, qos_profile_sensor_data)
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd_vel, qos_profile_sensor_data)
        self.create_timer(1.0 / self.rate_hz, self._on_timer)

        self.mode = 'DISABLED'     # DISABLED / ACTIVE / DOCKED / STOPPED
        self.contact = False
        self.contact_count = 0
        self.t_stop = None
        self.odom_v = None
        self.t_odom = None
        self.cmd_vel_v = None      # 실제로 나간 /cmd_vel (twist_mux 출력)
        self.t_cmd_vel = None
        self.stall_t0 = None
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
        """켜져 있을 때 주기마다 부름. (v, w) 돌려줌."""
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
            self.stall_t0 = None
            self.on_activate()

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
            if self.contact and self.stop_on_contact:
                res.success = False
                res.message = '접점이 이미 닿아 있음(/dock_contact=true). 로봇을 충전대에서 뗀 뒤 다시 켜기'
                self.get_logger().warn(res.message)
                return res
            self._set_mode('ACTIVE', '/dock/enable true')
        elif self.mode == 'ACTIVE':
            # 끌 때도 0을 docked_stop_sec 동안 보낸 뒤 조용해짐 (한 번만 보내면 놓칠 수 있음)
            self._stop('STOPPED', '/dock/enable false')
        # DOCKED/STOPPED 중이면 그대로 둠: 접점 직후 기록기가 바로 꺼도 0 명령을 끝까지 보냄
        res.success, res.message = True, f'{self.mode} | mode={self.describe_mode()}'
        return res

    def _on_contact(self, msg):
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
        self.odom_v = float(msg.twist.twist.linear.x)
        self.t_odom = self.now()

    def _on_cmd_vel(self, msg):
        self.cmd_vel_v = float(msg.linear.x)
        self.t_cmd_vel = self.now()

    def stall_check(self, now, v):
        """앞으로 가라는데 안 움직이면 True (정지해야 함)."""
        if not self.stall_guard:
            return False
        # 지금 로봇이 받는 명령이 내 명령인가 (사람 개입·잠금 중이면 아님)
        mine = (self.cmd_vel_v is not None and now - self.t_cmd_vel < 0.3
                and abs(self.cmd_vel_v - self.last_out[0]) < 0.005)
        if not mine:
            self.stall_t0 = None
            return False
        if self.odom_v is None or now - self.t_odom > 0.5:
            if not self.no_odom_warned:
                self.get_logger().warn('/odom이 없어 멈춤(밀기) 감시를 못 함')
                self.no_odom_warned = True
            self.stall_t0 = None
            return False
        self.no_odom_warned = False
        if v > self.stall_v_cmd and abs(self.odom_v) < self.stall_v_odom:
            if self.stall_t0 is None:
                self.stall_t0 = now
            return now - self.stall_t0 > self.stall_sec
        self.stall_t0 = None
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
        v, w = self.compute(now)
        if self.stall_check(now, v * self.speed_scale):
            self.get_logger().warn(f'앞으로 가라는데 {self.stall_sec:.1f}초 넘게 안 움직임(/odom 속도 {self.odom_v:+.3f}) '
                                   f'-> 정지 (충전대·벽을 접점 없이 미는 중?)')
            self._stop('STOPPED', '멈춤 감시', now)
            return
        self.publish(v, w)

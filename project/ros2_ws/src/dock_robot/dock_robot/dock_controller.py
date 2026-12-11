"""퍼지 노드와 정책 노드가 같이 쓰는 부분: 켜기/끄기, 접점 정지, 일정 주기 발행.

- 서비스 /dock/enable (std_srvs/SetBool): true = 자동 도킹 시작, false = 멈춤
  (한 번에 컨트롤러 하나만 띄우므로 두 노드가 같은 이름을 씀)
- /dock_contact (std_msgs/Bool, ESP32 best-effort) 가 true가 되면 0 명령을 docked_stop_sec 동안 보내고 꺼짐
- 켜져 있는 동안 rate_hz(기본 15Hz)로 /cmd_vel_auto 발행 (ESP32 워치독 0.2초보다 촘촘하게)
- 꺼져 있으면 아무것도 보내지 않음 -> twist_mux가 낮은 우선순위(Nav2)로 넘어감
"""
import math

from geometry_msgs.msg import Twist
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Bool
from std_srvs.srv import SetBool


class DockController(Node):
    def __init__(self, name):
        super().__init__(name)
        self.rate_hz = float(self.declare_parameter('rate_hz', 15.0).value)
        self.speed_scale = float(self.declare_parameter('speed_scale', 1.0).value)
        self.max_v = float(self.declare_parameter('max_v', 0.15).value)
        self.max_w = float(self.declare_parameter('max_w', 1.0).value)
        self.stop_on_contact = bool(self.declare_parameter('stop_on_contact', True).value)
        self.docked_stop_sec = float(self.declare_parameter('docked_stop_sec', 1.0).value)
        start_enabled = bool(self.declare_parameter('start_enabled', False).value)

        self.pub = self.create_publisher(Twist, 'cmd_vel_auto', 10)
        self.create_service(SetBool, '/dock/enable', self._on_enable)
        self.create_subscription(Bool, 'dock_contact', self._on_contact, qos_profile_sensor_data)
        self.create_timer(1.0 / self.rate_hz, self._on_timer)

        self.mode = 'DISABLED'     # DISABLED / ACTIVE / DOCKED
        self.contact = False
        self.t_docked = None
        self.last_out = (0.0, 0.0)
        if start_enabled:
            self._set_mode('ACTIVE', 'start_enabled=true')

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
            self.on_activate()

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
        else:
            if self.mode != 'DISABLED':
                self.publish(0.0, 0.0)
            self._set_mode('DISABLED', '/dock/enable false')
        # 기록기가 'mode=' 뒤를 읽어 에피소드에 남김
        res.success, res.message = True, f'{self.mode} | mode={self.describe_mode()}'
        return res

    def _on_contact(self, msg):
        rising = msg.data and not self.contact
        self.contact = bool(msg.data)
        if rising and self.mode == 'ACTIVE' and self.stop_on_contact:
            self.publish(0.0, 0.0)
            self.t_docked = self.now()
            self._set_mode('DOCKED', '/dock_contact = true -> 정지')

    def _on_timer(self):
        if self.mode == 'DISABLED':
            return
        now = self.now()
        if self.mode == 'DOCKED':
            self.publish(0.0, 0.0)
            if now - self.t_docked > self.docked_stop_sec:
                self._set_mode('DISABLED', f'도킹 뒤 {self.docked_stop_sec:.1f}초 정지 명령 끝')
            return
        v, w = self.compute(now)
        self.publish(v, w)

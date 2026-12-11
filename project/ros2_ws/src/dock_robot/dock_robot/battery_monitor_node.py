"""배터리 감시 노드: /battery_voltage (std_msgs/Float32, ESP32 best-effort, 1Hz).

- NaN·무한대는 버림 (분압을 GPIO34에 꽂기 전 펌웨어는 NaN을 보냄, BATT_ENABLED=false)
- 최근 값이 warn_voltage(10.5V) 아래면 경고 (10초에 한 번)
- 5초 평균이 shutdown_voltage(10.2V) 아래로 low_hold_sec(10초) 넘게 계속되면 크게 알림,
  shutdown_enabled=true일 때만 `systemctl poweroff` 실행 (기본 false. 켜기 전에 Pi에서 비밀번호 없이 되는지 확인)
"""
import collections
import math
import subprocess

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Float32


class BatteryMonitor(Node):
    def __init__(self):
        super().__init__('battery_monitor')
        p = self.declare_parameter
        self.warn_v = float(p('warn_voltage', 10.5).value)
        self.low_v = float(p('shutdown_voltage', 10.2).value)
        self.avg_sec = float(p('average_sec', 5.0).value)
        self.hold_sec = float(p('low_hold_sec', 10.0).value)
        self.shutdown = bool(p('shutdown_enabled', False).value)
        self.cmd = str(p('shutdown_command', 'systemctl poweroff').value)
        self.buf = collections.deque()
        self.t_low = None
        self.done = False
        self.nan_count = 0
        self.last_v = None
        self.create_subscription(Float32, 'battery_voltage', self._on_v, qos_profile_sensor_data)
        self.create_timer(1.0, self._on_timer)
        self.create_timer(30.0, self._log_status)
        self.get_logger().info(f'배터리 감시: 경고 {self.warn_v}V, {self.avg_sec:.0f}초 평균 {self.low_v}V 아래 '
                               f'{self.hold_sec:.0f}초 -> 알림, 자동 종료={self.shutdown}')

    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_v(self, msg):
        v = float(msg.data)
        if not math.isfinite(v) or v <= 0.0:
            self.nan_count += 1
            if self.nan_count == 1:
                self.get_logger().info('배터리 전압이 NaN (분압 연결 전, 펌웨어 BATT_ENABLED=false) -> 무시')
            return
        now = self.now()
        self.last_v = v
        self.buf.append((now, v))
        if v < self.warn_v:
            self.get_logger().warn(f'배터리 낮음: {v:.2f}V (< {self.warn_v}V) 충전 필요', throttle_duration_sec=10.0)

    def _on_timer(self):
        now = self.now()
        while self.buf and now - self.buf[0][0] > self.avg_sec:
            self.buf.popleft()
        if not self.buf:
            self.t_low = None
            return
        avg = sum(v for _, v in self.buf) / len(self.buf)
        if avg < self.low_v:
            if self.t_low is None:
                self.t_low = now
            elif now - self.t_low > self.hold_sec and not self.done:
                self.done = True
                self.get_logger().error('=' * 60)
                self.get_logger().error(f'배터리 위험: {self.avg_sec:.0f}초 평균 {avg:.2f}V < {self.low_v}V가 '
                                        f'{self.hold_sec:.0f}초 넘게 계속됨. 지금 멈추고 충전하세요.')
                self.get_logger().error('=' * 60)
                if self.shutdown:
                    self.get_logger().error(f'자동 종료 실행: {self.cmd}')
                    try:
                        subprocess.Popen(self.cmd.split())
                    except OSError as e:
                        self.get_logger().error(f'종료 명령 실패: {e}')
        else:
            self.t_low = None
            self.done = False

    def _log_status(self):
        if self.last_v is not None:
            self.get_logger().info(f'배터리 {self.last_v:.2f}V')


def main(args=None):
    rclpy.init(args=args)
    node = BatteryMonitor()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

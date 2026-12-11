"""학습 정책 노드: /scan -> 180칸 -> MLP(numpy) -> /cmd_vel_auto. README 9-3.

정책 파일(policy_path, .npz)의 n_beams·range_min·range_max로 스캔을 만들어 학습 때와 같게 함.
켜기/끄기·접점 정지는 퍼지 노드와 같음 (/dock/enable).
"""
import os
import time

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

from dock_robot.dock_controller import DockController
from dock_robot.mlp_policy import MlpPolicy
from dock_robot.scan_preprocess import parse_mask, preprocess_scan


class PolicyNode(DockController):
    def __init__(self):
        super().__init__('policy_node')
        p = self.declare_parameter
        self.path = os.path.expanduser(str(p('policy_path', '').value))
        self.scan_timeout = float(p('scan_timeout', 0.5).value)
        self.yaw_off = float(p('scan_yaw_offset', 0.0).value)
        self.flip = bool(p('scan_flip', False).value)
        self.laser_x = float(p('laser_x', 0.0).value)
        self.laser_y = float(p('laser_y', 0.0).value)
        self.mask = parse_mask(p('mask_deg', '').value)
        self.policy = None
        self.load_error = ''
        try:
            self.policy = MlpPolicy(self.path)
            self.get_logger().info(f'정책 읽음: {self.path} ({self.policy.describe()})')
        except Exception as e:  # noqa: BLE001  파일이 없어도 노드는 떠서 이유를 알려 줌
            self.load_error = f'정책 파일을 못 읽음: {self.path!r}: {e}'
            self.get_logger().error(self.load_error)
            if self.mode == 'ACTIVE':
                self._set_mode('DISABLED', '정책 없음')
        self.cmd = None
        self.t_cmd = None
        self.infer_ms = []
        self.create_subscription(LaserScan, 'scan', self._on_scan, qos_profile_sensor_data)
        self.create_timer(1.0, self._log_status)

    def can_enable(self):
        if self.policy is None:
            return False, self.load_error or '정책 없음'
        return True, ''

    def on_activate(self):
        self.stale_logged = False

    def describe_mode(self):
        return f'policy {os.path.basename(self.path)} speed_scale={self.speed_scale}'

    def _on_scan(self, msg):
        if self.policy is None:
            return
        x = preprocess_scan(msg.ranges, msg.angle_min, msg.angle_increment, self.yaw_off, self.flip,
                            self.laser_x, self.laser_y, self.policy.n_beams, self.policy.range_min,
                            self.policy.range_max, self.mask)
        t0 = time.perf_counter()
        y = self.policy(x)
        self.infer_ms.append((time.perf_counter() - t0) * 1000.0)
        self.cmd = (float(y[0]), float(y[1]))
        self.t_cmd = self.now()
        self.front = float(np.min(x[85:95])) * self.policy.range_max   # 앞 ±10도 최소 거리 (기록용)

    def compute(self, now):
        if self.cmd is None or now - self.t_cmd > self.scan_timeout:
            if not self.stale_logged:
                self.get_logger().warn(f'/scan이 {self.scan_timeout}초 넘게 없음 -> 정지')
                self.stale_logged = True
            return 0.0, 0.0
        self.stale_logged = False
        return self.cmd

    def _log_status(self):
        if self.infer_ms:
            ms = np.mean(self.infer_ms)
            n = len(self.infer_ms)
            self.infer_ms = []
        else:
            ms, n = float('nan'), 0
        cmd = self.cmd or (float('nan'), float('nan'))
        front = getattr(self, 'front', float('nan'))
        text = (f'[{self.mode}] 스캔 {n}Hz, 계산 {ms:.2f}ms, 정책 v={cmd[0]:+.3f} w={cmd[1]:+.3f}, '
                f'앞 {front:.2f}m, 보냄 v={self.last_out[0]:+.3f} w={self.last_out[1]:+.3f}')
        if self.mode == 'ACTIVE':
            self.get_logger().info(text)
        else:
            self.get_logger().info(text, throttle_duration_sec=10.0)


def main(args=None):
    rclpy.init(args=args)
    node = PolicyNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

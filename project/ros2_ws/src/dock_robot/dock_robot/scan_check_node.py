"""라이다 방향 확인 도구: scan_yaw_offset / scan_flip 정하기.

방법 (상자 하나를 '가장 가까운 물체'로 둠):
  1) flip: 상자를 로봇 정면 30cm, 그다음 왼쪽 30cm에 두고 각도를 봄. 왼쪽이 정면보다 약 +90이면 scan_flip=false,
     약 -90이면 scan_flip=true.
  2) offset: 정한 flip으로 다시 실행해 정면 상자 각도 B를 봄 -> scan_yaw_offset = (지금 offset) - B(라디안).
     (flip이 true든 false든 같은 식)
실행: ros2 run dock_robot scan_check --ros-args -p scan_yaw_offset:=0.0 -p scan_flip:=false
"""
import math

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

from dock_robot.scan_preprocess import preprocess_scan, scan_angles


class ScanCheck(Node):
    def __init__(self):
        super().__init__('scan_check')
        self.yaw_off = float(self.declare_parameter('scan_yaw_offset', 0.0).value)
        self.flip = bool(self.declare_parameter('scan_flip', False).value)
        self.min_r = float(self.declare_parameter('min_range', 0.08).value)
        self.msg = None
        self.n = 0
        self.create_subscription(LaserScan, 'scan', self._on_scan, qos_profile_sensor_data)
        self.create_timer(1.0, self._report)

    def _on_scan(self, msg):
        self.msg = msg
        self.n += 1

    def _report(self):
        m = self.msg
        if m is None:
            self.get_logger().warn('/scan 없음')
            return
        r = np.asarray(m.ranges, dtype=np.float64)
        a = scan_angles(r.size, m.angle_min, m.angle_increment, self.yaw_off, self.flip)
        ok = np.isfinite(r) & (r > self.min_r)
        valid = 100.0 * ok.sum() / max(r.size, 1)
        x = preprocess_scan(m.ranges, m.angle_min, m.angle_increment, self.yaw_off, self.flip) * 3.0

        def sector(deg):   # 로봇 좌표 deg 방향 ±5도 최소 거리 (180칸 기준)
            i = int((deg + 180.0) // 2.0) % 180
            idx = [(i + k) % 180 for k in range(-2, 3)]
            return float(np.min(x[idx]))
        if ok.any():
            k = int(np.argmin(np.where(ok, r, np.inf)))
            near = f'가장 가까운 점 {r[k]:.3f}m @ {math.degrees(a[k]):+.1f}deg(로봇 좌표)'
        else:
            near = '유효한 점 없음'
        self.get_logger().info(
            f'{self.n}Hz, frame={m.header.frame_id}, 빔 {r.size}개(유효 {valid:.0f}%), '
            f'각도 {math.degrees(m.angle_min):.1f}~{math.degrees(m.angle_max):.1f} '
            f'(간격 {math.degrees(m.angle_increment):.2f}), '
            f'{near} | 앞 {sector(0):.2f} 왼 {sector(90):.2f} 뒤 {sector(180):.2f} 오른 {sector(-90):.2f} m')
        self.n = 0


def main(args=None):
    rclpy.init(args=args)
    node = ScanCheck()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

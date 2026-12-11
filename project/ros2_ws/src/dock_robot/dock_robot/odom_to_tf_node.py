"""/odom -> TF odom->base_link, 그리고 정적 TF base_link->laser. (README 2-3 열린 일 ①안)

ESP32는 /odom 토픽만 보내고 TF는 안 보냄. SLAM·Nav2·RViz가 TF를 쓰므로 여기서 바꿔 줌.
- /odom은 best-effort로 구독 (ESP32는 reliable로 보냄. best-effort 구독은 둘 다 받음)
- ESP32 시각 맞춤 전에는 메시지 시각이 1970년 근처일 수 있음 -> 지금 시각과 0.5초 넘게 다르면 지금 시각을 씀
- base_link->laser: laser_x/y/z, scan_yaw_offset(라이다 0도가 로봇 앞과 다른 각도), scan_flip(뒤집어 단 경우 roll=pi)
"""
import math

import rclpy
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster


def _quat(roll, pitch, yaw):
    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
    return (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)


class OdomToTf(Node):
    def __init__(self):
        super().__init__('odom_to_tf')
        p = self.declare_parameter
        self.publish_odom_tf = bool(p('publish_odom_tf', True).value)
        self.odom_frame = str(p('odom_frame', 'odom').value)
        self.base_frame = str(p('base_frame', 'base_link').value)
        self.max_stamp_skew = float(p('max_stamp_skew', 0.5).value)
        laser_frame = str(p('laser_frame', 'laser').value)
        lx = float(p('laser_x', 0.0).value)
        ly = float(p('laser_y', 0.0).value)
        lz = float(p('laser_z', 0.12).value)
        yaw = float(p('scan_yaw_offset', 0.0).value)
        flip = bool(p('scan_flip', False).value)

        self.static = StaticTransformBroadcaster(self)
        st = TransformStamped()
        st.header.stamp = self.get_clock().now().to_msg()
        st.header.frame_id = self.base_frame
        st.child_frame_id = laser_frame
        st.transform.translation.x, st.transform.translation.y, st.transform.translation.z = lx, ly, lz
        q = _quat(math.pi if flip else 0.0, 0.0, yaw)
        st.transform.rotation.x, st.transform.rotation.y, st.transform.rotation.z, st.transform.rotation.w = q
        self.static.sendTransform(st)
        self.get_logger().info(f'정적 TF {self.base_frame}->{laser_frame}: xyz=({lx}, {ly}, {lz}), yaw={yaw:.3f}rad, '
                               f'flip={flip}')

        self.tfb = TransformBroadcaster(self)
        self.n = 0
        self.skew_warned = False
        if self.publish_odom_tf:
            self.create_subscription(Odometry, 'odom', self._on_odom, qos_profile_sensor_data)
            self.create_timer(5.0, self._log_status)
            self.get_logger().info(f'/odom -> TF {self.odom_frame}->{self.base_frame}')

    def _on_odom(self, msg):
        now = self.get_clock().now()
        stamp = msg.header.stamp
        if abs((now - Time.from_msg(stamp)).nanoseconds) * 1e-9 > self.max_stamp_skew:
            if not self.skew_warned:
                self.get_logger().warn('/odom 시각이 지금과 0.5초 넘게 다름 (ESP32 시각 맞춤 전?) -> 지금 시각으로 TF 발행')
                self.skew_warned = True
            stamp = now.to_msg()
        t = TransformStamped()
        t.header.stamp = stamp
        t.header.frame_id = self.odom_frame
        t.child_frame_id = self.base_frame
        p = msg.pose.pose
        t.transform.translation.x = p.position.x
        t.transform.translation.y = p.position.y
        t.transform.translation.z = 0.0
        t.transform.rotation = p.orientation
        self.tfb.sendTransform(t)
        self.n += 1

    def _log_status(self):
        if self.n == 0:
            self.get_logger().warn('/odom이 5초 동안 안 옴 (micro-ROS 에이전트·ESP32 확인)', throttle_duration_sec=30.0)
        self.n = 0


def main(args=None):
    rclpy.init(args=args)
    node = OdomToTf()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

"""Gazebo용 ESP32 흉내 노드: 접점 판정 + 명령 워치독.

1) 접점: 실물은 ESP32가 GPIO23(접점 회로)을 읽어 /dock_contact(Bool, best-effort)를 50Hz로 보낸다.
   Gazebo에는 그 회로가 없으므로 정답 자세(/ground_truth/odom)로 '블록 앞면이 접점판에 닿았고 블록 가운데가 판 폭 안'인지
   계산해 같은 토픽·QoS로 보낸다(gz_geom.plate_contact). mute_contact=true면 늘 false(접점 회로 고장 흉내, 안전 시험용).
2) 워치독: Gazebo DiffDrive는 마지막 명령을 끝없이 유지하지만 ESP32는 /cmd_vel이 0.2초 끊기면 멈춘다
   (project/sw/esp32_pio/src/main.cpp CMD_TIMEOUT_MS). 그래서 /cmd_vel -> (0.2초 넘으면 0) -> /cmd_vel_motor -> Gazebo.
덤으로 /sim/dock_truth (Float32MultiArray) = [contact, tip_x, lateral, heading_err_deg, wing_gap, x, y, yaw] (평가·확인용,
contact는 mute와 관계없는 실제 값).

python3 sim_esp32.py --ros-args -p use_sim_time:=true
"""
import math
import os
import sys

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Bool, Float32MultiArray

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gz_geom as G  # noqa: E402

CMD_TIMEOUT = 0.2


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class SimEsp32(Node):
    def __init__(self):
        super().__init__('sim_esp32')
        self.declare_parameter('mute_contact', False)
        self.pub = self.create_publisher(Bool, 'dock_contact', qos_profile_sensor_data)
        self.pub_truth = self.create_publisher(Float32MultiArray, 'sim/dock_truth', 10)
        self.pub_motor = self.create_publisher(Twist, 'cmd_vel_motor', 10)
        self.create_subscription(Odometry, 'ground_truth/odom', self._on_gt, 10)
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd, qos_profile_sensor_data)
        self.create_timer(0.02, self._on_timer)
        self.contact = False
        self.t_cmd = None
        self.get_logger().info(f'ESP32 흉내 시작: 접점 블록 끝 바퀴축 앞 {G.CONTACT_X}m, 닿음 여유 '
                               f'{G.CONTACT_TOL * 1000:.0f}mm, 명령 워치독 {CMD_TIMEOUT}초')

    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_cmd(self, msg):
        self.t_cmd = self.now()
        self.pub_motor.publish(msg)

    def _on_timer(self):
        if self.t_cmd is None or self.now() - self.t_cmd > CMD_TIMEOUT:
            self.pub_motor.publish(Twist())

    def _on_gt(self, msg):
        p = msg.pose.pose
        x, y, yaw = p.position.x, p.position.y, yaw_of(p.orientation)
        c = G.plate_contact(x, y, yaw)
        tx, ty, head, _ = G.tip_state(x, y, yaw)
        mute = bool(self.get_parameter('mute_contact').value)
        if c != self.contact:
            self.get_logger().info(f'접점 {c}{" (보내지 않음: mute)" if mute else ""}: 접점 끝 x={tx:+.4f} '
                                   f'옆={ty * 100:+.2f}cm 방향 {head:+.1f}deg')
            self.contact = c
        self.pub.publish(Bool(data=c and not mute))
        t = Float32MultiArray()
        t.data = [float(c), tx, ty, head, G.wing_gap(x, y, yaw), x, y, yaw]
        self.pub_truth.publish(t)


def main():
    rclpy.init()
    node = SimEsp32()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:  # noqa: BLE001  Ctrl+C로 끌 때 콜백 안에서 나는 '컨텍스트 없음' 오류는 무시
        if rclpy.ok():
            raise
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

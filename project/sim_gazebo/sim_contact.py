"""Gazebo용 접점 흉내 노드: 정답 자세(/ground_truth/odom) -> /dock_contact (std_msgs/Bool, best-effort).

실물에서는 ESP32가 GPIO23(접점 회로)을 읽어 /dock_contact(Bool, best-effort)를 보낸다(project/sw/esp32_pio/src/main.cpp).
Gazebo에는 그 회로가 없으므로, 로봇의 정답 자세로 '접점 블록 앞면이 접점판에 닿았고 블록 가운데가 판 폭 안'인지
계산해서 같은 토픽·같은 QoS로 보낸다(gz_geom.plate_contact). 판정 기준은 gz_geom.py.
덤으로 /sim/dock_truth (Float32MultiArray) = [contact, tip_x, lateral, heading_err_deg, wing_gap, x, y, yaw] 를 낸다(평가·확인용).

python3 sim_contact.py --ros-args -p use_sim_time:=true
"""
import math
import os
import sys

import rclpy
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Bool, Float32MultiArray

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gz_geom as G  # noqa: E402


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class SimContact(Node):
    def __init__(self):
        super().__init__('sim_contact')
        self.pub = self.create_publisher(Bool, 'dock_contact', qos_profile_sensor_data)
        self.pub_truth = self.create_publisher(Float32MultiArray, 'sim/dock_truth', 10)
        self.create_subscription(Odometry, 'ground_truth/odom', self._on_gt, 10)
        self.contact = False
        self.get_logger().info(f'접점 흉내 시작: 블록 끝 바퀴축 앞 {G.CONTACT_X}m, 판 폭 {G.PLATE_W}m, '
                               f'닿음 여유 {G.CONTACT_TOL * 1000:.0f}mm')

    def _on_gt(self, msg):
        p = msg.pose.pose
        x, y, yaw = p.position.x, p.position.y, yaw_of(p.orientation)
        c = G.plate_contact(x, y, yaw)
        tx, ty, head, _ = G.tip_state(x, y, yaw)
        if c != self.contact:
            self.get_logger().info(f'/dock_contact {c}: 접점 끝 x={tx:+.4f} 옆={ty * 100:+.2f}cm 방향 {head:+.1f}deg')
            self.contact = c
        self.pub.publish(Bool(data=c))
        t = Float32MultiArray()
        t.data = [float(c), tx, ty, head, G.wing_gap(x, y, yaw), x, y, yaw]
        self.pub_truth.publish(t)


def main():
    rclpy.init()
    node = SimContact()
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

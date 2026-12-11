"""가짜 라이다 (하드웨어 없이 시험): V자 충전대가 있는 2D 방을 그려 /scan을 냄.

simulate_motion=true면 /cmd_vel을 받아 로봇을 움직이고(ESP32처럼 0.2초 명령이 없으면 정지),
/odom(reliable)과 /dock_contact(best-effort)도 냄. 접점(로봇 원점 앞 contact_offset)이 판에 닿으면 contact=true.
팔·벽에 부딪히면 그 자리에서 멈춤. 실제 로봇 성능이 아니라 노드 배선·동작 확인용.

세계 좌표 = 충전대 좌표: 판 가운데가 원점, 충전대 축 +x. 로봇 시작 자세 start_x, start_y, start_yaw_deg.
서비스 /fake/reset (std_srvs/Trigger): 시작 자세로 되돌림 (randomize>0이면 시작 자세를 흔듦).
"""
import math

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool
from std_srvs.srv import Trigger

from dock_robot.synthetic import make_scene, simulate_scan


def _seg_cross(p1, p2, q1, q2):
    """선분 p1p2와 q1q2가 만나는가."""
    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    d1, d2 = cr(q1, q2, p1), cr(q1, q2, p2)
    d3, d4 = cr(p1, p2, q1), cr(p1, p2, q2)
    return (d1 * d2 <= 0) and (d3 * d4 <= 0)


class FakeScanPub(Node):
    def __init__(self):
        super().__init__('fake_scan_pub')
        p = self.declare_parameter
        self.rate_hz = float(p('rate_hz', 10.0).value)
        self.n_rays = int(p('n_rays', 500).value)
        self.noise = float(p('noise', 0.01).value)
        self.dropout = float(p('dropout', 0.01).value)
        self.frame_id = str(p('frame_id', 'laser').value)
        self.laser_yaw = math.radians(float(p('laser_yaw_deg', 0.0).value))
        self.laser_flip = bool(p('laser_flip', False).value)
        self.sim = bool(p('simulate_motion', True).value)
        self.c_off = float(p('contact_offset', 0.12).value)
        self.plate_w = float(p('plate_width', 0.08).value)
        self.start = (float(p('start_x', 0.9).value), float(p('start_y', 0.15).value),
                      math.radians(float(p('start_yaw_deg', 190.0).value)))
        self.randomize = float(p('randomize', 0.0).value)
        seed = int(p('seed', 0).value)
        self.rng = np.random.default_rng(seed)
        self.segs = make_scene(self.rng, back_wall=bool(p('back_wall', True).value),
                               side_wall=bool(p('side_wall', False).value), n_boxes=int(p('n_boxes', 2).value),
                               corridor=self.start[:2],
                               plate_width=self.plate_w, arm_length=float(p('arm_length', 0.20).value),
                               half_opening_deg=float(p('half_opening_deg', 60.0).value))
        self.pub_scan = self.create_publisher(LaserScan, 'scan', 10)
        self.pub_contact = self.create_publisher(Bool, 'dock_contact', qos_profile_sensor_data)
        self.pub_odom = self.create_publisher(Odometry, 'odom', 10)
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd, qos_profile_sensor_data)
        self.create_service(Trigger, '/fake/reset', self._on_reset)
        self.dt = 0.02
        self.create_timer(1.0 / self.rate_hz, self._pub_scan)
        self.create_timer(self.dt, self._step)
        self.create_timer(1.0, self._log)
        self._reset()
        self.get_logger().info(f'가짜 라이다: 장면 선분 {len(self.segs)}개, 시작 ({self.start[0]:.2f}, '
                               f'{self.start[1]:.2f}, {math.degrees(self.start[2]):.0f}deg), 움직임={self.sim}')

    def _reset(self):
        x, y, th = self.start
        if self.randomize > 0:
            k = self.randomize
            x += self.rng.uniform(-0.1, 0.1) * k
            y += self.rng.uniform(-0.15, 0.15) * k
            th += math.radians(self.rng.uniform(-15, 15) * k)
        self.pose = [x, y, th]
        self.odom0 = list(self.pose)
        self.cmd = (0.0, 0.0)
        self.t_cmd = -1.0
        self.contact = False
        self.blocked = False

    def _on_reset(self, req, res):
        self._reset()
        res.success = True
        res.message = f'시작 자세로: ({self.pose[0]:.2f}, {self.pose[1]:.2f}, {math.degrees(self.pose[2]):.0f}deg)'
        self.get_logger().info(res.message)
        return res

    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_cmd(self, msg):
        self.cmd = (msg.linear.x, msg.angular.z)
        self.t_cmd = self.now()

    def _front(self, x, y, th):
        return (x + self.c_off * math.cos(th), y + self.c_off * math.sin(th))

    def _step(self):
        if self.sim:
            v, w = self.cmd if self.now() - self.t_cmd < 0.2 else (0.0, 0.0)   # ESP32 워치독 흉내
            x, y, th = self.pose
            nx = x + v * math.cos(th) * self.dt
            ny = y + v * math.sin(th) * self.dt
            nth = th + w * self.dt
            f0, f1 = self._front(x, y, th), self._front(nx, ny, nth)
            hit_plate = hit_other = False
            for k, s in enumerate(self.segs):
                if _seg_cross(f0, f1, (s[0], s[1]), (s[2], s[3])):
                    if k == 0:
                        hit_plate = True
                    else:
                        hit_other = True
            if hit_plate or hit_other:
                if hit_plate and not self.contact:
                    fx, fy = f1
                    self.get_logger().info(f'접점 닿음: 옆 어긋남 {fy * 100:+.1f}cm, '
                                           f'각도 {math.degrees(nth - math.pi):+.1f}deg')
                self.contact = self.contact or hit_plate
                if hit_other and not self.blocked:
                    self.get_logger().warn('팔·벽에 부딪혀 멈춤')
                self.blocked = hit_other
                # 접점에서 더 들어가지 않게, 돌기만 허용
                self.pose[2] = nth if not hit_other else th
            else:
                self.pose = [nx, ny, nth]
                # 판에서 떨어지면 접점 풀림
                fx, fy = f1
                if self.contact and fx > 0.01:
                    self.contact = False
        b = Bool()
        b.data = bool(self.contact)
        self.pub_contact.publish(b)
        # 오도메트리 (시작 자세 기준)
        x0, y0, t0 = self.odom0
        x, y, th = self.pose
        c, s = math.cos(-t0), math.sin(-t0)
        ox, oy = c * (x - x0) - s * (y - y0), s * (x - x0) + c * (y - y0)
        oth = th - t0
        od = Odometry()
        od.header.stamp = self.get_clock().now().to_msg()
        od.header.frame_id = 'odom'
        od.child_frame_id = 'base_link'
        od.pose.pose.position.x, od.pose.pose.position.y = ox, oy
        od.pose.pose.orientation.z, od.pose.pose.orientation.w = math.sin(oth / 2), math.cos(oth / 2)
        od.twist.twist.linear.x, od.twist.twist.angular.z = self.cmd if self.now() - self.t_cmd < 0.2 else (0., 0.)
        self.pub_odom.publish(od)

    def _pub_scan(self):
        x, y, th = self.pose
        r, amin, inc = simulate_scan(x, y, th, self.segs, self.rng, n_rays=self.n_rays, noise=self.noise,
                                     dropout=self.dropout, laser_yaw=self.laser_yaw, laser_flip=self.laser_flip)
        m = LaserScan()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id = self.frame_id
        m.angle_min = amin
        m.angle_increment = inc
        m.angle_max = amin + inc * (self.n_rays - 1)
        m.scan_time = 1.0 / self.rate_hz
        m.time_increment = m.scan_time / self.n_rays
        m.range_min = 0.05
        m.range_max = 12.0
        m.ranges = [float(v) for v in r]
        self.pub_scan.publish(m)

    def _log(self):
        x, y, th = self.pose
        fx, fy = self._front(x, y, th)
        self.get_logger().info(f'로봇 ({x:+.3f}, {y:+.3f}, {math.degrees(th):.0f}deg) 접점~판 {math.hypot(fx, fy):.3f}m '
                               f'contact={self.contact} cmd=({self.cmd[0]:+.3f}, {self.cmd[1]:+.3f})')


def main(args=None):
    rclpy.init(args=args)
    node = FakeScanPub()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

"""V자 충전대 인식 노드: /scan -> /dock/pose, /dock/state.

/dock/pose  (geometry_msgs/PoseStamped, base_link): 충전대 판 가운데 위치 + 충전대 축 방향
            (축 = 판에서 로봇 쪽으로 나오는 방향. 로봇이 똑바로 들어가려면 이 방향의 반대를 봐야 함)
/dock/state (std_msgs/Float32MultiArray):
            [found, d, alpha_deg, phi_deg, x, y, axis_yaw_deg, score]
            found 1/0, d = 접점(로봇 원점 앞 contact_offset)~판 가운데 [m],
            alpha = 로봇 원점에서 본 판 가운데 방향 [도, + 왼쪽],
            phi = 충전대로 들어가는 방향과 로봇 정면 사이 각 [도, + 왼쪽, 0이면 나란함],
            x, y, axis_yaw = base_link 기준 판 가운데와 축. 못 찾으면 found=0, 나머지 NaN.
            score = 이번 스캔에서 쓴 인식 점수. NaN이면 이번엔 못 봐서 오도메트리로 옮긴 값(hold_sec까지)
            충전대 축은 V의 두 팔 직선(+판)에 모양 전체를 맞춰서 구함.
알고리즘: v_detector.py (split-and-merge + 모양 맞추기 + 빔 검증 + 시간 거르기)
"""
import math
import time
from dataclasses import fields

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Float32MultiArray

from dock_robot.fuzzy import dock_errors
from dock_robot.scan_preprocess import in_mask, parse_mask, scan_angles
from dock_robot.v_detector import DetectorParams, DockTracker, detect


def _yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class DockDetectorNode(Node):
    def __init__(self):
        super().__init__('dock_detector')
        p = self.declare_parameter
        self.yaw_off = float(p('scan_yaw_offset', 0.0).value)
        self.flip = bool(p('scan_flip', False).value)
        self.laser_x = float(p('laser_x', 0.0).value)
        self.laser_y = float(p('laser_y', 0.0).value)
        # 바퀴축 가운데(라이다 아래) -> 앞 접점 [m]. 12/12 결정: 범퍼 앞 0.08 + 접점 블록 0.04 = 0.12 (실물에서 재서 고침)
        self.contact_offset = float(p('contact_offset', 0.12).value)
        self.mask = parse_mask(p('mask_deg', '').value)
        self.base_frame = str(p('base_frame', 'base_link').value)
        self.use_odom = bool(p('use_odom_prediction', True).value)
        # 처음 잡을 때만: 로봇 좌표 (acquire_x, acquire_y) 반경 acquire_radius 안의 후보만 (0 이하면 끔)
        # 예: 로봇을 충전대 앞 약 1m에 세우고 시작하면 acquire_x:=1.0, acquire_radius:=0.5 -> 엉뚱한 V자를 덜 잡음
        self.acq = (float(p('acquire_x', 1.0).value), float(p('acquire_y', 0.0).value),
                    float(p('acquire_radius', 0.0).value))
        self.P = DetectorParams()
        for f in fields(DetectorParams):
            default = getattr(self.P, f.name)
            val = p(f.name, default).value
            setattr(self.P, f.name, type(default)(val))
        # 시간 방향 거르기: 기본값은 2D 시뮬레이터 fuzzy_perceived(policies.Perceived)와 같음
        self.tracker = DockTracker(
            alpha=float(p('smoothing_alpha', 0.3).value),
            gate_dist=float(p('gate_dist', 0.15).value),
            gate_yaw_deg=float(p('gate_yaw_deg', 25.0).value),
            confirm=int(p('confirm_frames', 2).value),
            switch=int(p('switch_frames', 5).value),
            hold_sec=float(p('hold_sec', 3.0).value),
        )
        # 오도메트리가 없으면 옮길 수가 없으므로 짧게만 유지
        self.hold_no_odom = float(p('hold_sec_no_odom', 0.3).value)

        self.create_subscription(LaserScan, 'scan', self._on_scan, qos_profile_sensor_data)
        self.create_subscription(Odometry, 'odom', self._on_odom, qos_profile_sensor_data)
        self.pub_pose = self.create_publisher(PoseStamped, 'dock/pose', 10)
        self.pub_state = self.create_publisher(Float32MultiArray, 'dock/state', 10)

        self.odom = None          # (x, y, yaw, 받은 시각)
        self.odom_prev = None     # 지난 스캔 때 오도메트리
        self.was_found = False
        self.n_scan = 0
        self.n_found = 0
        self.ms = []
        self.last = None
        self.create_timer(2.0, self._log_status)
        self.get_logger().info(
            f'V자 인식 시작: 판 {self.P.plate_width}m, 팔 {self.P.arm_length}m, 축에서 {self.P.half_opening_deg}도, '
            f'최대 {self.P.max_range}m, 앞 ±{self.P.sector_half_deg}도, scan_yaw_offset={self.yaw_off:.3f}rad, '
            f'scan_flip={self.flip}, 접점 {self.contact_offset}m')

    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_odom(self, msg):
        p = msg.pose.pose
        self.odom = (p.position.x, p.position.y, _yaw_of(p.orientation), self.now())

    def _odom_delta(self, now):
        """지난 스캔 이후 로봇이 움직인 양 (지난 로봇 좌표 기준). 오도메트리가 없거나 오래되면 None."""
        if not self.use_odom or self.odom is None or now - self.odom[3] > 0.5:
            self.odom_prev = None
            return None
        cur, prev = self.odom, self.odom_prev
        self.odom_prev = cur
        if prev is None:
            return None
        dxw, dyw = cur[0] - prev[0], cur[1] - prev[1]
        c, s = math.cos(-prev[2]), math.sin(-prev[2])
        dth = (cur[2] - prev[2] + math.pi) % (2 * math.pi) - math.pi
        return c * dxw - s * dyw, s * dxw + c * dyw, dth

    def _on_scan(self, msg):
        now = self.now()
        r = np.asarray(msg.ranges, dtype=np.float64)
        a = scan_angles(r.size, msg.angle_min, msg.angle_increment, self.yaw_off, self.flip)
        if self.mask:
            r = np.where(in_mask(a, self.mask), np.inf, r)
        t0 = time.perf_counter()
        cands = detect(a, r, self.P)
        self.ms.append((time.perf_counter() - t0) * 1000.0)
        for c in cands:             # 라이다 위치 -> 로봇 원점
            c.x += self.laser_x
            c.y += self.laser_y
        delta = self._odom_delta(now)
        if delta is not None:
            self.tracker.predict(*delta)
        ax, ay, ar = self.acq
        if ar > 0.0 and self.tracker.track is None:
            cands = [c for c in cands if math.hypot(c.x - ax, c.y - ay) <= ar]
        used = self.tracker.update(now, cands)
        odom_ok = self.use_odom and self.odom is not None and now - self.odom[3] <= 0.5
        found = self.tracker.found(now, None if odom_ok else self.hold_no_odom)
        self.n_scan += 1
        self.n_found += int(found)

        st = Float32MultiArray()
        if found:
            x, y, yaw = self.tracker.track
            d, alpha, phi = dock_errors(x, y, yaw, self.contact_offset)
            score = used.score if used is not None else float('nan')
            st.data = [1.0, d, alpha, phi, x, y, math.degrees(yaw), score]
            self.last = (d, alpha, phi)
            ps = PoseStamped()
            ps.header.stamp = msg.header.stamp
            ps.header.frame_id = self.base_frame
            ps.pose.position.x, ps.pose.position.y = float(x), float(y)
            ps.pose.orientation.z = math.sin(yaw / 2.0)
            ps.pose.orientation.w = math.cos(yaw / 2.0)
            self.pub_pose.publish(ps)
            if not self.was_found:
                self.get_logger().info(f'충전대 찾음: d={d:.3f}m alpha={alpha:+.1f}deg phi={phi:+.1f}deg')
        else:
            nan = float('nan')
            st.data = [0.0, nan, nan, nan, nan, nan, nan, nan]
            if self.was_found:
                self.get_logger().info('충전대 놓침')
        st.data = [float(v) for v in st.data]
        self.pub_state.publish(st)
        self.was_found = found

    def _log_status(self):
        if self.n_scan == 0:
            self.get_logger().warn('/scan이 2초 동안 안 옴 (라이다 드라이버·토픽 이름 확인)', throttle_duration_sec=10.0)
            return
        hz = self.n_scan / 2.0
        ms = np.mean(self.ms) if self.ms else float('nan')
        rate = 100.0 * self.n_found / self.n_scan
        last = (f'd={self.last[0]:.3f} alpha={self.last[1]:+.1f} phi={self.last[2]:+.1f}'
                if self.last and self.was_found else '-')
        self.get_logger().info(f'스캔 {hz:.1f}Hz, 계산 {ms:.1f}ms, 찾은 비율 {rate:.0f}%, {last}')
        self.n_scan = self.n_found = 0
        self.ms = []


def main(args=None):
    rclpy.init(args=args)
    node = DockDetectorNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

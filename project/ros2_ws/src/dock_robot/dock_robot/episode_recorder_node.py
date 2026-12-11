"""에피소드 기록 노드 (실험·사람 개입 데이터). README 9-2, 10장.

서비스 (std_srvs/Trigger):
  /episode/start    기록 시작 (+ enable_controller=true면 /dock/enable true 호출)
  /episode/success  성공으로 끝 (보통은 /dock_contact가 true가 되면 저절로 성공)
  /episode/fail     실패로 끝
  /episode/abort    저장하지 않고 버림
  끝나면 /dock/enable false 호출. max_episode_sec가 지나면 'timeout' 실패로 끝.

매 에피소드 전에 바꿀 값 (ros2 param set /episode_recorder <이름> <값>):
  controller (fuzzy/policy/...), condition (clean/clutter), start_pose (P1, P2, ...)

10Hz로 기록: 180칸 스캔(scan_preprocess, 학습과 같은 규칙), 실제로 나간 명령(/cmd_vel = twist_mux 출력),
  사람 개입(/cmd_vel_teleop을 최근 intervention_window초 안에 받았는지), /dock_contact, /odom 자세.

저장 (data_dir, 기본 ~/dock_data):
  episodes/ep_0001_<controller>_<condition>_<날짜>.npz
    scan (N,180 float32), cmd (N,2 float32),
    meta (N, 구조체: episode_id, source, condition, obstacle_seed, t) = project/learning/datafmt.py META_DTYPE
      source: 사람 개입 중인 줄은 'real_interv'(학습 쪽 <U16에 맞게 짧게), 아니면 'real_<controller>'
    + intervention (N bool), contact (N bool), odom (N,3 [x,y,yaw]), t (N float64, 시작부터 초),
      info (JSON 문자열: result, success, time_to_dock, interventions, ...)
  episodes.csv 한 줄 추가: episode, controller, mode(컨트롤러 설정), condition, start_pose, success, result, time_to_dock,
    interventions, intervention_steps, n_steps, duration, file, start_time
"""
import csv
import datetime
import glob
import json
import math
import os
import re

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool
from std_srvs.srv import SetBool, Trigger

from dock_robot.scan_preprocess import N_BEAMS, parse_mask, preprocess_scan

# project/learning/datafmt.py 와 같아야 함 (학습 코드가 시뮬레이션 데이터와 합칠 때)
META_DTYPE = np.dtype([
    ('episode_id', '<i4'),
    ('source', '<U16'),
    ('condition', '<U8'),
    ('obstacle_seed', '<i8'),
    ('t', '<f4'),
])

CSV_FIELDS = ['episode', 'controller', 'mode', 'condition', 'start_pose', 'success', 'result', 'time_to_dock',
              'interventions', 'intervention_steps', 'n_steps', 'duration', 'file', 'start_time']


def _yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class EpisodeRecorder(Node):
    def __init__(self):
        super().__init__('episode_recorder')
        p = self.declare_parameter
        self.data_dir = os.path.expanduser(str(p('data_dir', '~/dock_data').value))
        self.rate_hz = float(p('rate_hz', 10.0).value)
        p('controller', 'fuzzy')
        p('condition', 'clean')
        p('start_pose', 'P1')
        p('controller_mode', '')        # 컨트롤러가 /dock/enable 응답으로 알려 주지 않을 때 쓸 설명
        self.window = float(p('intervention_window', 0.5).value)
        self.cmd_timeout = float(p('cmd_timeout', 0.3).value)
        self.scan_timeout = float(p('scan_timeout', 0.5).value)
        self.max_sec = float(p('max_episode_sec', 60.0).value)
        self.auto_success = bool(p('auto_success_on_contact', True).value)
        self.enable_ctrl = bool(p('enable_controller', True).value)
        self.yaw_off = float(p('scan_yaw_offset', 0.0).value)
        self.flip = bool(p('scan_flip', False).value)
        self.laser_x = float(p('laser_x', 0.0).value)
        self.laser_y = float(p('laser_y', 0.0).value)
        self.mask = parse_mask(p('mask_deg', '').value)

        self.create_subscription(LaserScan, 'scan', self._on_scan, qos_profile_sensor_data)
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd, qos_profile_sensor_data)
        self.create_subscription(Twist, 'cmd_vel_teleop', self._on_teleop, qos_profile_sensor_data)
        self.create_subscription(Bool, 'dock_contact', self._on_contact, qos_profile_sensor_data)
        self.create_subscription(Odometry, 'odom', self._on_odom, qos_profile_sensor_data)
        self.create_service(Trigger, '/episode/start', self._srv_start)
        self.create_service(Trigger, '/episode/success', lambda q, s: self._srv_end(s, 'success'))
        self.create_service(Trigger, '/episode/fail', lambda q, s: self._srv_end(s, 'fail'))
        self.create_service(Trigger, '/episode/abort', self._srv_abort)
        self.enable_cli = self.create_client(SetBool, '/dock/enable')
        self.create_timer(1.0 / self.rate_hz, self._on_tick)

        self.scan = None
        self.t_scan = None
        self.cmd = (0.0, 0.0)
        self.t_cmd = None
        self.t_teleop = None
        self.contact = False
        self.odom = (math.nan, math.nan, math.nan)
        self.rec = None
        os.makedirs(os.path.join(self.data_dir, 'episodes'), exist_ok=True)
        self.get_logger().info(
            f'에피소드 기록 준비: {self.data_dir}, {self.rate_hz:.0f}Hz. 시작: ros2 service call /episode/start '
            f'std_srvs/srv/Trigger')

    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    # ---- 구독 ----
    def _on_scan(self, msg):
        self.scan = preprocess_scan(msg.ranges, msg.angle_min, msg.angle_increment, self.yaw_off, self.flip,
                                    self.laser_x, self.laser_y, mask=self.mask)
        self.t_scan = self.now()

    def _on_cmd(self, msg):
        self.cmd = (msg.linear.x, msg.angular.z)
        self.t_cmd = self.now()

    def _on_teleop(self, msg):
        self.t_teleop = self.now()

    def _on_odom(self, msg):
        p = msg.pose.pose
        self.odom = (p.position.x, p.position.y, _yaw_of(p.orientation))

    def _on_contact(self, msg):
        rising = msg.data and not self.contact
        self.contact = bool(msg.data)
        if rising and self.rec is not None and self.auto_success:
            self.get_logger().info('/dock_contact = true -> 성공')
            self._finish('success')

    # ---- 기록 ----
    def _next_id(self):
        ids = [0]
        for f in glob.glob(os.path.join(self.data_dir, 'episodes', 'ep_*.npz')):
            m = re.match(r'ep_(\d+)_', os.path.basename(f))
            if m:
                ids.append(int(m.group(1)))
        csv_path = os.path.join(self.data_dir, 'episodes.csv')
        if os.path.exists(csv_path):
            with open(csv_path, newline='', encoding='utf-8') as fh:
                for row in csv.DictReader(fh):
                    try:
                        ids.append(int(row['episode']))
                    except (KeyError, ValueError):
                        pass
        return max(ids) + 1

    def _call_enable(self, on):
        if not self.enable_ctrl:
            return
        if not self.enable_cli.service_is_ready():
            self.get_logger().warn('/dock/enable 서비스가 없음 (컨트롤러 노드가 떠 있는지 확인)')
            return
        req = SetBool.Request()
        req.data = on
        fut = self.enable_cli.call_async(req)
        fut.add_done_callback(lambda f: self._enable_done(f, on))

    def _enable_done(self, fut, on):
        try:
            r = fut.result()
            if not r.success:
                self.get_logger().error(f'/dock/enable {on} 실패: {r.message}')
            elif on and self.rec is not None and 'mode=' in r.message:
                # 컨트롤러가 알려 준 실제 설정 (예: 'fuzzy15 aim_ahead(...)', 'policy policy_A.npz')
                self.rec['mode'] = r.message.split('mode=', 1)[1].strip()
                self.get_logger().info(f'컨트롤러 설정: {self.rec["mode"]}')
        except Exception as e:  # noqa: BLE001
            self.get_logger().error(f'/dock/enable 호출 오류: {e}')

    def _srv_start(self, req, res):
        if self.rec is not None:
            res.success, res.message = False, f'이미 에피소드 {self.rec["id"]} 기록 중'
            return res
        gp = self.get_parameter
        controller = str(gp('controller').value)
        self.rec = dict(
            id=self._next_id(), controller=controller, condition=str(gp('condition').value),
            start_pose=str(gp('start_pose').value), t0=self.now(),
            start_time=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            scan=[], cmd=[], interv=[], contact=[], odom=[], t=[], t_contact=None,
            mode=str(gp('controller_mode').value),   # /dock/enable 응답이 오면 그 값으로 바뀜
        )
        self._call_enable(True)
        r = self.rec
        msg = (f'에피소드 {r["id"]} 시작: controller={r["controller"]}, condition={r["condition"]}, '
               f'start_pose={r["start_pose"]}')
        self.get_logger().info(msg)
        res.success, res.message = True, msg
        return res

    def _srv_end(self, res, result):
        if self.rec is None:
            res.success, res.message = False, '기록 중인 에피소드 없음'
            return res
        res.message = self._finish(result)
        res.success = True
        return res

    def _srv_abort(self, req, res):
        if self.rec is None:
            res.success, res.message = False, '기록 중인 에피소드 없음'
            return res
        self._call_enable(False)
        res.message = f'에피소드 {self.rec["id"]} 버림 (저장 안 함)'
        self.get_logger().warn(res.message)
        self.rec = None
        res.success = True
        return res

    def _on_tick(self):
        r = self.rec
        if r is None:
            return
        now = self.now()
        t = now - r['t0']
        if t > self.max_sec:
            self.get_logger().warn(f'{self.max_sec:.0f}초 지남 -> 실패(timeout)')
            self._finish('timeout')
            return
        if self.scan is None or now - self.t_scan > self.scan_timeout:
            self.get_logger().warn('/scan이 없어 이번 칸은 기록 안 함', throttle_duration_sec=2.0)
            return
        cmd = self.cmd if (self.t_cmd is not None and now - self.t_cmd <= self.cmd_timeout) else (0.0, 0.0)
        interv = self.t_teleop is not None and now - self.t_teleop <= self.window
        r['scan'].append(self.scan)
        r['cmd'].append(cmd)
        r['interv'].append(interv)
        r['contact'].append(self.contact)
        r['odom'].append(self.odom)
        r['t'].append(t)
        if self.contact and r['t_contact'] is None:
            r['t_contact'] = t

    def _finish(self, result):
        r = self.rec
        self.rec = None
        self._call_enable(False)
        n = len(r['t'])
        success = result == 'success'
        t_end = self.now() - r['t0']
        if success and r['t_contact'] is None:
            r['t_contact'] = t_end
        interv = np.array(r['interv'], dtype=bool)
        n_events = int(np.sum(interv[1:] & ~interv[:-1]) + (interv[0] if n else 0)) if n else 0
        src_default = f'real_{r["controller"]}'
        meta = np.zeros(n, dtype=META_DTYPE)
        meta['episode_id'] = r['id']
        meta['source'] = np.where(interv, 'real_interv', src_default) if n else []
        meta['condition'] = r['condition']
        meta['obstacle_seed'] = -1
        meta['t'] = np.array(r['t'], dtype=np.float32)
        ttd = r['t_contact'] if success else None
        info = dict(episode=r['id'], controller=r['controller'], controller_mode=r['mode'], condition=r['condition'],
                    start_pose=r['start_pose'], result=result, success=success, time_to_dock=ttd,
                    interventions=n_events, intervention_steps=int(interv.sum()), n_steps=n,
                    duration=t_end, rate_hz=self.rate_hz, start_time=r['start_time'],
                    scan_yaw_offset=self.yaw_off, scan_flip=self.flip, n_beams=N_BEAMS)
        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        name = f'ep_{r["id"]:04d}_{r["controller"]}_{r["condition"]}_{stamp}.npz'
        path = os.path.join(self.data_dir, 'episodes', name)
        np.savez_compressed(
            path,
            scan=np.array(r['scan'], dtype=np.float32).reshape(n, N_BEAMS),
            cmd=np.array(r['cmd'], dtype=np.float32).reshape(n, 2),
            meta=meta,
            intervention=interv,
            contact=np.array(r['contact'], dtype=bool),
            odom=np.array(r['odom'], dtype=np.float32).reshape(n, 3),
            t=np.array(r['t'], dtype=np.float64),
            info=np.array(json.dumps(info, ensure_ascii=False)),
        )
        csv_path = os.path.join(self.data_dir, 'episodes.csv')
        new = not os.path.exists(csv_path)
        with open(csv_path, 'a', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
            if new:
                w.writeheader()
            w.writerow(dict(episode=r['id'], controller=r['controller'], mode=r['mode'], condition=r['condition'],
                            start_pose=r['start_pose'], success=int(success), result=result,
                            time_to_dock='' if ttd is None else f'{ttd:.2f}', interventions=n_events,
                            intervention_steps=int(interv.sum()), n_steps=n, duration=f'{t_end:.2f}',
                            file=name, start_time=r['start_time']))
        msg = (f'에피소드 {r["id"]} 끝: {result}, {n}칸, {t_end:.1f}초'
               + (f', 도킹 {ttd:.1f}초' if ttd is not None else '') + f', 개입 {n_events}번 -> {path}')
        self.get_logger().info(msg)
        return msg


def main(args=None):
    rclpy.init(args=args)
    node = EpisodeRecorder()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

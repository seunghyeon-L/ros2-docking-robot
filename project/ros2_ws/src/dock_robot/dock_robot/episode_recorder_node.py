"""에피소드 기록 노드 (실험·사람 개입 데이터). README 9-2, 10장.

서비스 (std_srvs/Trigger):
  /episode/start    기록 시작 (+ enable_controller=true면 /dock/enable true 호출. 서비스가 없거나 거절되면 시작 안 함/버림)
  /episode/success  사람이 성공이라 판정하고 끝 (result=success_manual)
  /episode/fail     사람이 실패라 판정하고 끝 (result=fail)
  /episode/abort    npz는 저장하지 않고 CSV에 abort 한 줄만
  /dock_contact가 contact_debounce번 연속 true면 저절로 끝 (result=contact). 접점은 성공이 아님:
    비뚤게(팔에 먼저 닿고) 닿아도 접점은 켜지므로, 사람이 자·각도기로 재서(옆 ±2cm, 각도 ±10°) CSV에 판정을 적음.
  끝나면 /dock/enable false 호출(컨트롤러는 접점 뒤 0 명령을 1초 더 보냄). max_episode_sec가 지나면 timeout.

매 에피소드 전에 바꿀 값 (ros2 param set /episode_recorder <이름> <값>):
  controller (fuzzy/policy/...), condition (clean/clutter), start_pose (P1, P2, ...)

10Hz로 한 줄씩 기록: 180칸 스캔(scan_preprocess, 학습과 같은 규칙), 명령, 사람 개입, 접점, /odom 자세.
  intervention: 최근 intervention_window(0.5)초 안에 /cmd_vel_teleop을 받았는가
  cmd (학습 정답으로 쓰는 명령):
    개입 줄  = 사람이 마지막으로 보낸 /cmd_vel_teleop (0.5초 안). 키보드는 키를 누를 때만 보내서 /cmd_vel이 잠깐
               비는데, 그때 0을 넣으면 '사람이 멈추라 했다'로 잘못 배우므로 마지막 사람 명령을 씀
    자동 줄  = 실제로 나간 /cmd_vel (twist_mux 출력), cmd_timeout(0.3)초 넘게 없으면 0 (ESP32도 멈춤)
  cmd_sent: 모든 줄에서 실제로 나간 /cmd_vel (위 규칙의 '자동 줄' 값) — 참고용

저장 (data_dir, 기본 ~/dock_data):
  episodes/ep_0001_<controller>_<condition>_<날짜>.npz
    scan (N,180 float32), cmd (N,2 float32), cmd_sent (N,2 float32),
    meta (N, 구조체: episode_id, source, condition, obstacle_seed, t) = project/learning/datafmt.py META_DTYPE
      source: 사람 개입 중인 줄은 'real_interv'(학습 쪽 <U16에 맞게 짧게), 아니면 'real_<controller>'
    + intervention (N bool), contact_flags (N bool), contact (스칼라 bool), odom (N,3 [x,y,yaw]),
      t (N float64, 시작부터 초), info (JSON 문자열: result, contact, success, time_to_dock, interventions, mode, ...)
    + success (스칼라 bool): 사람이 판정했을 때만 (success_manual -> True, fail·timeout -> False). 접점만이면 없음.
    project/learning/finetune_real.py 가 읽는 키: scan, cmd, intervention, success (없으면 'dock_contact'를 찾는데,
      그 이름은 일부러 안 씀 -> 판정 없는 접점을 성공으로 쓰지 않음)
  episodes.csv 한 줄 추가: CSV_FIELDS (아래). success_manual 등 사람이 채우는 칸이 있음
"""
import csv
import datetime
import glob
import json
import math
import os
import re

import numpy as np
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.task import Future
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool
from std_srvs.srv import SetBool, Trigger

from dock_robot import trial_csv as tc
from dock_robot.node_main import run_node
from dock_robot.scan_preprocess import N_BEAMS, parse_mask, preprocess_scan

ENABLE_TIMEOUT_SEC = 3.0    # /episode/start 때 컨트롤러 켜기 응답을 기다리는 시간
CONTACT_TIMEOUT_SEC = 1.0   # /dock_contact가 이만큼 안 오면 접점 모름 (ESP32 끊김)

# project/learning/datafmt.py 와 같아야 함 (학습 코드가 시뮬레이션 데이터와 합칠 때)
META_DTYPE = np.dtype([
    ('episode_id', '<i4'),
    ('source', '<U16'),
    ('condition', '<U8'),
    ('obstacle_seed', '<i8'),
    ('t', '<f4'),
])

# contact: 접점이 닿아 끝났는가(0/1). 닿아도 비뚤게 닿을 수 있으므로 성공이 아님.
# success_manual, lateral_cm, heading_deg, failure_cause: 사람이 자·각도기로 재서 채우는 칸
#   (성공 = 옆 어긋남 ±2cm, 각도 ±10° 안). fail/timeout 줄은 0, /episode/success 줄은 1로 미리 채움
CSV_FIELDS = ['episode', 'controller', 'mode', 'condition', 'start_pose', 'result', 'contact', 'success_manual',
              'lateral_cm', 'heading_deg', 'failure_cause', 'time_to_dock', 'interventions', 'intervention_steps',
              'n_steps', 'duration', 'file', 'start_time']
# result: contact(접점) / success_manual(/episode/success) / fail(/episode/fail) / timeout / abort(npz 저장 안 함)


def _yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def episode_arrays(rec, contact, success=None):
    """기록 줄 목록(rec) -> npz에 넣을 배열들 (info 제외). 시험에서도 씀.

    contact: 접점이 닿아 끝났는가. success: 사람이 판정한 성공(True/False). 모르면 None -> 'success' 키를 안 씀
    (finetune_real --use-success가 '닿았지만 비뚤어진' 에피소드를 성공으로 쓰지 않게. 그래서 줄마다 접점은
    'dock_contact'가 아니라 'contact_flags'로 저장함 — finetune_real은 'dock_contact'도 성공으로 읽음)
    """
    n = len(rec['t'])
    interv = np.array(rec['interv'], dtype=bool).reshape(n)
    meta = np.zeros(n, dtype=META_DTYPE)
    meta['episode_id'] = rec['id']
    if n:
        meta['source'] = np.where(interv, 'real_interv', f'real_{rec["controller"]}')
    meta['condition'] = rec['condition']
    meta['obstacle_seed'] = -1
    meta['t'] = np.array(rec['t'], dtype=np.float32)
    out = dict(
        scan=np.array(rec['scan'], dtype=np.float32).reshape(n, N_BEAMS),
        cmd=np.array(rec['cmd'], dtype=np.float32).reshape(n, 2),
        cmd_sent=np.array(rec['cmd_sent'], dtype=np.float32).reshape(n, 2),
        meta=meta,
        intervention=interv,
        contact_flags=np.array(rec['contact'], dtype=bool).reshape(n),
        contact=np.array(bool(contact)),
        odom=np.array(rec['odom'], dtype=np.float32).reshape(n, 3),
        t=np.array(rec['t'], dtype=np.float64),
    )
    if success is not None:
        out['success'] = np.array(bool(success))
    return out


class EpisodeRecorder(Node):
    def __init__(self, **kwargs):
        super().__init__('episode_recorder', **kwargs)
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
        self.max_sec = float(p('max_episode_sec', 30.0).value)
        self.auto_success = bool(p('auto_success_on_contact', True).value)
        self.contact_debounce = int(p('contact_debounce', 3).value)
        self.enable_ctrl = bool(p('enable_controller', True).value)
        self.yaw_off = float(p('scan_yaw_offset', 0.0).value)
        self.flip = bool(p('scan_flip', False).value)
        self.laser_x = float(p('laser_x', 0.0).value)
        self.laser_y = float(p('laser_y', 0.0).value)
        self.mask = parse_mask(p('mask_deg', '').value)
        for ok, text in [(self.rate_hz > 0, 'rate_hz > 0'), (self.window >= 0, 'intervention_window >= 0'),
                         (self.cmd_timeout > 0 and self.scan_timeout > 0, 'cmd_timeout, scan_timeout > 0'),
                         (self.max_sec > 0, 'max_episode_sec > 0'),
                         (self.contact_debounce >= 1, 'contact_debounce >= 1')]:
            if not ok:
                self.get_logger().error(f'파라미터 오류: {text} 이어야 함')
                raise ValueError(text)

        self.create_subscription(LaserScan, 'scan', self._on_scan, qos_profile_sensor_data)
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd, qos_profile_sensor_data)
        self.create_subscription(Twist, 'cmd_vel_teleop', self._on_teleop, qos_profile_sensor_data)
        self.create_subscription(Bool, 'dock_contact', self._on_contact, qos_profile_sensor_data)
        self.create_subscription(Odometry, 'odom', self._on_odom, qos_profile_sensor_data)
        # /episode/start는 컨트롤러 응답을 기다림. 같은 묶음이면 기다리는 동안 응답 콜백·타이머·/scan·/dock_contact가
        # 모두 막혀 영원히 멈춤(12/12 E2E에서 잡음) -> 시작 서비스와 컨트롤러 클라이언트를 각각 다른 묶음에 둠
        self.g_start = MutuallyExclusiveCallbackGroup()
        self.g_enable = MutuallyExclusiveCallbackGroup()
        self.create_service(Trigger, '/episode/start', self._srv_start, callback_group=self.g_start)
        self.create_service(Trigger, '/episode/success', lambda q, s: self._srv_end(s, 'success_manual'))
        self.create_service(Trigger, '/episode/fail', lambda q, s: self._srv_end(s, 'fail'))
        self.create_service(Trigger, '/episode/abort', self._srv_abort)
        self.enable_cli = self.create_client(SetBool, '/dock/enable', callback_group=self.g_enable)
        self.create_timer(1.0 / self.rate_hz, self._on_tick)

        self.scan = None
        self.t_scan = None
        self.cmd = (0.0, 0.0)
        self.t_cmd = None
        self.teleop_cmd = (0.0, 0.0)
        self.t_teleop = None
        self.contact = False
        self.contact_count = 0
        self.t_contact = None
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
        self.teleop_cmd = (msg.linear.x, msg.angular.z)
        self.t_teleop = self.now()

    def _on_odom(self, msg):
        p = msg.pose.pose
        self.odom = (p.position.x, p.position.y, _yaw_of(p.orientation))

    def contact_now(self, now):
        return self.contact and self.t_contact is not None and now - self.t_contact <= CONTACT_TIMEOUT_SEC

    def _on_contact(self, msg):
        now = self.now()
        if self.t_contact is not None and now - self.t_contact > CONTACT_TIMEOUT_SEC:
            self.contact, self.contact_count = False, 0     # 끊겼다 다시 온 신호는 처음부터 셈
        self.t_contact = now
        if msg.data:
            self.contact_count += 1
        else:
            self.contact_count = 0
            self.contact = False
        if not self.contact and self.contact_count >= self.contact_debounce:
            self.contact = True
            if self.rec is not None and self.auto_success:
                self.get_logger().info(f'/dock_contact = true {self.contact_debounce}번 연속 -> 접점으로 끝 '
                                       f'(성공 여부는 자·각도기로 재서 CSV success_manual에)')
                self._finish('contact')

    # ---- 기록 ----
    def _next_id(self):
        ids = [0]
        for f in glob.glob(os.path.join(self.data_dir, 'episodes', 'ep_*.npz')):
            m = re.match(r'ep_(\d+)_', os.path.basename(f))
            if m:
                ids.append(int(m.group(1)))
        got = self._read_csv(os.path.join(self.data_dir, 'episodes.csv'))
        for row in (got[1] if got else []):
            try:
                ids.append(int(row.get('episode', '')))
            except (TypeError, ValueError):
                pass
        return max(ids) + 1

    def _read_csv(self, path):
        """episodes.csv 읽기 (엑셀로 저장해 BOM이나 cp949가 된 것도). 못 읽어도 죽지 않고 None."""
        if not os.path.exists(path):
            return None
        try:
            return tc.read_csv(path)
        except Exception as e:  # noqa: BLE001
            self.get_logger().error(f'{path}을 못 읽음({e}) -> 번호는 npz 파일 이름으로 정함')
            return None

    def _call_enable(self, on, ep_id=None):
        if not self.enable_ctrl:
            return
        if not self.enable_cli.service_is_ready():
            self.get_logger().warn('/dock/enable 서비스가 없음 (컨트롤러 노드가 떠 있는지 확인)')
            return
        req = SetBool.Request()
        req.data = on
        fut = self.enable_cli.call_async(req)
        fut.add_done_callback(lambda f: self._enable_done(f, on, ep_id))

    def _enable_done(self, fut, on, ep_id):
        try:
            r = fut.result()
        except Exception as e:  # noqa: BLE001
            r = None
            self.get_logger().error(f'/dock/enable 호출 오류: {e}')
        rec = self.rec if (self.rec is not None and self.rec['id'] == ep_id) else None
        if r is not None and r.success:
            if on and rec is not None and 'mode=' in r.message:
                # 컨트롤러가 알려 준 실제 설정 (예: 'fuzzy15 aim_ahead(...)', 'policy policy_A.npz')
                rec['mode'] = r.message.split('mode=', 1)[1].strip()
                self.get_logger().info(f'컨트롤러 설정: {rec["mode"]}')
            return
        if r is not None:
            self.get_logger().error(f'/dock/enable {on} 실패: {r.message}')
        if on and rec is not None:
            # 컨트롤러가 안 켜졌는데 timeout까지 기록하면 쓸모없는 '실패'가 남으므로 버림
            self.get_logger().error(f'에피소드 {rec["id"]} 버림 (저장 안 함): 컨트롤러가 켜지지 않음')
            self.rec = None

    async def _srv_start(self, req, res):
        """컨트롤러가 실제로 켜졌는지 확인한 뒤 성공이라고 답함 (거절되면 이유를 답하고 에피소드는 버림)."""
        if self.rec is not None:
            res.success, res.message = False, f'이미 에피소드 {self.rec["id"]} 기록 중'
            return res
        if self.enable_ctrl and not self.enable_cli.service_is_ready():
            res.success = False
            res.message = ('/dock/enable 서비스가 없어 시작 안 함 (fuzzy_dock/policy_node가 떠 있는지 확인. '
                           '사람 운전만 기록하려면 enable_controller:=false)')
            self.get_logger().error(res.message)
            return res
        gp = self.get_parameter
        controller = str(gp('controller').value)
        self.rec = dict(
            id=self._next_id(), controller=controller, condition=str(gp('condition').value),
            start_pose=str(gp('start_pose').value), t0=self.now(),
            start_time=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            scan=[], cmd=[], cmd_sent=[], interv=[], contact=[], odom=[], t=[], t_contact=None,
            mode=str(gp('controller_mode').value),   # /dock/enable 응답이 오면 그 값으로 바뀜
        )
        r = self.rec
        if self.enable_ctrl:
            why = await self._enable_and_wait(r)
            if why is not None:
                if self.rec is r:
                    self.rec = None
                self._call_enable(False)
                res.success, res.message = False, f'컨트롤러가 켜지지 않아 시작 안 함: {why}'
                self.get_logger().error(f'에피소드 {r["id"]} 버림 (저장 안 함): {why}')
                return res
        msg = (f'에피소드 {r["id"]} 시작: controller={r["controller"]}, condition={r["condition"]}, '
               f'start_pose={r["start_pose"]}')
        self.get_logger().info(msg)
        res.success, res.message = True, msg
        return res

    async def _enable_and_wait(self, rec):
        """/dock/enable true를 부르고 응답을 기다림. 켜졌으면 None, 아니면 이유(문자열)."""
        req = SetBool.Request()
        req.data = True
        done = Future()

        def finish(fut):
            if not done.done():
                done.set_result(fut)
        fut = self.enable_cli.call_async(req)
        fut.add_done_callback(finish)
        timer = self.create_timer(ENABLE_TIMEOUT_SEC, lambda: finish(None), callback_group=self.g_enable)
        got = await done
        timer.cancel()
        self.destroy_timer(timer)
        if got is None:
            return f'/dock/enable이 {ENABLE_TIMEOUT_SEC:.0f}초 안에 답하지 않음'
        try:
            r = got.result()
        except Exception as e:  # noqa: BLE001
            return f'/dock/enable 호출 오류: {e}'
        if not r.success:
            return r.message
        if 'mode=' in r.message:      # 컨트롤러가 알려 준 실제 설정 (예: 'fuzzy15 aim_ahead(...)')
            rec['mode'] = r.message.split('mode=', 1)[1].strip()
            self.get_logger().info(f'컨트롤러 설정: {rec["mode"]}')
        return None

    def destroy_node(self):
        """Ctrl+C 등으로 기록 중에 꺼지면 CSV에 abort 한 줄을 남김."""
        if self.rec is not None:
            r, self.rec = self.rec, None
            try:
                self._append_csv(r, 'abort', n=len(r['t']), t_end=self.now() - r['t0'], file='')
            except Exception as e:  # noqa: BLE001
                print(f'abort 줄을 못 씀: {e}')
        return super().destroy_node()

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
        r = self.rec
        self.rec = None
        self._call_enable(False)
        self._append_csv(r, 'abort', n=len(r['t']), t_end=self.now() - r['t0'], file='')
        res.message = f'에피소드 {r["id"]} 버림 (npz 저장 안 함, CSV에 abort 한 줄)'
        self.get_logger().warn(res.message)
        res.success = True
        return res

    def row_commands(self, now):
        """(학습용 cmd, 실제로 나간 cmd_sent, 개입 여부)."""
        sent = self.cmd if (self.t_cmd is not None and now - self.t_cmd <= self.cmd_timeout) else (0.0, 0.0)
        interv = self.t_teleop is not None and now - self.t_teleop <= self.window
        return (self.teleop_cmd if interv else sent), sent, interv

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
        cmd, sent, interv = self.row_commands(now)
        r['scan'].append(self.scan)
        r['cmd'].append(cmd)
        r['cmd_sent'].append(sent)
        r['interv'].append(interv)
        r['contact'].append(self.contact_now(now))
        r['odom'].append(self.odom)
        r['t'].append(t)
        if self.contact_now(now) and r['t_contact'] is None:
            r['t_contact'] = t

    @staticmethod
    def _events(interv):
        interv = np.asarray(interv, dtype=bool)
        return int(np.sum(interv[1:] & ~interv[:-1]) + interv[0]) if interv.size else 0

    def _append_csv(self, r, result, n, t_end, file, contact=False, success=None, ttd=None):
        csv_path = os.path.join(self.data_dir, 'episodes.csv')
        enc = 'utf-8'
        if os.path.exists(csv_path):
            got = self._read_csv(csv_path)
            if got is None or got[0] != CSV_FIELDS:     # 못 읽거나 예전 형식이면 옆으로 치우고 새로 시작 (BOM은 형식 차이가 아님)
                kind = 'broken' if got is None else 'old'
                old = csv_path.replace('.csv', f'_{kind}_{datetime.datetime.now():%m%d%H%M%S}.csv')
                os.rename(csv_path, old)
                self.get_logger().warn(f'episodes.csv를 {old}로 옮기고 새로 시작 ({kind})')
            elif got[2] == 'cp949':
                enc = 'cp949'                           # 엑셀이 저장한 글자 방식에 맞춰 이어 씀
        new = not os.path.exists(csv_path)
        interv = r['interv']
        with open(csv_path, 'a', newline='', encoding=enc, errors='replace') as fh:
            w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
            if new:
                w.writeheader()
            w.writerow(dict(
                episode=r['id'], controller=r['controller'], mode=r['mode'], condition=r['condition'],
                start_pose=r['start_pose'], result=result, contact=int(bool(contact)),
                success_manual='' if success is None else int(bool(success)),
                lateral_cm='', heading_deg='', failure_cause='timeout' if result == 'timeout' else '',
                time_to_dock='' if ttd is None else f'{ttd:.2f}', interventions=self._events(interv),
                intervention_steps=int(np.sum(interv)), n_steps=n, duration=f'{t_end:.2f}',
                file=file, start_time=r['start_time']))

    def _finish(self, result):
        """result: contact / success_manual / fail / timeout."""
        r = self.rec
        self.rec = None
        self._call_enable(False)
        n = len(r['t'])
        contact = result == 'contact' or bool(np.any(r['contact']))
        # 사람이 판정한 경우만 success를 앎: /episode/success -> True, fail·timeout -> False, 접점만 -> 모름(None)
        success = {'success_manual': True, 'fail': False, 'timeout': False}.get(result)
        t_end = self.now() - r['t0']
        if result in ('contact', 'success_manual') and r['t_contact'] is None:
            r['t_contact'] = t_end
        arrays = episode_arrays(r, contact, success)
        n_events = self._events(arrays['intervention'])
        ttd = r['t_contact'] if result in ('contact', 'success_manual') else None
        info = dict(episode=r['id'], controller=r['controller'], controller_mode=r['mode'], condition=r['condition'],
                    start_pose=r['start_pose'], result=result, contact=contact, success=success, time_to_dock=ttd,
                    interventions=n_events, intervention_steps=int(arrays['intervention'].sum()), n_steps=n,
                    duration=t_end, rate_hz=self.rate_hz, start_time=r['start_time'],
                    scan_yaw_offset=self.yaw_off, scan_flip=self.flip, n_beams=N_BEAMS,
                    intervention_window=self.window, cmd_rule='interv rows: last teleop cmd; others: /cmd_vel')
        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        name = f'ep_{r["id"]:04d}_{r["controller"]}_{r["condition"]}_{stamp}.npz'
        path = os.path.join(self.data_dir, 'episodes', name)
        np.savez_compressed(path, **arrays, info=np.array(json.dumps(info, ensure_ascii=False)))
        self._append_csv(r, result, n, t_end, name, contact, success, ttd)
        msg = (f'에피소드 {r["id"]} 끝: {result}, {n}칸, {t_end:.1f}초'
               + (f', 접점까지 {ttd:.1f}초' if ttd is not None else '') + f', 개입 {n_events}번 -> {path}')
        if result == 'contact':
            msg += ' | 자·각도기로 재서 CSV success_manual(1/0), lateral_cm, heading_deg를 채우세요'
        self.get_logger().info(msg)
        return msg


def main(args=None):
    run_node(EpisodeRecorder, args)


if __name__ == '__main__':
    main()

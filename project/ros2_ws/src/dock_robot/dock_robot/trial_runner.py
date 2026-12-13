"""실험 진행기: bringup.launch.py 하나만 띄워 둔 채, 순서표대로 방식(퍼지·정책)을 바꿔 가며 시도하고 바로 기록.

  ros2 launch dock_robot bringup.launch.py scan_yaw_offset:=... scan_flip:=... contact_offset:=...   # 터미널 1
  ros2 run dock_robot trial_runner --schedule ~/dock_data/schedule_clean.csv                          # 터미널 2 (평가)
  ros2 run dock_robot trial_runner --collect --policy policy_A --starts T1,T2,T3,T4,T5 --condition clean --n 10

하는 일
- 컨트롤러 노드(fuzzy_dock / policy_node)만 시도마다 켜고 끔. 라이다·에이전트·인식·기록기는 bringup이 계속 돌림.
  방식 파라미터(scan_yaw_offset, scan_flip, laser_x/y, mask_deg)는 떠 있는 기록기에서 읽어 똑같이 넣음.
- 평가(--schedule): 순서표에서 success가 빈칸인 시도를 차례로. 놓고 Enter -> 3초 세고 시작 -> 끝나면 재서 적음.
  순서표(success, time_s, collision, interventions, failure_cause, notes)와 ~/dock_data/episodes.csv
  (success_manual, lateral_cm, heading_deg, failure_cause)에 바로 저장(원자적 + .bak). 꺼져도 같은 명령으로 이어 함.
- 개입 데이터(--collect): 정책을 켜고 사람이 키보드(teleop)로 바로잡는 에피소드 모으기. 판정 없음.
- 안전: 끝낼 때·Ctrl+C·오류·SSH 끊김(SIGHUP) 때 /dock/enable false 뒤 컨트롤러를 끔. 진행기가 강제로 죽어도
  컨트롤러 자식에 PR_SET_PDEATHSIG(SIGTERM)를 걸어 두어 같이 꺼짐(-> 명령이 끊겨 ESP32 워치독이 멈춤).
진행 개수만 보여 주고 지금까지의 성공 수는 보여 주지 않음(재는 사람의 편향 막기).
"""
import argparse
import builtins
import ctypes
import math
import os
import re
import select
import signal
import subprocess
import sys
import threading
import time

import rclpy
from ament_index_python.packages import get_package_prefix, get_package_share_directory
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter, parameter_value_to_python
from rclpy.parameter_client import AsyncParameterClient
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from rclpy.utilities import remove_ros_args
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, Float32, Float32MultiArray
from std_srvs.srv import SetBool, Trigger

from dock_robot import trial_csv as tc
from dock_robot.mlp_policy import MlpPolicy

LABEL = {'fuzzy': '퍼지(고전)', 'policy_A': 'A(시뮬만)', 'policy_C': 'C_sim(시뮬 교정)', 'policy_C_real': 'C_real(실물 개입)'}
CONTROLLER_NODES = ('fuzzy_dock', 'policy_node')
BATTERY_WARN_V = 11.1     # 실험_절차.md 1장 4번
RATE_MIN = {'scan': 5.0, 'odom': 10.0, 'dock_contact': 10.0}


def print(*args, **kwargs):  # noqa: A001  터미널이 사라져(SSH 끊김) 출력이 실패해도 로봇 정지·정리는 끝까지 하게
    try:
        builtins.print(*args, **kwargs)
    except (OSError, ValueError):
        pass


class Quit(BaseException):
    """사용자가 끝냄 (q, Ctrl+C, SSH 끊김)."""


class LineIn:
    """표준 입력을 줄 단위로. 에피소드 도중에 's'+Enter를 볼 수 있게 select로 기다림."""

    def __init__(self, fd=None):
        self.fd = sys.stdin.fileno() if fd is None else fd
        self.buf = b''
        self.eof = False

    def poll(self, timeout):
        """timeout 초까지 기다려 한 줄이 오면 돌려줌, 없으면 None. 입력이 닫히면 Quit."""
        if b'\n' not in self.buf and not self.eof:
            r, _, _ = select.select([self.fd], [], [], timeout)
            if r:
                try:
                    data = os.read(self.fd, 4096)
                except OSError:          # 터미널이 사라짐 (SSH 끊김)
                    data = b''
                if data:
                    self.buf += data
                else:
                    self.eof = True
        if b'\n' in self.buf:
            line, self.buf = self.buf.split(b'\n', 1)
            return line.decode('utf-8', 'replace').strip()
        if self.eof:
            raise Quit('입력이 닫힘 (SSH 끊김?)')
        return None

    def flush(self):
        """쌓인 입력을 버림 (전에 더 누른 Enter가 로봇을 움직이지 않게)."""
        self.buf = b''
        while not self.eof and select.select([self.fd], [], [], 0)[0]:
            try:
                self.eof = not os.read(self.fd, 4096)
            except OSError:
                self.eof = True

    def ask(self, prompt):
        print(prompt, end='', flush=True)
        while True:
            line = self.poll(1.0)
            if line is not None:
                return line


def _die_with_parent():
    """자식에서 실행: 부모(진행기)가 죽으면 SIGTERM을 받음 (리눅스)."""
    try:
        ctypes.CDLL('libc.so.6', use_errno=True).prctl(1, signal.SIGTERM)
    except OSError:
        pass


class RobotLink(Node):
    """상태를 듣고(/scan, /odom, /dock_contact, /dock/state, /esp32_status, /battery_voltage) 서비스를 부름."""

    def __init__(self):
        super().__init__('trial_runner')
        self.n = {'scan': 0, 'odom': 0, 'dock_contact': 0, 'cmd_vel_auto': 0}
        self._contact, self._t_contact = False, 0.0
        self.dock = None
        self.cmd = (0.0, 0.0)
        self.odom_v = None
        self.status = None
        self.battery = None
        be = qos_profile_sensor_data
        self.create_subscription(LaserScan, 'scan', lambda m: self._count('scan'), be)
        self.create_subscription(Odometry, 'odom', self._on_odom, be)
        self.create_subscription(Bool, 'dock_contact', self._on_contact, be)
        self.create_subscription(Float32MultiArray, 'dock/state', lambda m: setattr(self, 'dock', list(m.data)), 10)
        self.create_subscription(Twist, 'cmd_vel', lambda m: setattr(self, 'cmd', (m.linear.x, m.angular.z)), be)
        self.create_subscription(Twist, 'cmd_vel_auto', lambda m: self._count('cmd_vel_auto'), 10)
        self.create_subscription(Float32MultiArray, 'esp32_status', lambda m: setattr(self, 'status', list(m.data)), be)
        self.create_subscription(Float32, 'battery_voltage', lambda m: setattr(self, 'battery', float(m.data)), be)
        self.cli = {k: self.create_client(Trigger, f'/episode/{k}') for k in ('start', 'fail', 'abort')}
        self.cli_enable = self.create_client(SetBool, '/dock/enable')
        self.recorder = AsyncParameterClient(self, 'episode_recorder')
        self.detector = AsyncParameterClient(self, 'dock_detector')
        # 미리 만들어 둠: 방금 만든 클라이언트는 서로 찾기 전이라 첫 응답이 버려질 수 있음 (12/12 WSL에서 겪음)
        self.ctrl_params = {n: AsyncParameterClient(self, n) for n in CONTROLLER_NODES}

    def _count(self, k):
        self.n[k] += 1

    def _on_odom(self, m):
        self.n['odom'] += 1
        self.odom_v = m.twist.twist.linear.x

    def _on_contact(self, m):
        self.n['dock_contact'] += 1
        self._contact = bool(m.data)
        self._t_contact = time.monotonic()

    @property
    def contact(self):
        """접점이 닿아 있는가. 1초 넘게 신호가 없으면(ESP32 끊김) 모름 -> False."""
        return bool(self._contact) and time.monotonic() - self._t_contact < 1.0

    # ---- 서비스 (메인 스레드에서 부름. 실행은 뒤 스레드의 executor) ----
    @staticmethod
    def wait(fut, timeout):
        t0 = time.monotonic()
        while not fut.done():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError('응답 없음')
            time.sleep(0.02)
        return fut.result()

    def trigger(self, name, timeout=5.0):
        cli = self.cli[name]
        if not cli.wait_for_service(timeout_sec=timeout):
            raise RuntimeError(f'{cli.srv_name} 서비스가 없음 (bringup이 떠 있는지 확인)')
        return self.wait(cli.call_async(Trigger.Request()), timeout)

    def disable(self, timeout=3.0):
        if self.controller_servers() == 0:
            return
        req = SetBool.Request()
        req.data = False
        try:
            if self.cli_enable.wait_for_service(timeout_sec=1.0):
                self.wait(self.cli_enable.call_async(req), timeout)
        except TimeoutError:
            print('  (주의) /dock/enable false 응답 없음 -> 컨트롤러를 바로 끔')

    def get_params(self, client, names, tries=4):
        """파라미터 읽기. 응답이 없으면 다시 물어봄. 노드가 없으면 None."""
        if not client.wait_for_services(timeout_sec=5.0):
            return None
        for k in range(tries):
            try:
                res = self.wait(client.get_parameters(names), 2.5)
                return {n: parameter_value_to_python(v) for n, v in zip(names, res.values)}
            except TimeoutError:
                if k == tries - 1:
                    raise
        return None

    def set_recorder(self, **kw):
        ps = [Parameter(k, value=v) for k, v in kw.items()]
        res = self.wait(self.recorder.set_parameters(ps), 5.0)
        bad = [r.reason for r in res.results if not r.successful]
        if bad:
            raise RuntimeError(f'기록기 파라미터를 못 바꿈: {bad}')

    def controller_servers(self):
        if hasattr(self, 'count_services'):
            return self.count_services('/dock/enable')
        return sum(1 for n in self.get_node_names() if n in CONTROLLER_NODES)


class Controller:
    """시도마다 바꾸는 컨트롤러 노드 하나 (자식 프로세스)."""

    def __init__(self, link, common, base_params, policies_dir, speed_scale, log_dir):
        self.link = link
        self.common = common
        self.base_params = base_params
        self.policies_dir = policies_dir
        self.speed_scale = speed_scale
        self.log_dir = log_dir
        self.proc = None
        self.name = None
        self.log_path = None

    def policy_path(self, name):
        return os.path.join(self.policies_dir, name + '.npz')

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, name):
        if self.running() and self.name == name:
            return
        self.stop()
        # 옛 컨트롤러가 사라진 게 보일 때까지 (컨트롤러 두 개가 겹치지 않게)
        t0 = time.monotonic()
        while self.link.controller_servers() > 0 and time.monotonic() - t0 < 25.0:
            time.sleep(0.1)
        if self.link.controller_servers() > 0:
            raise RuntimeError('/dock/enable 서버가 아직 보임 -> 다른 컨트롤러가 떠 있는지 확인')
        is_policy = name != 'fuzzy'
        exe = os.path.join(get_package_prefix('dock_robot'), 'lib', 'dock_robot',
                           'policy_node' if is_policy else 'fuzzy_dock')
        want = {'speed_scale': float(self.speed_scale), 'start_enabled': False}
        if is_policy:
            want.update(self.common)
            want['policy_path'] = self.policy_path(name)
        args = []
        for k, v in want.items():
            # YAML로 읽히므로 실수는 소수점, 문자열은 따옴표
            s = ('true' if v else 'false') if isinstance(v, bool) else f'{v:.6f}' if isinstance(v, float) else f'"{v}"'
            args += ['-p', f'{k}:={s}']
        os.makedirs(self.log_dir, exist_ok=True)
        self.log_path = os.path.join(self.log_dir, f'controller_{name}_{time.strftime("%m%d_%H%M%S")}.log')
        with open(self.log_path, 'w', encoding='utf-8') as log:
            self.proc = subprocess.Popen([exe, '--ros-args', '--params-file', self.base_params, *args],
                                         stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
                                         preexec_fn=_die_with_parent)
        self.name = name
        t0 = time.monotonic()
        while self.link.controller_servers() == 0:
            if self.proc.poll() is not None:
                raise RuntimeError(f'{LABEL.get(name, name)} 노드가 바로 꺼짐:\n{self.tail()}')
            if time.monotonic() - t0 > 15.0:
                raise RuntimeError(f'{LABEL.get(name, name)} 노드가 15초 안에 준비되지 않음:\n{self.tail()}')
            time.sleep(0.1)
        # 실제로 들어간 값을 읽어 확인
        node_name = 'policy_node' if is_policy else 'fuzzy_dock'
        got = self.link.get_params(self.link.ctrl_params[node_name], list(want)) or {}
        for k, v in want.items():
            g = got.get(k)
            same = (abs(g - v) < 1e-5) if isinstance(v, float) and isinstance(g, float) else g == v
            if not same:
                raise RuntimeError(f'컨트롤러 파라미터가 다르게 들어감: {k} = {g!r} (원하는 값 {v!r})')

    def tail(self, n=8):
        try:
            with open(self.log_path, encoding='utf-8', errors='replace') as f:
                return ''.join(f.readlines()[-n:])
        except OSError:
            return '(로그 없음)'

    def stop(self):
        if self.proc is None:
            return
        try:
            self.link.disable()
        except Exception as e:  # noqa: BLE001  끄는 길에서는 무엇이 나도 프로세스를 끔
            print(f'  (주의) 컨트롤러 끄기 요청 실패: {e}')
        for sig, wait in ((signal.SIGINT, 4.0), (signal.SIGTERM, 2.0), (signal.SIGKILL, 2.0)):
            if self.proc.poll() is not None:
                break
            try:
                os.killpg(self.proc.pid, sig)
            except ProcessLookupError:
                break
            try:
                self.proc.wait(wait)
            except subprocess.TimeoutExpired:
                continue
        self.proc = None
        self.name = None


class TrialRunner:
    def __init__(self, args, link, lin):
        self.a = args
        self.link = link
        self.lin = lin
        self.ctrl = None
        self.ep_active = None       # 진행 중인 에피소드 번호
        self.last_done = None       # 이번 실행에서 마지막으로 기록한 (줄 번호, 에피소드 번호)

    # ---------------- 시작 점검 ----------------
    def precheck(self, names):
        link, probs = self.link, []

        def line(ok, text, critical=True):
            mark = '[OK]  ' if ok else ('[문제]' if critical else '[주의]')
            print(f'  {mark} {text}')
            if not ok and critical:
                probs.append(text)

        print('시작 점검:')
        rec = None
        try:
            rec = link.get_params(link.recorder, ['data_dir', 'scan_yaw_offset', 'scan_flip', 'laser_x', 'laser_y',
                                                  'mask_deg', 'enable_controller', 'max_episode_sec', 'rate_hz'])
        except TimeoutError:
            pass
        line(rec is not None, '기록기(episode_recorder) 응답' + ('' if rec else ' 없음 -> bringup.launch.py를 먼저 띄우기'))
        if rec is None:
            raise SystemExit(1)
        line(bool(rec['enable_controller']), f'기록기가 시작할 때 컨트롤러를 켬 (enable_controller={rec["enable_controller"]})')
        det = None
        try:
            det = link.get_params(link.detector, ['scan_yaw_offset', 'scan_flip', 'contact_offset'])
        except TimeoutError:
            pass
        if det is None:
            line(False, '인식 노드(dock_detector) 응답 없음')
        else:
            same = abs(det['scan_yaw_offset'] - rec['scan_yaw_offset']) < 1e-6 and det['scan_flip'] == rec['scan_flip']
            line(same, f'라이다 방향 값이 기록기와 인식에서 같음: scan_yaw_offset={rec["scan_yaw_offset"]:.4f}, '
                       f'scan_flip={rec["scan_flip"]} (접점 거리 {det["contact_offset"]:.3f} m)')
        others = [n for n in link.get_node_names() if n in CONTROLLER_NODES]
        n_srv = link.controller_servers()
        line(not others and n_srv == 0, '다른 컨트롤러 없음' if not others and n_srv == 0 else
             f'다른 컨트롤러가 이미 떠 있음({", ".join(others) or "/dock/enable 서버"}) -> fuzzy/policy.launch를 끄고 '
             f'bringup.launch.py만 띄우기')
        n0 = dict(link.n)
        time.sleep(3.0)
        for k, lo in RATE_MIN.items():
            hz = (link.n[k] - n0[k]) / 3.0
            hint = {'scan': '라이다 USB·lidar_port', 'odom': 'ESP32·micro-ROS 에이전트(ROS_DOMAIN_ID)',
                    'dock_contact': 'ESP32·micro-ROS 에이전트'}[k]
            line(hz >= lo, f'/{k} {hz:.1f}Hz' + ('' if hz >= lo else f' (기준 {lo:.0f}Hz 이상) -> {hint} 확인'))
        if link.status is None:
            line(False, '/esp32_status 없음 (폭주 감지 상태를 못 봄)', critical=False)
        elif len(link.status) > 15:
            line(link.status[15] < 0.5, 'ESP32 폭주 감지(fault) 없음' if link.status[15] < 0.5 else
                 'ESP32가 폭주 감지(fault)로 멈춰 있음 -> 바퀴·엔코더 확인 뒤 ESP32 리셋(EN)')
        b = link.battery
        if b is None or not math.isfinite(b):
            line(True, '배터리 전압 없음(NaN, 분압 연결 전) -> 멀티미터로 재고 기록지에 적기', critical=False)
        else:
            low = '' if b >= BATTERY_WARN_V else f' < {BATTERY_WARN_V}V -> 충전 뒤 진행'
            line(b >= BATTERY_WARN_V, f'배터리 {b:.2f}V{low}', critical=False)
        for name in names:
            if name == 'fuzzy':
                continue
            path = os.path.join(self.a.policies_dir, name + '.npz')
            try:
                MlpPolicy(path)
                line(True, f'정책 파일 {path}')
            except Exception as e:  # noqa: BLE001
                line(False, f'정책 파일 {path} 을 못 읽음: {e} -> 데스크탑 models/{name}.npz를 Pi의 {self.a.policies_dir}로 복사')
        line(True, f'에피소드 제한 시간 {rec["max_episode_sec"]:.0f}초, speed_scale {self.a.speed_scale}')
        if probs:
            print(f'\n문제 {len(probs)}개가 있어 시작하지 않습니다. 고친 뒤 같은 명령을 다시 실행하세요.')
            raise SystemExit(1)
        self.data_dir = os.path.expanduser(rec['data_dir'])
        self.ep_csv = os.path.join(self.data_dir, 'episodes.csv')
        self.max_sec = float(rec['max_episode_sec'])
        self.rec_rate = float(rec['rate_hz'])
        common = {k: rec[k] for k in ('scan_yaw_offset', 'scan_flip', 'laser_x', 'laser_y', 'mask_deg')}
        common = {k: (float(v) if k in ('scan_yaw_offset', 'laser_x', 'laser_y') else v) for k, v in common.items()}
        self.ctrl = Controller(self.link, common, self.a.params_file, self.a.policies_dir, self.a.speed_scale,
                               os.path.join(self.data_dir, 'logs'))

    # ---------------- 에피소드 하나 ----------------
    def read_episode(self, ep_id):
        if not os.path.exists(self.ep_csv):
            return None
        _, rows, _ = tc.read_csv(self.ep_csv)
        return tc.find_episode(rows, ep_id)

    def edit_episode(self, ep_id, fn):
        fields, rows, enc = tc.read_csv(self.ep_csv)
        row = tc.find_episode(rows, ep_id)
        if row is None:
            raise RuntimeError(f'{self.ep_csv}에 에피소드 {ep_id} 줄이 없음')
        fn(row)
        tc.write_csv_atomic(self.ep_csv, fields, rows, enc)

    def run_episode(self, controller, condition, start, on_started=None):
        """시작 -> 끝날 때까지 지켜봄. 돌려줌: episodes.csv 줄(dict) 또는 None(안 켜짐 -> 다시)."""
        link = self.link
        link.set_recorder(controller=controller, condition=condition, start_pose=start)
        for k in (3, 2, 1):
            print(f'\r  {k}초 뒤 시작...  (Enter = 취소) ', end='', flush=True)
            if self.lin.poll(1.0) is not None:
                print('\n  취소함: 시작하지 않았고 기록도 안 남김')
                return None
        print('\r' + ' ' * 30 + '\r', end='')
        if link.status and len(link.status) > 15 and link.status[15] >= 0.5:
            print('  ESP32 fault([15]=1) -> 모터 스위치 끄고 EN 버튼, 그다음 다시')
            return None
        if link.contact:
            print('  접점이 켜져 있어 시작하지 않음 (로봇을 충전대에서 떼기)')
            return None
        res = link.trigger('start')
        m = re.search(r'에피소드 (\d+) 시작', res.message or '')
        if not res.success or not m:
            print(f'  시작 안 됨: {res.message}')
            return None
        ep = int(m.group(1))
        self.ep_active = ep
        if on_started is not None:
            on_started(ep)
        n0, t0 = link.n['cmd_vel_auto'], time.monotonic()
        checked = False
        last_print = 0.0
        while True:
            row = self.read_episode(ep)
            if row is not None:
                self.ep_active = None
                link.disable()
                print()
                return row
            if not self.ctrl.running():
                print(f'\n  컨트롤러가 꺼짐 -> 버리고 다시. 로그 끝부분:\n{self.ctrl.tail()}')
                self.abort_active()
                return None
            t = time.monotonic() - t0
            if not checked and t > 2.0:
                checked = True
                if link.n['cmd_vel_auto'] == n0:
                    print(f'\n  컨트롤러가 켜지지 않음. 로그({self.ctrl.log_path}) 끝부분:\n{self.ctrl.tail()}')
                    self.abort_active()
                    return None
            if t > self.max_sec + 15.0:
                print('\n  기록기가 끝을 알려 주지 않음 -> 버리고 다시')
                self.abort_active()
                return None
            if t - last_print > 0.5:
                last_print = t
                self.print_live(t)
            line = self.lin.poll(0.2)
            if line is not None and line.lower() == 's':
                print('\n  멈춤 요청 -> 실패로 끝냄')
                self.link.disable()
                link.trigger('fail')

    def print_live(self, t):
        d = self.link.dock
        if d and len(d) >= 4 and d[0] > 0.5:
            dock = f'd={d[1]:.2f}m 방향={d[2]:+5.1f}°'
        else:
            dock = '충전대 안 보임      '
        v, w = self.link.cmd
        ov = self.link.odom_v
        ov = f'{ov:+.2f}' if ov is not None else '  ? '
        txt = (f'  [{t:4.1f}/{self.max_sec:.0f}초] {dock}  명령 v={v:+.2f} w={w:+.2f}  실제 v={ov}  '
               f'접점={"예" if self.link.contact else "아니오"}   (s+Enter = 멈추고 실패)')
        print('\r' + txt if sys.stdout.isatty() else txt, end='' if sys.stdout.isatty() else '\n', flush=True)

    def abort_active(self):
        if self.ep_active is None:
            return
        try:
            self.link.disable()
            r = self.link.trigger('abort')
            print(f'  {r.message}')
        except Exception as e:  # noqa: BLE001
            print(f'  (주의) 에피소드 버리기 실패: {e}')
        self.ep_active = None

    # ---------------- 물어보기 ----------------
    def ask_yes(self, prompt):
        while True:
            a = self.lin.ask(prompt + ' [y/n] ').lower()
            if a in ('y', 'ㅛ'):
                return True
            if a in ('n', 'ㅜ'):
                return False
            print('  y 또는 n을 입력하세요.')

    def ask_number(self, prompt):
        """숫자를 꼭 받음 (그냥 Enter를 0으로 치지 않음). 'x'면 None(다시 하기)."""
        while True:
            a = self.lin.ask(prompt)
            if a.lower() == 'x':
                return None
            v = tc.parse_number(a)
            if v is not None:
                return v
            print('  숫자를 입력하세요 (예: 1.5, -0.8, 0). 잴 수 없으면 x.')

    def ask_cause(self, suggested):
        print('  실패 원인: ' + '  '.join(f'{k}={v}' for k, v in tc.CAUSES.items()))
        while True:
            a = self.lin.ask(f'  번호 (Enter = {suggested} {tc.CAUSES[suggested]}): ') or suggested
            if a in tc.CAUSES:
                break
            print('  1~6 가운데 하나를 입력하세요.')
        if a == '6':
            t = self.lin.ask('  기타 내용(짧게): ').replace(',', ' ').strip()
            return f'기타: {t}' if t else '기타'
        return tc.CAUSES[a]

    def judge_contact(self, ep):
        """접점으로 끝난 시도를 재서 판정. 돌려줌 dict 또는 None(다시 하기)."""
        print('  접점이 닿아 끝났습니다. 로봇을 움직이지 말고 자와 각도기로 재세요.')
        lat = self.ask_number('  옆 어긋남 [cm] (접점이 판 가운데보다 왼쪽이면 +, 오른쪽이면 -. 잴 수 없으면 x): ')
        if lat is None:
            return None
        head = self.ask_number('  각도 오차 [도] (로봇이 왼쪽으로 돌아가 있으면 +, 오른쪽이면 -. 잴 수 없으면 x): ')
        if head is None:
            return None
        wing = self.ask_yes('  판보다 날개(팔)에 먼저 닿았습니까?')
        ok = tc.judge(lat, head, wing)
        cause = None
        if not ok:
            cause = self.ask_cause(tc.suggest_cause('contact', lat, head, wing))
        return dict(success=ok, lat=lat, head=head, cause=cause, collision=wing or cause in tc.COLLISION_CAUSES)

    # ---------------- 평가 (순서표) ----------------
    def save_schedule(self):
        tc.write_csv_atomic(self.a.schedule, self.fields, self.rows, self.enc)

    def record(self, i, ep, er, verdict):
        """episodes.csv -> 순서표 순으로 저장 (중간에 꺼지면 순서표가 빈칸이라 다음에 이어 붙임)."""
        cause = '' if verdict['success'] else verdict['cause']
        self.edit_episode(ep, lambda r: tc.fill_episode_row(r, verdict['success'], verdict.get('lat'),
                                                            verdict.get('head'), cause))
        t = er.get('time_to_dock') or er.get('duration')
        inter = int(float(er.get('interventions') or 0))
        if 'lat' in verdict and verdict['lat'] is not None:
            notes = f'ep {ep}; 옆 {verdict["lat"]:+.1f}cm 각도 {verdict["head"]:+.0f}도'
        else:
            notes = f'ep {ep}'
        memo = self.lin.ask('  메모 (없으면 Enter): ').replace(',', ' ').strip()
        if memo:
            notes += f'; {memo}'
        tc.fill_schedule_row(self.rows[i], verdict['success'], t, verdict.get('collision', False), inter,
                             verdict.get('cause'), notes)
        self.save_schedule()
        self.last_done = (i, ep)
        if inter:
            print('  (주의) 이 시도에 사람 명령(teleop)이 기록됨 -> 분석에서 자율 성공으로 안 셈. 평가에서는 손대지 않기')
        left = len(tc.pending_indices(self.rows))
        print(f'  기록함 (에피소드 {ep}). 남은 시도 {left}개 / 전체 {len(self.rows)}개')

    def finish_trial(self, i, ep, er):
        """끝난 에피소드 -> 판정·기록. 돌려줌 True(기록함) / False(다시)."""
        result = er.get('result')
        if result == 'contact':
            v = self.judge_contact(ep)
            if v is None:
                self.edit_episode(ep, lambda r: tc.mark_episode_redo(r, '측정 불가 - 다시 함'))
                tc.clear_schedule_row(self.rows[i], f'ep{ep} 측정 불가')
                self.save_schedule()
                print('  이 시도는 버리고 다시 합니다.')
                return False
        elif result == 'timeout':
            if not self.ask_yes('  제한 시간 초과. 로봇이 스스로 움직이다가 시간이 다 됐습니까? (안 움직였거나 stop·estop을 눌렀으면 n)'):
                self.edit_episode(ep, lambda r: tc.mark_episode_redo(r, '장비 문제 - 다시 함'))
                tc.clear_schedule_row(self.rows[i], f'ep{ep} 장비 문제')
                self.save_schedule()
                return False
            v = dict(success=False, lat=None, head=None, cause=tc.CAUSES['4'], collision=False)
        elif result in ('fail', 'success_manual'):
            cause = self.ask_cause(tc.suggest_cause(result))
            v = dict(success=False, lat=None, head=None, cause=cause, collision=cause in tc.COLLISION_CAUSES)
        else:
            tc.clear_schedule_row(self.rows[i], f'ep{ep} 버림')
            self.save_schedule()
            return False
        self.record(i, ep, er, v)
        return True

    def resume_check(self):
        """notes에 'ep N 진행 중'이 남은(= 진행기가 중간에 꺼진) 빈칸 시도를 이어 붙임."""
        for i in tc.pending_indices(self.rows):
            row = self.rows[i]
            if '진행 중' not in (row.get('notes') or ''):
                continue
            ep = tc.episode_in_notes(row)
            er = self.read_episode(ep) if ep is not None else None
            if er is None:          # 기록기가 아직 옛 에피소드를 기록 중
                try:
                    self.link.trigger('abort')
                    er = self.read_episode(ep)
                except (RuntimeError, TimeoutError):
                    pass
            print(f'\n지난번에 시도 {row.get("trial")}({LABEL.get(row["controller"], row["controller"])}, {row["start_id"]}, '
                  f'에피소드 {ep})를 하다가 진행기가 꺼졌습니다.')
            if er is not None and er.get('result') != 'abort' and tc.episode_judged(er):
                # 진행기가 판정까지 적고 순서표에 옮기기 전에 꺼짐 -> 그대로 옮김
                ok = er['success_manual'].strip() == '1'
                lat, head = tc.parse_number(er.get('lateral_cm')), tc.parse_number(er.get('heading_deg'))
                tc.fill_schedule_row(row, ok, er.get('time_to_dock') or er.get('duration'),
                                     (er.get('failure_cause') or '') in tc.COLLISION_CAUSES,
                                     int(float(er.get('interventions') or 0)), er.get('failure_cause'),
                                     f'ep {ep}' + (f'; 옆 {lat:+.1f}cm 각도 {head:+.0f}도' if lat is not None else ''))
                self.save_schedule()
                print('  에피소드 기록에 판정이 있어 순서표로 옮겼습니다.')
                continue
            if er is not None and er.get('result') == 'contact':
                if self.ask_yes('  접점이 닿아 끝난 기록이 있습니다. 로봇이 아직 그 자리에 있어 지금 잴 수 있습니까?'):
                    if self.finish_trial(i, ep, er):
                        continue
                    continue
            elif er is not None and er.get('result') in ('timeout', 'fail'):
                if self.ask_yes(f'  기록 결과가 {er["result"]}입니다. 진행기가 꺼지기 전에 정말 그렇게 끝났습니까? '
                                f'(꺼진 탓에 멈춘 거면 n)'):
                    if self.finish_trial(i, ep, er):
                        continue
            if er is not None:
                self.edit_episode(ep, lambda r: tc.mark_episode_redo(r, '중간에 끊김 - 다시 함'))
            tc.clear_schedule_row(row, f'ep{ep} 중간에 끊김')
            self.save_schedule()
            print('  이 시도는 처음부터 다시 합니다.')

    def redo_last(self):
        if self.last_done is None:
            print('  이번 실행에서 기록한 시도가 없습니다.')
            return None
        i, ep = self.last_done
        row = self.rows[i]
        if not self.ask_yes(f'  시도 {row.get("trial")}(에피소드 {ep})의 기록을 지우고 다시 할까요?'):
            return None
        self.edit_episode(ep, lambda r: tc.mark_episode_redo(r, '사람이 다시 하기로 함'))
        tc.clear_schedule_row(row, f'ep{ep} 다시 함')
        self.save_schedule()
        self.last_done = None
        return i

    def run_schedule(self):
        self.fields, self.rows, self.enc = tc.read_csv(self.a.schedule)
        need = ['trial', 'condition', 'controller', 'start_id', 'success', 'time_s', 'collision', 'interventions',
                'failure_cause', 'notes']
        miss = [c for c in need if c not in self.fields]
        if miss:
            raise SystemExit(f'{self.a.schedule}에 칸이 없음: {miss} (make_schedule.py로 만든 순서표인지 확인)')
        todo = tc.pending_indices(self.rows)
        names = sorted({self.rows[i]['controller'] for i in todo})
        self.precheck(names)
        if self.a.check:
            print('\n점검만 했습니다 (--check).')
            return
        self.resume_check()
        queue = tc.pending_indices(self.rows)
        total = len(self.rows)
        print(f'\n순서표 {self.a.schedule}: 전체 {total}개 중 {len(queue)}개 남음. 놓고 재는 동안 로봇은 멈춰 있습니다.')
        while queue:
            i = queue[0]
            row = self.rows[i]
            name = row['controller']
            if not self.ctrl.running() or self.ctrl.name != name:
                print(f'\n방식을 바꾸는 중: {LABEL.get(name, name)} ...', flush=True)
                self.ctrl.start(name)
            k = total - len(tc.pending_indices(self.rows)) + 1
            print(f'\n── 시도 {row.get("trial")} ({k}/{total}) ── 방식: {LABEL.get(name, name)}, 조건: {row["condition"]}')
            try:
                where = tc.describe_start(row['start_x_m'], row['start_y_m'], row['start_heading_deg'])
            except (KeyError, TypeError, ValueError):
                where = '순서표에 출발점 좌표가 없음(바닥 표시를 보고 놓기)'
            print(f'   출발점 {row["start_id"]}: {where}. 바퀴축 가운데를 십자에.')
            self.lin.flush()
            cmd = self.lin.ask('   로봇을 놓고 물러난 뒤 g+Enter  [s=나중에, r=직전 시도 다시, q=끝내기] ').lower()
            if cmd == 'q':
                raise Quit('q')
            if cmd == 's':
                queue.append(queue.pop(0))
                print('   이 시도는 이번 실행의 맨 뒤로 미룹니다.')
                continue
            if cmd == 'r':
                j = self.redo_last()
                if j is not None:
                    queue = [j] + [q for q in queue if q != j]
                continue
            if cmd not in ('g', 'ㅎ'):
                print('   g, s, r, q 가운데 하나를 입력하고 Enter.')
                continue
            if self.link.contact:
                print('   접점이 이미 닿아 있습니다(/dock_contact=true). 로봇을 충전대에서 떼고 출발점에 다시 놓으세요.')
                continue

            def started(ep, i=i):
                self.rows[i]['notes'] = f'ep {ep} 진행 중'
                self.save_schedule()
            er = self.run_episode(name, row['condition'], row['start_id'], started)
            if er is None:
                if '진행 중' in (self.rows[i]['notes'] or ''):
                    tc.clear_schedule_row(self.rows[i], '')
                    self.save_schedule()
                continue
            ep = int(er['episode'])
            if self.finish_trial(i, ep, er):
                queue.pop(0)
        print('\n순서표의 시도를 모두 마쳤습니다.')

    # ---------------- 개입 데이터 모으기 ----------------
    def run_collect(self):
        starts = [s.strip() for s in self.a.starts.split(',') if s.strip()]
        bad = [s for s in starts if s not in tc.TRAIN_STARTS]
        if bad:
            raise SystemExit(f'모르는 출발점: {bad} (쓸 수 있는 것: {", ".join(tc.TRAIN_STARTS)}. S1~S6은 시험용이라 안 씀)')
        self.precheck([self.a.policy])
        if self.a.check:
            return
        self.ctrl.start(self.a.policy)
        print(f'\n개입 데이터 모으기: {LABEL.get(self.a.policy, self.a.policy)}, {self.a.condition}, {self.a.n}개.')
        print('  로봇이 틀어지는 순간 다른 터미널의 키보드(teleop)로 넘겨받아 접점까지 몰아 주세요. 손을 떼면 0.5초 뒤 정책이 이어 갑니다.')
        k = 0
        while k < self.a.n:
            s = starts[k % len(starts)]
            p = tc.TRAIN_STARTS[s]
            print(f'\n── 개입 에피소드 {k + 1}/{self.a.n} ── 출발점 {s}: '
                  f'{tc.describe_start(p["x"], p["y"], p["heading_deg"])}')
            self.lin.flush()
            cmd = self.lin.ask('   로봇을 놓고 물러난 뒤 g+Enter  [s=이 출발점 건너뛰기, q=끝내기] ').lower()
            if cmd == 'q':
                raise Quit('q')
            if cmd == 's':
                k += 1
                continue
            if cmd not in ('g', 'ㅎ'):
                continue
            if self.link.contact:
                print('   접점이 이미 닿아 있습니다. 로봇을 떼고 다시.')
                continue
            er = self.run_episode(self.a.policy, self.a.condition, s)
            if er is None:
                continue
            k += 1
            steps = int(float(er.get('intervention_steps') or 0))
            _, rows, _ = tc.read_csv(self.ep_csv)
            st = tc.collect_stats(rows, self.a.policy, self.rec_rate)
            print(f'  끝({er["result"]}): 이번 개입 {steps / self.rec_rate:.1f}초. 지금까지 {self.a.policy} 개입 에피소드 '
                  f'{st["with_intervention"]}개(목표 15~20), 전체 {st["episodes"]}개, 사람 운전 합계 {st["intervention_sec"]:.0f}초')
        print('\n다 모았습니다. ~/dock_data를 데스크탑으로 복사해 finetune_real.py로 학습하세요.')

    def cleanup(self):
        if self.ctrl is None:
            return      # 시작 점검에서 멈춤: 컨트롤러를 켠 적이 없음(다른 사람이 띄운 컨트롤러는 건드리지 않음)
        print('\n로봇을 멈추고 컨트롤러를 끕니다...')
        if self.ep_active is not None:
            self.abort_active()
        self.ctrl.stop()
        print('정리 끝. 같은 명령을 다시 실행하면 이어서 합니다.')


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description='실험 진행기 (bringup.launch.py가 떠 있어야 함)')
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--schedule', help='순서표 CSV (make_schedule.py). 평가 모드')
    g.add_argument('--collect', action='store_true', help='개입 데이터 모으기 모드')
    ap.add_argument('--policy', default='policy_A', help='--collect에서 돌릴 정책 이름 (~/policies/<이름>.npz)')
    ap.add_argument('--starts', default='T1,T2,T3,T4,T5', help='--collect 출발점 (쉼표, 순서대로 돌아가며)')
    ap.add_argument('--condition', default='clean', choices=['clean', 'clutter'], help='--collect 조건 이름')
    ap.add_argument('--n', type=int, default=10, help='--collect 에피소드 수')
    ap.add_argument('--policies-dir', default='~/policies', help='정책 .npz 폴더')
    ap.add_argument('--speed-scale', type=float, default=1.0, help='컨트롤러 speed_scale (결과표는 1.0)')
    ap.add_argument('--params-file', default='', help='기본: 패키지 config/dock_robot.yaml')
    ap.add_argument('--check', action='store_true', help='시작 점검만 하고 끝')
    a = ap.parse_args(argv)
    if not 0.0 < a.speed_scale <= 1.0:
        ap.error('--speed-scale은 0보다 크고 1 이하')
    if a.n < 1:
        ap.error('--n은 1 이상')
    a.policies_dir = os.path.expanduser(a.policies_dir)
    if a.schedule:
        a.schedule = os.path.abspath(os.path.expanduser(a.schedule))
        if not os.path.exists(a.schedule):
            ap.error(f'순서표가 없음: {a.schedule}')
    if not a.params_file:
        a.params_file = os.path.join(get_package_share_directory('dock_robot'), 'config', 'dock_robot.yaml')
    return a


def main(args=None):
    a = parse_args(args if args is not None else remove_ros_args(sys.argv)[1:])

    def to_quit(sig, _frame):
        if sig == signal.SIGHUP:     # 터미널이 없어졌으니 화면 출력이 정리를 막지 않게
            sys.stdout = sys.stderr = open(os.devnull, 'w')
        raise Quit(signal.Signals(sig).name)
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, to_quit)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    link = RobotLink()
    ex = SingleThreadedExecutor()
    ex.add_node(link)
    th = threading.Thread(target=ex.spin, daemon=True)
    th.start()
    runner = TrialRunner(a, link, LineIn())
    code = 0
    try:
        time.sleep(1.0)     # 노드·서비스 찾기
        if a.schedule:
            runner.run_schedule()
        else:
            runner.run_collect()
    except Quit as e:
        print(f'\n끝냄 ({e}).')
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        if isinstance(e.code, str):
            print(e.code)
    except Exception as e:  # noqa: BLE001  어떤 오류여도 로봇을 멈추고 끔
        print(f'\n오류: {type(e).__name__}: {e}')
        code = 1
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(s, signal.SIG_IGN)      # 정리 중에는 다시 끊기지 않게
        try:
            runner.cleanup()
        except Exception as e:  # noqa: BLE001
            try:
                print(f'정리 중 오류: {e}')
            except OSError:
                pass
            if runner.ctrl is not None and runner.ctrl.running():
                os.killpg(runner.ctrl.proc.pid, signal.SIGKILL)
        ex.shutdown()
        th.join(timeout=2.0)
        link.destroy_node()
        rclpy.try_shutdown()
    sys.exit(code)


if __name__ == '__main__':
    main()

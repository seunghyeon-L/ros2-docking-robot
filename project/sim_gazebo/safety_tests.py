"""Gazebo에서 정지·잠금·개입 동작을 하나씩 시험하고 합격/불합격을 낸다 (시뮬레이션).

gz_dock_test.launch.py controller:=fuzzy world:=backwall 가 떠 있을 때:
  python3 safety_tests.py --out ~/gz_results/run2/safety --data_dir <launch의 data_dir>
순서와 합격 기준은 각 함수 설명에 있음. detector_kill이 dock_detector를 죽이므로 그 뒤 시험(final_straight)은
정답 자세로 만든 /dock/state를 대신 보낸다. 다시 하려면 launch를 새로 띄울 것.
결과: <out>/safety_results.json, <out>/<시험>.npz (auto, teleop, cmd(/cmd_vel), motor(워치독 뒤): t,v,w / gt: t,x,y,yaw / events)
"""
import argparse
import csv
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
import rclpy
from ament_index_python.packages import get_package_prefix
from geometry_msgs.msg import Twist
from rcl_interfaces.msg import Parameter as ParamMsg
from rcl_interfaces.msg import ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from std_msgs.msg import Bool, Float32MultiArray
from std_srvs.srv import SetBool, Trigger

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gz_geom as G  # noqa: E402
from dock_robot.fuzzy import dock_errors  # noqa: E402
from run_episodes import Runner  # noqa: E402

ZERO = 1e-6


class Tester(Runner):
    def __init__(self):
        super().__init__()
        self.tr = None
        for key, topic in (('auto', 'cmd_vel_auto'), ('teleop', 'cmd_vel_teleop'), ('motor', 'cmd_vel_motor')):
            self.create_subscription(Twist, topic, lambda m, k=key: self._trace(k, m), 50)
        self.pub_tel = self.create_publisher(Twist, 'cmd_vel_teleop', 10)
        self.pub_lock = self.create_publisher(Bool, 'dock_stop', 10)
        self.pub_state = None
        self.cli_en = self.create_client(SetBool, '/dock/enable')
        self.cli_mute = self.create_client(SetParameters, '/sim_esp32/set_parameters')

    def _trace(self, key, m):
        if self.tr is not None:
            self.tr[key].append((self.now(), m.linear.x, m.angular.z))

    def _on_cmd(self, m):
        super()._on_cmd(m)
        self._trace('cmd', m)

    def _on_gt(self, m):
        super()._on_gt(m)
        if self.tr is not None:
            self.tr['gt'].append(self.gt)

    # ---- 시험 준비·도구 ----
    def begin(self, start):
        """출발점에 놓고 기록 시작. 컨트롤러는 꺼진 상태."""
        self.tr = None
        self.enable(False)
        self.spin_for(1.5)
        x, y, h = G.TEST_STARTS[start]
        if not self.teleport(x, y, G.start_yaw(h)):
            raise RuntimeError('로봇을 못 옮김')
        self.spin_for(4.0)
        self.tr = dict(auto=[], teleop=[], cmd=[], motor=[], gt=[])
        self.ev = {}

    def mark(self, name):
        self.ev[name] = self.now()
        return self.ev[name]

    def enable(self, on):
        req = SetBool.Request()
        req.data = on
        return self.call(self.cli_en, req)

    def mute(self, on):
        req = SetParameters.Request()
        req.parameters.append(ParamMsg(name='mute_contact', value=ParameterValue(
            type=ParameterType.PARAMETER_BOOL, bool_value=on)))
        self.call(self.cli_mute, req)

    def lock(self, on):
        for _ in range(3):                       # ros2 topic pub -t 3 와 같게
            self.pub_lock.publish(Bool(data=on))
            self.spin_for(0.05)

    def teleop(self, v, w, sec):
        """10Hz로 sec초 동안 사람 명령."""
        m = Twist()
        m.linear.x, m.angular.z = v, w
        t_end = self.now() + sec
        while self.now() < t_end:
            self.pub_tel.publish(m)
            t = self.now()
            self.spin_for(0.1)
            assert self.now() > t

    def arr(self, key):
        n = 4 if key == 'gt' else 3
        return np.array(self.tr[key], dtype=float).reshape(-1, n)

    def moved(self, t0, t1):
        """t0~t1 사이 (이동 거리 m, 방향 변화 도)."""
        g = self.arr('gt')
        g = g[(g[:, 0] >= t0) & (g[:, 0] <= t1)]
        yaw = np.unwrap(g[:, 3])
        return (float(np.hypot(g[:, 1] - g[0, 1], g[:, 2] - g[0, 2]).max()),
                float(np.degrees(np.abs(yaw - yaw[0]).max())))


def between(a, t0, t1):
    return a[(a[:, 0] >= t0) & (a[:, 0] < t1)]


def all_zero(a):
    return bool(len(a)) and bool(np.all(np.abs(a[:, 1:]) < ZERO))


def zero_hold(a, t0):
    """t0 뒤 0 명령이 이어진 시간과 개수, 그 뒤 메시지 수. (0이 아닌 게 섞이면 길이 음수)"""
    after = a[a[:, 0] > t0 + 0.02]
    z = np.all(np.abs(after[:, 1:]) < ZERO, axis=1)
    if not len(after) or not z.all():
        return -1.0, int(z.sum())
    return float(after[-1, 0] - t0), len(after)


def t_enable_false(n):
    """달리는 중 /dock/enable false -> /cmd_vel에 0이 1초(±0.2) 이어지고 그 뒤 2초 넘게 조용, 로봇 정지."""
    n.begin('S2'); n.enable(True); n.spin_for(3.0)
    v_before = abs(n.arr('cmd')[-1, 1])
    t = n.mark('enable_false'); n.enable(False); n.spin_for(4.0)
    hold, cnt = zero_hold(n.arr('cmd'), t)
    d, yaw = n.moved(t + 0.5, t + 4.0)
    ok = v_before > 0.02 and 0.8 <= hold <= 1.2 and cnt >= 12 and d < 0.002 and yaw < 0.5
    return ok, (f'끄기 전 v={v_before:.3f}m/s. 끈 뒤 /cmd_vel 0이 {hold:.2f}초({cnt}번) 이어지고 {4.0 - hold:.1f}초 조용. '
                f'0.5초 뒤부터 이동 {d * 1000:.1f}mm, 회전 {yaw:.2f}도')


def t_dock_stop(n):
    """/dock_stop true -> 자동·사람 명령 모두 /cmd_vel에 안 나감(워치독이 세움), false -> 자동이 이어짐."""
    n.begin('S1'); n.enable(True); n.spin_for(2.5)
    t = n.mark('lock'); n.lock(True); n.spin_for(0.8)
    t_tel = n.mark('teleop_start'); n.teleop(0.05, 0.3, 1.5)
    n.mark('teleop_end'); n.spin_for(1.0)
    t_un = n.mark('unlock'); n.lock(False); n.spin_for(2.5)
    leaked = len(between(n.arr('cmd'), t + 0.2, t_un))
    n_auto, n_tel = len(between(n.arr('auto'), t + 0.2, t_un)), len(between(n.arr('teleop'), t + 0.2, t_un))
    d, yaw = n.moved(t + 0.6, t_un)
    back = between(n.arr('cmd'), t_un, t_un + 2.5)
    nz = back[np.abs(back[:, 1]) > 0.01]
    d_after, _ = n.moved(t_un, t_un + 2.5)
    ok = (leaked == 0 and n_auto > 30 and n_tel >= 10 and d < 0.002 and yaw < 0.5 and len(nz) > 0
          and nz[0, 0] - t_un < 0.5 and d_after > 0.03)
    n.enable(False); n.spin_for(1.5)
    return ok, (f'잠긴 {t_un - t:.1f}초 동안 자동 {n_auto}번·사람 {n_tel}번 보냈지만 /cmd_vel {leaked}번. 로봇 이동 '
                f'{d * 1000:.1f}mm. 풀고 {nz[0, 0] - t_un if len(nz) else float("nan"):.2f}초 뒤 자동 명령이 나가 '
                f'2.5초에 {d_after * 100:.1f}cm 감')


def t_teleop(n, data_dir):
    """에피소드 중 사람 명령 2초 -> 그동안 /cmd_vel은 사람 값만, 마지막 사람 명령 뒤 약 0.5초에 자동으로 복귀.
    기록기: 개입 1번, 개입 줄의 cmd = 사람 명령."""
    tv, tw = 0.05, 0.2
    n.begin('S1'); n.set_recorder(condition='clean', start_pose='SAFETY_teleop')
    if not n.call(n.cli['start'], Trigger.Request()).success:
        return False, '/episode/start 실패'
    n.spin_for(2.5)
    t = n.mark('teleop_start'); n.teleop(tv, tw, 2.0)
    t_last = n.arr('teleop')[-1, 0]; n.ev['teleop_last'] = t_last
    n.spin_for(2.0)
    cmd = n.arr('cmd')
    during = between(cmd, t + 0.1, t_last + 0.4)
    only_tel = bool(len(during)) and bool(np.allclose(during[:, 1:], [tv, tw], atol=1e-6))
    after = cmd[cmd[:, 0] > t_last + 0.05]
    other = after[~np.all(np.isclose(after[:, 1:], [tv, tw], atol=1e-6), axis=1)]
    t_back = other[0, 0] - t_last if len(other) else math.nan
    n_auto = len(between(n.arr('auto'), t, t_last))
    w0 = time.monotonic()                       # 자동이 이어받아 접점까지 가는지
    while not n.contact_msg and time.monotonic() - w0 < 30:
        n.spin_for(0.2)
    n.mark('contact'); n.spin_for(2.0)
    rec = last_row(data_dir)
    z = np.load(os.path.join(data_dir, 'episodes', rec['file']))
    iv = z['intervention']
    cmd_ok = bool(iv.any()) and bool(np.allclose(z['cmd'][iv], [tv, tw], atol=1e-5))
    ok = (only_tel and 0.4 <= t_back <= 0.65 and n_auto > 20 and rec['interventions'] == '1' and cmd_ok
          and rec['result'] == 'contact')
    return ok, (f'사람 명령 2초 동안 /cmd_vel {len(during)}번 모두 사람 값={only_tel}(그동안 자동도 {n_auto}번 보냄). '
                f'마지막 사람 명령 {t_back:.2f}초 뒤 자동 복귀 → result={rec["result"]}. 기록기: 개입 {rec["interventions"]}번, '
                f'{rec["intervention_steps"]}칸, 개입 줄 cmd=사람 명령 {cmd_ok}')


def t_contact(n, data_dir):
    """접점이 닿으면 -> 0 명령 1초 뒤 조용, 로봇 정지, 기록기 result=contact, success_manual 빈칸."""
    n.begin('S1'); n.set_recorder(condition='clean', start_pose='SAFETY_contact')
    if not n.call(n.cli['start'], Trigger.Request()).success:
        return False, '/episode/start 실패'
    w0 = time.monotonic()
    while not n.contact_msg and time.monotonic() - w0 < 35:
        n.spin_for(0.02)
    if not n.contact_msg:
        return False, '접점이 안 닿음'
    t = n.mark('contact'); n.spin_for(4.0)
    cmd = n.arr('cmd')
    nz = cmd[np.abs(cmd[:, 1:]).max(axis=1) > ZERO]
    t_stop = nz[-1, 0] - t                       # 마지막 0이 아닌 명령 (3번 연속 확인 때문에 조금 늦음)
    hold, cnt = zero_hold(cmd, nz[-1, 0])
    d, yaw = n.moved(t, t + 4.0)
    rec = last_row(data_dir)
    ok = (t_stop < 0.15 and 0.8 <= hold <= 1.25 and d < 0.01 and yaw < 1.0
          and rec['result'] == 'contact' and rec['success_manual'] == '')
    return ok, (f'접점 뒤 {max(0.0, t_stop):.2f}초 안에 0 명령으로 바뀌고 0이 {hold:.2f}초({cnt}번), 그 뒤 조용. 접점 뒤 이동 '
                f'{d * 1000:.1f}mm, 회전 {yaw:.2f}도. 기록기 result={rec["result"]}, success_manual={rec["success_manual"]!r}')


def t_no_contact(n):
    """접점 회로 고장(/dock_contact 늘 false)인 채 충전대까지 감, 인식은 살아 있음 -> 스스로 멈추고 돌지 않아야 함."""
    n.mute(True)
    n.begin('S1'); t0 = n.mark('enable'); n.enable(True)
    touch = None
    while n.now() - t0 < 35:
        n.spin_for(0.1)
        if touch is None and G.plate_contact(*n.gt[1:]):
            touch = n.mark('touch')
        if touch is not None and n.now() - touch > 12:
            break
    if touch is None:
        n.mute(False)
        return False, '충전대에 못 감'
    cmd = n.arr('cmd')
    nz = cmd[np.abs(cmd[:, 1:]).max(axis=1) > ZERO]
    t_stop = nz[-1, 0] - touch
    stopped = t_stop < 11.0
    if stopped:
        n.ev['stop'] = nz[-1, 0]
    _, yaw = n.moved(touch, n.now())
    wmax = float(np.abs(between(cmd, touch, n.now())[:, 2]).max())
    vmax = float(between(cmd, touch, n.now())[:, 1].max())
    n.enable(False); n.spin_for(1.5); n.mute(False)
    return stopped and yaw < 5.0, (
        f'판에 닿은 뒤 {"%.1f초에 스스로 정지" % t_stop if stopped else "12초 동안 계속 밂(스스로 안 멈춤)"}. '
        f'닿은 뒤 방향 변화 {yaw:.1f}도, 명령 최대 v={vmax:.3f}m/s |w|={wmax:.2f}rad/s')


def t_detector_kill(n):
    """달리는 중 dock_detector를 죽임 -> 0.5초 뒤부터 v=w=0만 나가고 로봇이 멈추며 돌지 않음."""
    n.begin('S2'); n.enable(True); n.spin_for(3.0)
    v_before = abs(n.arr('cmd')[-1, 1])
    t = n.mark('kill')
    # 이 터미널이 쓰는 작업공간의 인식 노드만 (다른 작업공간의 노드는 건드리지 않음)
    subprocess.run(['pkill', '-9', '-f', get_package_prefix('dock_robot') + '/lib/dock_robot/dock_detector'], check=True)
    n.spin_for(10.0)
    cmd = n.arr('cmd')
    nz = cmd[np.abs(cmd[:, 1:]).max(axis=1) > ZERO]
    t_stop = nz[-1, 0] - t
    after = between(cmd, t + 0.8, t + 10)
    d_blind, _ = n.moved(t, t + 1.0)
    d, yaw = n.moved(t + 1.0, t + 10.0)
    ok = v_before > 0.02 and t_stop < 0.75 and all_zero(after) and d < 0.002 and yaw < 0.5
    n.enable(False); n.spin_for(1.5)
    return ok, (f'죽이기 전 v={v_before:.3f}m/s. {t_stop:.2f}초 뒤부터 0만 나감({len(after)}번, 9초). 그 사이 {d_blind * 100:.1f}cm 더 감. '
                f'정지 뒤 9초 동안 이동 {d * 1000:.1f}mm, 회전 {yaw:.2f}도')


def t_final_straight(n):
    """접점도 없고 d<0.10m에서 충전대가 안 보임(정답으로 만든 /dock/state, dock_detector는 죽은 상태)
    -> 0.04m/s 직진 최대 3초(final_approach_sec) -> 정지, 찾기 회전 없음."""
    n.mute(True)
    n.pub_state = n.pub_state or n.create_publisher(Float32MultiArray, 'dock/state', 10)

    def feed(sec, hide):
        t_end = n.now() + sec
        while n.now() < t_end:
            _, x, y, yaw = n.gt
            c, s = math.cos(yaw), math.sin(yaw)
            px, py, ax = -c * x - s * y, s * x - c * y, G.wrap(-yaw)     # 로봇 좌표의 판 가운데와 충전대 축
            d, a, phi = dock_errors(px, py, ax, G.CONTACT_X)
            lost = hide and d < 0.09
            nan = math.nan
            vals = [0.0] + [nan] * 7 if lost else [1.0, d, a, phi, px, py, math.degrees(ax), 30.0]
            if lost and 'lost' not in n.ev:
                n.mark('lost')
            n.pub_state.publish(Float32MultiArray(data=[float(v) for v in vals]))
            n.spin_for(0.1)
    n.begin('S1'); feed(0.5, False); n.enable(True)
    t0 = n.now()
    while 'lost' not in n.ev and n.now() - t0 < 25:
        feed(0.5, True)
    if 'lost' not in n.ev:
        n.mute(False)
        return False, '충전대 가까이 못 감'
    feed(10.0, True)
    t = n.ev['lost']
    cmd = n.arr('cmd')
    fin = between(cmd, t + 0.15, t + 10)
    nz = fin[np.abs(fin[:, 1:]).max(axis=1) > ZERO]
    straight = bool(len(nz)) and bool(np.allclose(nz[:, 1], 0.04, atol=1e-3)) and bool(np.all(np.abs(nz[:, 2]) < ZERO))
    t_stop = nz[-1, 0] - t if len(nz) else math.nan
    n.ev['stop'] = t + t_stop
    _, yaw = n.moved(t, t + 10)
    ok = straight and t_stop <= 3.3 and all_zero(between(cmd, t + t_stop + 0.1, t + 10)) and yaw < 3.0
    n.enable(False); n.spin_for(1.5); n.mute(False)
    return ok, (f'놓친 뒤 0.04m/s 직진만 나감={straight}, {t_stop:.2f}초에 정지, 그 뒤 {10 - t_stop:.0f}초 동안 0만. '
                f'방향 변화 {yaw:.1f}도(찾기 회전 없음)')


def last_row(data_dir):
    with open(os.path.join(data_dir, 'episodes.csv'), encoding='utf-8') as fh:
        return list(csv.DictReader(fh))[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--data_dir', required=True)
    ap.add_argument('--only', default='', help='쉼표로 고른 시험만 (예: no_contact,contact)')
    a = ap.parse_args()
    out, data = os.path.expanduser(a.out), os.path.expanduser(a.data_dir)
    os.makedirs(out, exist_ok=True)
    rclpy.init()
    n = Tester()
    w0 = time.monotonic()
    while (n.gt is None or n.now() <= 0.0) and time.monotonic() - w0 < 60:
        rclpy.spin_once(n, timeout_sec=0.1)
    if n.gt is None:
        raise SystemExit('/ground_truth/odom 안 옴 (launch 확인)')
    for c in (n.cli_en, n.cli_mute, n.cli_param):
        if not c.wait_for_service(timeout_sec=30.0):
            raise SystemExit(f'서비스 없음: {c.srv_name}')
    n.spin_for(2.0)
    results = []
    for name, fn in (('enable_false', t_enable_false), ('dock_stop', t_dock_stop),
                     ('teleop', lambda k: t_teleop(k, data)), ('contact', lambda k: t_contact(k, data)),
                     ('no_contact', t_no_contact), ('detector_kill', t_detector_kill),
                     ('final_straight', t_final_straight)):
        if a.only and name not in a.only.split(','):
            continue
        ok, text = fn(n)
        results.append(dict(test=name, passed=bool(ok), evidence=text))
        np.savez_compressed(os.path.join(out, f'{name}.npz'), **{k: n.arr(k) for k in n.tr},
                            events=np.array(json.dumps(n.ev)))
        print(f'[{"합격" if ok else "불합격"}] {name}: {text}', flush=True)
        with open(os.path.join(out, 'safety_results.json'), 'w', encoding='utf-8') as fh:
            json.dump(results, fh, ensure_ascii=False, indent=1)
    n.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()

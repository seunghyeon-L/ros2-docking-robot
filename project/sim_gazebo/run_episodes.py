"""Gazebo 에피소드 실행기: gz_dock_test.launch.py가 떠 있을 때, 출발점마다 로봇을 옮기고 /episode/start로 한 번씩 돌린다.

python3 run_episodes.py --label fuzzy --world backwall --starts S1,S2,S3,S4,S5,S6 --repeat 3 --out ~/gz_results/run2/backwall

한 에피소드:
 1) /cmd_vel 0 -> gz set_pose로 출발점에 놓음(x,y: 접점판 가운데 -> 바퀴축 가운데, heading 0 = 충전대 축과 나란히 충전대를 봄)
 2) 기록기 파라미터(condition=clean/clutter, start_pose)만 바꿈. controller 이름은 launch가 정한 값 그대로 두고 label과 같은지 확인
    -> settle초 기다림(인식기가 옛 자리를 잊도록, hold_sec 3초보다 길게)
 3) /episode/start (기록기가 /dock/enable true를 부름) -> 끝날 때까지 정답 자세·/dock/state·/cmd_vel 기록
 끝: 접점 3번 연속(/dock_contact, sim_esp32.py) -> 기록기가 result=contact로 끝냄 /
     6초 동안 거의 안 움직임(stuck, 사람이 보고 실패 처리하는 것 흉내) -> /episode/fail / 기록기의 max_episode_sec(30초) 지남.
판정(정답 자세, 실험_절차.md 기준): 접점이 닿을 때 옆 어긋남 <= 2cm, 방향 오차 <= 10도이고, 그 전에 날개·물건에 닿지 않았으면 성공.
  접점이 성공이 아니므로 기록기는 success_manual을 빈칸으로 둠. rec_ok = 기록기 CSV 줄이 기대와 같은가(check_recorder).
결과: <out>/results.csv, <out>/ep_<번호>_<label>_<world>_<출발점>.npz (gt: t, x, y, yaw / state: /dock/state / cmd: /cmd_vel)
"""
import argparse
import csv
import json
import math
import os
import sys
import time

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import Parameter as ParamMsg
from rcl_interfaces.msg import ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Bool, Float32MultiArray
from std_srvs.srv import Trigger

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gz_geom as G  # noqa: E402

from gz.msgs10.boolean_pb2 import Boolean  # noqa: E402
from gz.msgs10.pose_pb2 import Pose  # noqa: E402
from gz.transport13 import Node as GzNode  # noqa: E402


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class Runner(Node):
    def __init__(self):
        super().__init__('gz_episode_runner', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.gt = None
        self.log = None
        self.contact_msg = False
        self.create_subscription(Odometry, 'ground_truth/odom', self._on_gt, 50)
        self.create_subscription(Float32MultiArray, 'dock/state', self._on_state, 10)
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd, 50)
        self.create_subscription(Bool, 'dock_contact', self._on_contact, qos_profile_sensor_data)
        self.pub_cmd = self.create_publisher(Twist, 'cmd_vel', 10)
        self.cli = {k: self.create_client(Trigger, f'/episode/{k}') for k in ('start', 'fail', 'abort')}
        self.cli_param = self.create_client(SetParameters, '/episode_recorder/set_parameters')
        self.gz = GzNode()

    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_gt(self, m):
        p = m.pose.pose
        t = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        self.gt = (t, p.position.x, p.position.y, yaw_of(p.orientation))
        if self.log is not None:
            self.log['gt'].append(self.gt)

    def _on_state(self, m):
        if self.log is not None:
            d = list(m.data) + [math.nan] * (8 - len(m.data))
            self.log['state'].append([self.now()] + d[:8])

    def _on_cmd(self, m):
        if self.log is not None:
            self.log['cmd'].append((self.now(), m.linear.x, m.angular.z))

    def _on_contact(self, m):
        self.contact_msg = bool(m.data)

    # ---- 도구 ----
    def spin_for(self, sim_sec, wall_max=None):
        t0, w0 = self.now(), time.monotonic()
        wall_max = wall_max if wall_max is not None else sim_sec * 5 + 5
        while self.now() - t0 < sim_sec and time.monotonic() - w0 < wall_max:
            rclpy.spin_once(self, timeout_sec=0.02)

    def call(self, cli, req, timeout=5.0):
        if not cli.wait_for_service(timeout_sec=timeout):
            raise RuntimeError(f'서비스 없음: {cli.srv_name}')
        fut = cli.call_async(req)
        w0 = time.monotonic()
        while not fut.done() and time.monotonic() - w0 < timeout:
            rclpy.spin_once(self, timeout_sec=0.02)
        if not fut.done():
            raise RuntimeError(f'서비스 응답 없음: {cli.srv_name}')
        return fut.result()

    def set_recorder(self, **kv):
        req = SetParameters.Request()
        for k, v in kv.items():
            pm = ParamMsg()
            pm.name = k
            pm.value = ParameterValue(type=ParameterType.PARAMETER_STRING, string_value=str(v))
            req.parameters.append(pm)
        res = self.call(self.cli_param, req)
        bad = [r.reason for r in res.results if not r.successful]
        if bad:
            raise RuntimeError(f'기록기 파라미터 실패: {bad}')

    def teleport(self, x, y, yaw):
        for _ in range(3):
            self.pub_cmd.publish(Twist())
            rclpy.spin_once(self, timeout_sec=0.02)
        req = Pose()
        req.name = 'dockbot'
        req.position.x, req.position.y, req.position.z = x, y, G.WHEEL_R + 0.002
        req.orientation.z, req.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        ok, rep = self.gz.request('/world/dock_world/set_pose', req, Pose, Boolean, 2000)
        return ok and rep.data


CONTACT_N = 3          # 기록기·컨트롤러의 contact_debounce와 같게


def recorder_rows(args):
    path = os.path.join(os.path.expanduser(args.data_dir), 'episodes.csv')
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def check_recorder(rec, args, start_id, end):
    """기록기가 CSV에 쓴 줄이 실물 실험에서 기대하는 모양인지. 문제 목록(없으면 빈 문자열)."""
    want = dict(controller=args.label, condition=args.condition, start_pose=start_id)
    want.update({'contact': dict(result='contact', contact='1', success_manual=''),
                 'stuck': dict(result='fail', contact='0', success_manual='0'),
                 'timeout': dict(result='timeout', contact='0', success_manual='0')}.get(end, {}))
    return '; '.join(f'{k}={rec.get(k)!r}(기대 {v!r})' for k, v in want.items() if rec.get(k) != v)


def check_alive(n):
    """시험 중 노드가 하나라도 죽었으면(밖에서 종료된 경우 포함) 그 에피소드를 정책 실패로 세지 않게 예외."""
    names = set(n.get_node_names())
    need = {'twist_mux', 'dock_detector', 'episode_recorder', 'odom_to_tf', 'sim_esp32', 'gz_bridge'}
    dead = sorted(need - names)
    if not names & {'fuzzy_dock', 'policy_node'}:
        dead.append('fuzzy_dock/policy_node')
    if dead:
        raise RuntimeError(f'노드가 없음: {dead} -> 이 에피소드는 버림')


def run_episode(n, args, start_id, ep_no):
    x0, y0, h0 = G.TEST_STARTS[start_id]
    yaw0 = G.start_yaw(h0)
    for attempt in range(3):
        ok = n.teleport(x0, y0, yaw0)
        n.spin_for(1.0)
        gt = n.gt
        if ok and gt and math.hypot(gt[1] - x0, gt[2] - y0) < 0.01 and abs(G.wrap(gt[3] - yaw0)) < 0.02:
            break
        n.get_logger().warn(f'옮기기 확인 실패({attempt}): ok={ok} gt={gt}')
    else:
        raise RuntimeError('로봇을 출발점에 못 놓음')
    n.set_recorder(condition=args.condition, start_pose=start_id)
    n.spin_for(args.settle)
    if n.contact_msg:
        raise RuntimeError('출발 전 /dock_contact가 true')

    n_rec = len(recorder_rows(args))
    n.log = dict(gt=[], state=[], cmd=[])
    w0 = time.monotonic()
    res = n.call(n.cli['start'], Trigger.Request())
    if not res.success:
        raise RuntimeError(f'/episode/start 실패: {res.message}')
    t0 = n.now()
    first_contact = first_wing = first_obj = None
    n_contact = 0
    objects = G.CLUTTER_WALL if args.world == 'backwall_clutter' else G.CLUTTER if args.world == 'clutter' else ()
    end_reason = None
    t_end_wait = None
    k = 0
    while True:
        rclpy.spin_once(n, timeout_sec=0.01)
        gts = n.log['gt']
        while k < len(gts):
            t, x, y, yaw = gts[k]
            k += 1
            if t < t0:
                continue
            n_contact = n_contact + 1 if G.plate_contact(x, y, yaw) else 0
            if first_contact is None and n_contact >= CONTACT_N:
                tx, ty, head, _ = G.tip_state(x, y, yaw)
                first_contact = dict(t=t - t0, lat=ty, head=head, x=x, y=y, yaw=yaw)
            if first_wing is None and first_contact is None and G.wing_gap(x, y, yaw) <= G.TOUCH_TOL:
                first_wing = dict(t=t - t0, x=x, y=y, yaw=yaw)
            if first_obj is None and first_contact is None and G.object_gap(objects, x, y, yaw) <= G.TOUCH_TOL:
                first_obj = t - t0
        now = n.now()
        el = now - t0
        if first_contact is not None and t_end_wait is None:
            t_end_wait = now          # 기록기가 result=contact로 끝냄, 컨트롤러는 0 명령을 1초 더 보내고 조용해짐
        if t_end_wait is not None and now - t_end_wait > 2.0:
            end_reason = 'contact'
            break
        if first_contact is None and el > 6.0:
            win = [g for g in gts if g[0] >= now - 6.0]
            if len(win) > 10:
                xs, ys, yws = (np.array([g[i] for g in win]) for i in (1, 2, 3))
                span = math.hypot(xs.max() - xs.min(), ys.max() - ys.min())
                dyaw = np.abs(np.unwrap(yws) - yws[0]).max()
                if span < 0.01 and dyaw < math.radians(3):
                    end_reason = 'stuck'
                    n.call(n.cli['fail'], Trigger.Request())
                    break
        if el > args.max_sec + 1.0:
            end_reason = 'timeout'
            r = n.call(n.cli['fail'], Trigger.Request())   # 보통 기록기가 이미 끝냄(응답 false)
            if r.success:
                n.get_logger().warn('기록기가 시간 초과로 안 끝내서 fail을 부름')
            break
        if time.monotonic() - w0 > args.max_sec * 6 + 30:
            end_reason = 'wall_timeout'
            n.call(n.cli['fail'], Trigger.Request())
            break
    wall = time.monotonic() - w0
    sim = n.now() - t0
    log = n.log
    n.log = None
    for _ in range(3):
        n.pub_cmd.publish(Twist())

    check_alive(n)
    # 기록기 결과: 새 줄이 생길 때까지 기다림 (npz 저장이 느리면 몇 초 걸림. 12/12에 3.3초를 봄)
    w1 = time.monotonic()
    while len(recorder_rows(args)) <= n_rec and time.monotonic() - w1 < 15:
        n.spin_for(0.2)
    rows = recorder_rows(args)
    rec = rows[-1] if len(rows) > n_rec else {}

    gt = np.array([g for g in log['gt'] if g[0] >= t0], dtype=np.float64).reshape(-1, 4)
    if first_contact is not None:
        if first_obj is not None:
            verdict = 'fail_object'
        elif first_wing is not None:
            verdict = 'fail_wing_then_contact'
        elif G.success(first_contact['lat'], first_contact['head']):
            verdict = 'success'
        else:
            verdict = 'fail_misaligned'
    else:
        verdict = 'fail_object' if first_obj is not None else 'fail_wing' if first_wing is not None else f'fail_{end_reason}'
    fx, fy, fyaw = (gt[-1, 1], gt[-1, 2], gt[-1, 3]) if len(gt) else (math.nan,) * 3
    ftx, fty, fhead, _ = G.tip_state(fx, fy, fyaw)
    row = dict(
        ep=ep_no, label=args.label, world=args.world, condition=args.condition, start=start_id, verdict=verdict,
        end=end_reason, rec_result=rec.get('result', ''), rec_success_manual=rec.get('success_manual', ''),
        rec_ttd=rec.get('time_to_dock', ''), rec_problem=check_recorder(rec, args, start_id, end_reason),
        t_contact=f"{first_contact['t']:.2f}" if first_contact else '',
        lat_cm=f"{first_contact['lat'] * 100:+.2f}" if first_contact else '',
        head_deg=f"{first_contact['head']:+.1f}" if first_contact else '',
        t_wing=f"{first_wing['t']:.2f}" if first_wing else '',
        final_tip_x_cm=f'{ftx * 100:.1f}', final_lat_cm=f'{fty * 100:+.1f}', final_head_deg=f'{fhead:+.1f}',
        sim_s=f'{sim:.1f}', wall_s=f'{wall:.1f}', rtf=f'{sim / wall:.2f}' if wall > 0 else '',
        rec_mode=rec.get('mode', ''), rec_file=rec.get('file', ''))
    name = f'ep_{ep_no:03d}_{args.label}_{args.world}_{start_id}.npz'
    np.savez_compressed(
        os.path.join(args.out, name), gt=gt,
        state=np.array(log['state'], dtype=np.float64).reshape(-1, 9),
        cmd=np.array(log['cmd'], dtype=np.float64).reshape(-1, 3), t0=t0,
        start=np.array([x0, y0, yaw0]), info=np.array(json.dumps(row, ensure_ascii=False)))
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--label', required=True, help='기록 이름 (fuzzy, policy_A, policy_C)')
    ap.add_argument('--world', default='backwall', help='launch의 world와 같게')
    ap.add_argument('--starts', default='S1,S2,S3,S4,S5,S6')
    ap.add_argument('--repeat', type=int, default=1)
    ap.add_argument('--out', required=True)
    ap.add_argument('--data_dir', default='~/gz_data', help='기록기 data_dir (launch와 같게)')
    ap.add_argument('--settle', type=float, default=4.0)
    ap.add_argument('--max_sec', type=float, default=30.0, help='기록기 max_episode_sec (launch와 같게)')
    args = ap.parse_args()
    args.out = os.path.expanduser(args.out)
    args.condition = 'clutter' if 'clutter' in args.world else 'clean'      # 기록기 CSV·npz의 condition 값
    os.makedirs(args.out, exist_ok=True)

    rclpy.init()
    n = Runner()
    w0 = time.monotonic()
    while (n.gt is None or n.now() <= 0.0) and time.monotonic() - w0 < 60:
        rclpy.spin_once(n, timeout_sec=0.1)
    if n.gt is None:
        raise SystemExit('/ground_truth/odom 안 옴 (launch 확인)')
    for c in list(n.cli.values()) + [n.cli_param]:
        if not c.wait_for_service(timeout_sec=30.0):
            raise SystemExit(f'서비스 없음: {c.srv_name}')
    n.spin_for(2.0)

    out_csv = os.path.join(args.out, 'results.csv')
    starts = [s.strip() for s in args.starts.split(',') if s.strip()]
    ep, done = 0, {}
    if os.path.exists(out_csv):                 # 중간에 끊긴 묶음을 다시 돌리면 이미 끝난 (출발점, 반복)은 건너뜀
        with open(out_csv, encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                ep = max(ep, int(r['ep']))
                if r['label'] == args.label:
                    done[r['start']] = done.get(r['start'], 0) + 1
    for rep in range(args.repeat):
        for s in starts:
            if done.get(s, 0) > rep:
                continue
            ep += 1
            row = run_episode(n, args, s, ep)
            new = not os.path.exists(out_csv)
            with open(out_csv, 'a', newline='', encoding='utf-8') as fh:
                w = csv.DictWriter(fh, fieldnames=list(row.keys()))
                if new:
                    w.writeheader()
                w.writerow(row)
            print(f"[{row['label']}/{row['world']}/{s}] {row['verdict']} (기록기 {row['rec_result']}"
                  f"{', 문제: ' + row['rec_problem'] if row['rec_problem'] else ''}) "
                  f"접점 {row['t_contact'] or '-'}s 옆 {row['lat_cm'] or '-'}cm 방향 {row['head_deg'] or '-'}deg "
                  f"날개 {row['t_wing'] or '-'} | sim {row['sim_s']}s wall {row['wall_s']}s", flush=True)
    n.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()

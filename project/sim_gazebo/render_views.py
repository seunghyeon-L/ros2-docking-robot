"""Gazebo 카메라 화면 저장 (발표 그림용 원본 프레임, 글자 없음). WSL에서 gz 서버를 직접 띄우고, 로봇을 옮겨 가며 찍는다.

python3 render_views.py --world clutter --episode ~/gz_results/run1/clutter/ep_001_fuzzy_clutter_S6.npz --out DIR [--n 7]
- 위 카메라(/cam/top): 로봇 없는 배경 1장 + 기록된 정답 궤적에서 고른 n개 자세 + 마지막 자세 -> top_bg.png, top_00.png ...
- 비스듬한 카메라(/cam/persp): 중간 자세, 마지막(도킹) 자세 -> persp_mid.png, persp_end.png
합성(잔상 그림)과 글자는 plot_results.py가 함(Windows, 한글 글꼴).
"""
import argparse
import json
import math
import os
import subprocess
import sys
import threading
import time

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gz_geom as G  # noqa: E402
from gz.msgs10.boolean_pb2 import Boolean  # noqa: E402
from gz.msgs10.image_pb2 import Image  # noqa: E402
from gz.msgs10.pose_pb2 import Pose  # noqa: E402
from gz.transport13 import Node as GzNode  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WORLDS = {'clean': 'dock_world.sdf', 'clutter': 'dock_world_clutter.sdf',
          'backwall': 'dock_world_backwall.sdf', 'backwall_clutter': 'dock_world_backwall_clutter.sdf'}


class Cams:
    def __init__(self, node, topics):
        self.lock = threading.Lock()
        self.frames = {t: (0, None) for t in topics}
        for t in topics:
            node.subscribe(Image, t, lambda msg, t=t: self._cb(t, msg))

    def _cb(self, topic, msg):
        h, w, step = msg.height, msg.width, msg.step or msg.width * 3
        a = np.frombuffer(msg.data, dtype=np.uint8).reshape(h, step)[:, :w * 3].reshape(h, w, 3).copy()
        with self.lock:
            n, _ = self.frames[topic]
            self.frames[topic] = (n + 1, a)

    def count(self, topic):
        with self.lock:
            return self.frames[topic][0]

    def wait_new(self, topic, k=2, timeout=20.0):
        """지금부터 k번째 새 프레임 (옮긴 뒤 찍힌 것이 확실하도록)."""
        n0 = self.count(topic)
        t0 = time.monotonic()
        while self.count(topic) < n0 + k:
            if time.monotonic() - t0 > timeout:
                raise RuntimeError(f'카메라 프레임 안 옴: {topic}')
            time.sleep(0.05)
        with self.lock:
            return self.frames[topic][1]


def teleport(node, x, y, yaw):
    req = Pose()
    req.name = 'dockbot'
    req.position.x, req.position.y, req.position.z = x, y, G.WHEEL_R + 0.001
    req.orientation.z, req.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    ok, rep = node.request('/world/dock_world/set_pose', req, Pose, Boolean, 3000)
    if not (ok and rep.data):
        raise RuntimeError('set_pose 실패')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--world', default='clean', choices=list(WORLDS))
    ap.add_argument('--episode', required=True, help='run_episodes.py가 저장한 ep_*.npz')
    ap.add_argument('--out', required=True)
    ap.add_argument('--n', type=int, default=7, help='잔상으로 쓸 중간 자세 수')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    gt = np.load(os.path.expanduser(a.episode))['gt']          # (N,4) t, x, y, yaw
    idx = np.linspace(0, len(gt) - 1, a.n + 1).round().astype(int)

    gz = subprocess.Popen(['gz', 'sim', '-s', '-r', '--headless-rendering', os.path.join(HERE, WORLDS[a.world])],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        node = GzNode()
        cams = Cams(node, ['/cam/top', '/cam/persp'])
        t0 = time.monotonic()
        while cams.count('/cam/top') == 0 or cams.count('/cam/persp') == 0:
            if time.monotonic() - t0 > 60:
                raise RuntimeError('카메라가 안 켜짐 (headless 렌더링 확인)')
            time.sleep(0.2)
        teleport(node, 2.3, 1.6, 0.0)                         # 화면 밖
        plt.imsave(os.path.join(a.out, 'top_bg.png'), cams.wait_new('/cam/top'))
        for k, i in enumerate(idx):
            _, x, y, yaw = gt[i]
            teleport(node, x, y, yaw)
            plt.imsave(os.path.join(a.out, f'top_{k:02d}.png'), cams.wait_new('/cam/top'))
            if k == len(idx) // 2:          # 출발점(S6 등)은 비스듬한 카메라 화면 밖이라 중간 자세를 찍음
                plt.imsave(os.path.join(a.out, 'persp_mid.png'), cams.wait_new('/cam/persp', k=1))
            if k == len(idx) - 1:
                plt.imsave(os.path.join(a.out, 'persp_end.png'), cams.wait_new('/cam/persp', k=1))
            print(f'찍음 {k}: t={gt[i, 0] - gt[0, 0]:.1f}s x={x:.3f} y={y:.3f} yaw={math.degrees(yaw):.1f}', flush=True)
        np.savetxt(os.path.join(a.out, 'poses.txt'), gt[idx], header='t x y yaw (정답 자세, 찍은 순서)')
        info = json.loads(str(np.load(os.path.expanduser(a.episode))['info']))
        names = {'fuzzy': '퍼지', 'policy_C': '정책 C', 'policy_A': '정책 A'}
        conds = {'clean': '깨끗함', 'clutter': '어지러움', 'backwall': '뒤에 벽'}
        with open(os.path.join(a.out, 'info.json'), 'w', encoding='utf-8') as fh:
            json.dump(dict(episode=os.path.basename(a.episode), world=a.world, verdict=info['verdict'],
                           title=f"{names.get(info['label'], info['label'])}, {conds.get(a.world, a.world)}, "
                                 f"출발점 {info['start']}"), fh, ensure_ascii=False)
    finally:
        os.killpg(gz.pid, 9)


if __name__ == '__main__':
    main()

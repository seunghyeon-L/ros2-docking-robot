"""실물 개입 데이터 모으기(실험_절차.md 3장)의 **시뮬레이션 리허설**: 하루치 세션, 가짜 사람, 기록기.

모든 결과는 '가짜 사람이 조종한 시뮬레이션'이다. 실제 사람·로봇의 결과가 아니다.

Session: 하루 동안 바뀌지 않는 것 = 방(뒷벽 틈 10cm 이하, 옆벽·앞벽 1.5m 이상), 어지러움 물건 2~3개의 자리, 로봇의 성질
  (모터 지연, 바퀴 미끄러짐, 라이다 장착 각도), 조종하는 사람. 매번 바뀌는 것 = 손으로 놓는 오차, 센서·바퀴 잡음.
Human: teleop_twist_keyboard(speed 0.1, turn 0.5)로 조종. 눈으로 본 위치에 치우침과 잡음, 반응 지연 0.3~0.6초.
  키를 누르면 글자 1개가 나가고, 반복 지연(0.25~0.5초) 뒤부터 이어짐. 글자가 0.2초 끊기면 ESP32 워치독이 멈추고,
  0.5초 끊기면 twist_mux가 정책으로 넘어감.
기록: episode_recorder 와 같음. 개입 줄 = 최근 0.5초 안에 사람 명령, cmd = 마지막 사람 명령, 나머지 줄 = 실제로 나간 명령.
정책과 기록의 스캔은 실제처럼 원래 빔 500개를 180칸(칸마다 최솟값)으로 묶은 것.
"""
import math
from collections import deque

import numpy as np

import dock_config as C
import sim2d as S
from datafmt import bin_scan
from rosdet import RAW_ANGLES, RawLidar

# project/experiments/make_schedule.py 와 같은 출발점 (x, y [m], heading [도, + 왼쪽, 0 = 충전대 축과 나란히 충전대 쪽])
TRAIN_STARTS = {"T1": (0.70, 0.10, 10), "T2": (0.70, -0.10, -10), "T3": (0.90, 0.0, 25), "T4": (0.90, 0.0, -25),
                "T5": (1.10, -0.20, 15)}
TEST_STARTS = {"S1": (0.80, 0.0, 0), "S2": (0.80, 0.15, 0), "S3": (0.80, -0.15, 0), "S4": (0.60, 0.0, 20),
               "S5": (0.60, 0.0, -20), "S6": (1.00, 0.20, -15)}
# 설정을 고를 때만 쓰는 출발점 (T, S와 겹치지 않음)
VAL_STARTS = {"V1": (0.75, 0.05, -8), "V2": (0.85, -0.08, 12), "V3": (0.95, 0.12, -20), "V4": (0.65, -0.06, 5),
              "V5": (1.05, -0.13, 0), "V6": (0.70, 0.16, 8)}
PLACE_XY, PLACE_DEG = 0.007, 1.5   # 손으로 놓는 오차 표준편차 (가정)
WATCHDOG, MUX, SENT_TIMEOUT = 0.2, 0.5, 0.3
EPS = 1e-6


class Session:
    def __init__(self, seed):
        self.seed = seed
        rng = np.random.default_rng([seed, 77])
        self.gap = rng.uniform(0.005, 0.10)
        self.room = (-self.gap, rng.uniform(1.8, 4.0), -rng.uniform(1.5, 3.0), rng.uniform(1.5, 3.0))
        self.robot = dict(tau=rng.uniform(0.06, 0.15), delay_sub=int(rng.integers(0, 4)),
                          gain_l=rng.uniform(0.92, 1.0), gain_r=rng.uniform(0.92, 1.0), slip_sigma=0.03,
                          lidar_yaw=math.radians(rng.uniform(-1.0, 1.0)))
        self.obst = self._place(rng, int(rng.integers(2, 4)))

    def _place(self, rng, n):
        """충전대 옆 10~40cm에 물건 n개 (상자, 페트병, 의자 다리). 모든 출발점의 접근 길은 열어 둠."""
        starts = [*TRAIN_STARTS.values(), *TEST_STARTS.values(), *VAL_STARTS.values()]
        lanes = [((x, y), (C.CONTACT_X + 0.01, 0.0)) for x, y, _ in starts] + [((0.08, 0.0), (0.7, 0.0))]
        out = []
        for _ in range(n):
            for _try in range(400):
                kind = str(rng.choice(["box", "bottle", "chair"], p=[0.5, 0.3, 0.2]))
                cx = rng.uniform(0.0, 0.45)
                cy = (1 if rng.random() < 0.5 else -1) * (C.ARM_L_TIP[1] + rng.uniform(0.10, 0.40))
                segs, circs = ([], [(cx, cy, rng.uniform(0.03, 0.045))]) if kind == "bottle" \
                    else S._make_obstacle(rng, kind, cx, cy)
                pts, rad = S._sample_points(segs, circs)
                if any(np.any(S._point_seg_dist(pts, a, b) - rad < 0.17) for a, b in lanes):
                    continue
                if np.any((pts[:, 0] < C.DOCK_DEPTH + 0.05) & (np.abs(pts[:, 1]) < C.ARM_L_TIP[1] + 0.05)):
                    continue
                if np.any(pts[:, 0] < self.room[0] + 0.01):
                    continue
                out.append((kind, segs, circs))
                break
        return out

    def episode(self, start, condition, trial, keep_path=False):
        """start = (x, y, heading도). trial = 이 시도의 번호(놓는 오차·잡음을 정함)."""
        rng = np.random.default_rng([self.seed, trial, 78])
        w = S.World.__new__(S.World)
        w.seed = int(rng.integers(0, 2**31 - 1))     # RawLidar 잡음 씨앗으로도 쓰임
        w.condition, w.wall_mode = condition, "session"
        w.x0, w.y0 = start[0] + rng.normal(0, PLACE_XY), start[1] + rng.normal(0, PLACE_XY)
        w.th0 = math.pi + math.radians(start[2] + rng.normal(0, PLACE_DEG))
        x0, x1, y0, y1 = w.x_min, w.x_max, w.y_min, w.y_max = self.room
        segs = list(S._dock_segments()) + [(a, b, S.WALL) for a, b in (
            ((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))]
        w.obstacles, circ = [], []
        if condition == "clutter":
            w.obstacles = self.obst
            for _, sg, cc in self.obst:
                segs += [(a, b, S.OBST) for a, b in sg]
                circ += cc
        w.seg_a = np.array([s[0] for s in segs], float)
        w.seg_b = np.array([s[1] for s in segs], float)
        w.kind = np.array([s[2] for s in segs])
        w.circ = np.array(circ, float).reshape(-1, 3)
        for k, v in self.robot.items():
            setattr(w, k, v)
        w.noise_seed = int(rng.integers(0, 2**31 - 1))
        return S.Episode(w.seed, condition, keep_path=keep_path, world=w)


# ------------------------------------------------------------------ 가짜 사람
KEYS = {"i": (0.1, 0.0), "u": (0.1, 0.5), "o": (0.1, -0.5), "j": (0.0, 0.5), "l": (0.0, -0.5)}


class Human:
    """보는 중: 로봇이 빗나가 보이면 넘겨받음. 조종 중: 충전대 축 위 앞쪽 점을 겨누며 키를 골라 누름.
    style: 'all' = 넘겨받으면 닿을 때까지, 'short' = 다시 잘 가는 것 같으면 손을 뗌.
    앞에 'early-'가 붙으면 일찍 넘겨받음(판 45cm 앞부터 작은 어긋남에도), 없으면 눈에 띄게 빗나갈 때(25cm 앞부터)."""

    def __init__(self, seed, style="all"):
        rng = np.random.default_rng([seed, 79])
        self.early = style.startswith("early-")
        self.style = style.replace("early-", "")
        assert self.style in ("all", "short")
        self.react = rng.uniform(0.3, 0.6)          # 반응 지연 [s]
        self.repeat = rng.uniform(0.25, 0.5)        # 키 반복이 시작되기까지 [s]
        self.care = rng.uniform(0.8, 1.3)           # 작을수록 일찍 넘겨받음
        self.turn_in_place = rng.uniform(14, 24)    # 이보다 크게 틀어지면 제자리 회전 [도]
        self.arc = rng.uniform(5, 9)                # 이보다 크면 앞으로 가며 돌기 [도]
        self.foresee = rng.uniform(0.5, 1.0)        # 지연 동안 움직인 양을 얼마나 내다보나 (1 = 완벽)

    def reset(self, trial):
        self.rng = np.random.default_rng([trial, 80])
        self.bias = self.rng.normal(0, [0.005, 0.005, 2.0])  # 눈대중 치우침 (앞뒤 m, 옆 m, 각도 도)
        self.hist = deque()
        self.driving = False
        self.key = None
        self.t_press = self.t_last = -9.0
        self.cmd = (0.0, 0.0)
        self.t_next = 0.0
        self.moves = deque()
        self.still = deque()
        self.bad = 0

    def _see(self, ep, t):
        """react초 전에 본 접점 블록 끝 위치와 방향 (충전대 좌표) + 치우침·잡음."""
        tx, ty = ep.contact
        psi = math.degrees(S.wrap(ep.th - math.pi))
        n = self.rng.normal(0, [0.004, 0.004, 1.0])
        self.hist.append((t, tx + self.bias[0] + n[0], ty + self.bias[1] + n[1], psi + self.bias[2] + n[2], ep.x, ep.y))
        while len(self.hist) > 1 and self.hist[1][0] <= t - self.react + EPS:
            self.hist.popleft()
        return self.hist[0]

    def _looks_wrong(self, s, t):
        _, tx, ty, psi, ax, ay = s
        c = self.care
        pred = ty - max(tx, 0.0) * math.tan(math.radians(max(-70, min(70, psi))))   # 이대로 곧장 가면 닿을 옆 위치
        if tx < 0.25 and abs(pred) > c * (0.022 + 0.15 * max(tx, 0.0)):
            return True
        if self.early and tx < 0.45 and abs(pred) > c * (0.018 + 0.10 * max(tx, 0.0)):
            return True
        if tx < 0.12 and abs(psi) > c * 12:
            return True
        if tx >= 0.25 and (abs(ty) > c * (0.14 + 0.35 * (tx - 0.25)) and abs(pred) > abs(ty) or abs(psi) > c * 50):
            return True                              # 축에서 먼데 더 멀어지는 중
        self.still.append((t, ax, ay))
        while self.still[0][0] < t - 2.5:
            self.still.popleft()
        return t - self.still[0][0] > 2.3 and math.hypot(ax - self.still[0][1], ay - self.still[0][2]) < 0.01  # 멈춰 있음

    def _choose(self, s, t):
        _, tx, ty, psi, _, _ = s
        for tm, v, w in self.moves:                  # 본 뒤로 자기가 누른 만큼 움직였다고 내다봄
            if tm >= s[0] - EPS:
                psi += self.foresee * math.degrees(w) * 0.1
                tx -= self.foresee * v * 0.1 * math.cos(math.radians(psi))
                ty -= self.foresee * v * 0.1 * math.sin(math.radians(psi))
        d = math.hypot(tx, ty)
        ax, ay = tx + C.CONTACT_X * math.cos(math.radians(psi)), ty + C.CONTACT_X * math.sin(math.radians(psi))
        if d > 0.10:
            gx = min(0.25, 0.6 * d)
            want = math.degrees(math.atan2(ay, ax - gx)) if ax > gx + 0.02 else 0.0    # 축 위 앞쪽 점을 봄
        else:
            want = 0.0                               # 거의 다 왔으면 축과 나란히
        err = want - psi                             # + 면 왼쪽으로 돌아야 함
        on_track = abs(err) < 4 and abs(ty - max(tx, 0) * math.tan(math.radians(psi))) < 0.03 + 0.2 * max(tx, 0)
        a = abs(err)
        if self.key in ("j", "l"):                   # 돌던 중이면 충분히 맞을 때까지 이어서
            key = ("j" if err > 0 else "l") if a > self.arc else "i"
        elif a > self.turn_in_place:
            key = "j" if err > 0 else "l"
        elif a > self.arc:
            key = "u" if err > 0 else "o"
        else:
            key = "i"
        if self.rng.random() < 0.03:                 # 가끔 잘못 누름
            key = str(self.rng.choice(list(KEYS)))
        return key, on_track

    def step(self, ep, t):
        """이번 0.1초에 글자를 보내면 True. self.cmd = 마지막으로 보낸 명령."""
        s = self._see(ep, t)
        if not self.driving:
            self.bad = self.bad + 1 if self._looks_wrong(s, t) else 0
            if self.bad >= 2 and t > self.react:
                self.driving, self.key, self.t_next, self.ok = True, None, t, 0
                self.t_take = t
        if self.driving and t >= self.t_next - EPS:
            key, ok = self._choose(s, t)
            self.ok = self.ok + 1 if ok else 0
            if self.style == "short" and self.ok >= 2 and t - self.t_take > 0.8:
                self.driving, self.key, self.bad = False, None, 0
                self.still.clear()
            elif key != self.key:
                self.key, self.t_press = key, t
            self.t_next = t + self.rng.uniform(0.2, 0.35)
        sent = False
        if self.driving and self.key and (abs(t - self.t_press) < EPS or t - self.t_press >= self.repeat - EPS):
            self.cmd, self.t_last, sent = KEYS[self.key], t, True
        return sent

    def moved(self, t, v, w):
        self.moves.append((t, v, w))
        while self.moves and self.moves[0][0] < t - 1.0:
            self.moves.popleft()


def run_episode(ep, policy, human=None, trial=0):
    """정책이 몰고 사람이 끼어드는 한 에피소드. 돌려줌: 기록기와 같은 배열 + 상태."""
    lidar = RawLidar(ep)
    if human is not None:
        human.reset(trial)
    rows = dict(scan=[], cmd=[], cmd_sent=[], inter=[], t=[])
    last_sent, t_sent = (0.0, 0.0), -9.0
    while ep.status == "running":
        t = ep.t
        scan = bin_scan(RAW_ANGLES, lidar())
        auto = policy(ep, scan)
        age = 9.0
        if human is not None:
            human.step(ep, t)
            age = t - human.t_last
        if age > MUX + EPS:                  # 정책이 운전
            move = auto
            last_sent, t_sent = auto, t
        elif age < WATCHDOG - EPS:           # 사람 글자가 오는 중
            move = human.cmd
            if age < EPS:
                last_sent, t_sent = human.cmd, t
        else:                                # 사람 명령이 끊겼지만 아직 정책 차례가 아님 -> 워치독 정지
            move = (0.0, 0.0)
        inter = age <= MUX + EPS
        sent = last_sent if t - t_sent <= SENT_TIMEOUT + EPS else (0.0, 0.0)
        rows["scan"].append(scan)
        rows["cmd"].append(human.cmd if inter else sent)
        rows["cmd_sent"].append(sent)
        rows["inter"].append(inter)
        rows["t"].append(t)
        if human is not None:
            human.moved(t, *move)
        ep.step(*move)
    return dict(scan=np.array(rows["scan"], np.float32), cmd=np.array(rows["cmd"], np.float32),
                cmd_sent=np.array(rows["cmd_sent"], np.float32), inter=np.array(rows["inter"], bool),
                t=np.array(rows["t"]), n=len(rows["t"]), status=ep.status, success=ep.status == "success",
                lat=ep.lat, head=ep.head, time=ep.t)


def collect(session, policy, n_inter, style="all", max_tries=None, conds=("clean", "clutter")):
    """개입이 들어간 에피소드 n_inter개가 될 때까지 T1~T5를 돌아가며 시도(깨끗함·어지러움 반반). 시도 전부를 돌려줌."""
    human = Human(session.seed, style)
    out, got = [], {c: 0 for c in conds}
    need = {c: n_inter // len(conds) + (k < n_inter % len(conds)) for k, c in enumerate(conds)}
    names = list(TRAIN_STARTS)
    for k in range(max_tries or 5 * n_inter):   # 하루에 할 수 있는 만큼만
        left = [c for c in conds if got[c] < need[c]]
        if not left:
            break
        c = left[k % len(left)]
        st = names[(k // len(left)) % len(names)]
        trial = 10_000 + k
        r = run_episode(session.episode(TRAIN_STARTS[st], c, trial), policy, human, session.seed * 100_000 + trial)
        r.update(start_pose=st, condition=c, name=f"sim_ep{k:03d}")
        got[c] += bool(r["inter"].any())
        out.append(r)
    return out

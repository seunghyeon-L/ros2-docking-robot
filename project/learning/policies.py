"""시뮬레이터에서 돌리는 정책들 (모두 actor(ep, scan) -> (v, w) 꼴).

- Teacher:   정답 d, α 를 퍼지 제어기에 넣음 (오라클). lead=True 면 '충전대 축 앞쪽 점 겨누기'.
- Perceived: 180칸 스캔에서 V자 인식(vdetect) -> d, α -> 같은 퍼지 제어기 (고전 기준선 fuzzy_perceived. 인식기는 이 폴더에서 짠 간단한 것).
- Student:   180칸 스캔 -> MLP -> [v, w] (policy_numpy, numpy만).
- Mixed:     DAgger 수집용 (확률 beta로 선생 명령 실행, 아니면 학생).
- rosdet.RosDet: 실제 로봇의 ROS 인식기(v_detector)와 노드 로직 + 같은 퍼지 (고전 기준선 fuzzy_rosdet).
퍼지 규칙은 project/sw/fuzzy_docking.py 를 그대로 import 한다(복사하지 않음, 논리 동일).
"""
import math
import os
import sys

import numpy as np

_SW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sw")
if _SW not in sys.path:
    sys.path.insert(0, _SW)
_dwb, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # project/sw 에 __pycache__ 를 만들지 않음
from fuzzy_docking import fuzzy_dock  # noqa: E402  (README 8장, 규칙 15개)
sys.dont_write_bytecode = _dwb

from policy_numpy import NumpyPolicy  # noqa: E402
from vdetect import VDetector, dock_to_inputs  # noqa: E402


class Teacher:
    def __init__(self, lead=True):
        self.lead = lead

    def __call__(self, ep, scan):
        d, a = ep.gt_inputs(self.lead)
        return fuzzy_dock(max(d, 0.0), a)


class Perceived:
    """V자 인식 + 오도메트리로 충전대 위치를 누적 평균 + 퍼지.

    인식 결과(로봇 좌표)를 엔코더 오도메트리 좌표로 옮겨 지수 평균(k)으로 다듬고, 다시 로봇 좌표로 돌려
    d, α 를 만든다. 못 찾으면 오도메트리로 옮긴 추정을 hold_steps(3초)까지 쓰고, 그 뒤엔 제자리 회전하며 찾음.
    추정에서 0.15m 넘게 튄 인식은 버리되, 5번 연속이면 새 위치로 다시 잡는다.
    """

    def __init__(self, lead=True, hold_steps=30, search_w=0.3, k=0.3):
        self.lead, self.hold_steps, self.search_w, self.k = lead, hold_steps, search_w, k
        self.det = VDetector()
        self.reset()

    def reset(self):
        self.det.reset()
        self.est = None      # 오도메트리 좌표의 충전대 [x, y, cos phi, sin phi]
        self.lost = 0
        self.jumps = 0
        self.n_lost_total = 0
        self.last_a = 0.0

    def __call__(self, ep, scan):
        ox, oy, oth = ep.odom
        co, so = math.cos(oth), math.sin(oth)
        r = self.det(scan)
        if r is not None:
            cx, cy = r["c"]
            new = np.array([ox + co * cx - so * cy, oy + so * cx + co * cy,
                            math.cos(oth + r["phi"]), math.sin(oth + r["phi"])])
            if self.est is None or self.jumps >= 5:
                self.est, self.jumps = new, 0
            elif math.hypot(new[0] - self.est[0], new[1] - self.est[1]) > 0.15:
                self.jumps += 1
                r = None
            else:
                self.est = (1 - self.k) * self.est + self.k * new
                self.jumps = 0
        if r is None:
            self.lost += 1
            self.n_lost_total += 1
        else:
            self.lost = 0
        if self.est is None or self.lost > self.hold_steps:
            sgn = 1.0 if self.last_a >= 0 else -1.0
            return 0.0, sgn * self.search_w
        dx, dy = self.est[0] - ox, self.est[1] - oy
        rel = {"c": (co * dx + so * dy, -so * dx + co * dy),
               "phi": math.atan2(self.est[3], self.est[2]) - oth}
        d, a = dock_to_inputs(rel, self.lead)
        self.last_a = a
        return fuzzy_dock(max(d, 0.0), a)


class Student:
    def __init__(self, npz_path):
        self.pol = NumpyPolicy(npz_path)

    def __call__(self, ep, scan):
        return self.pol(scan)


class Mixed:
    def __init__(self, student, teacher, beta, rng):
        self.s, self.t, self.beta, self.rng = student, teacher, beta, rng

    def __call__(self, ep, scan):
        if self.beta > 0 and self.rng.random() < self.beta:
            return self.t(ep, scan)
        return self.s(ep, scan)


def make_actor(spec):
    """spec: ('teacher', lead) / ('perceived', lead) / ('student', npz_path)
    / ('rosdet', 빔 수 500|180) / ('raw500', 안쪽 spec = 빔 500개를 180칸으로 묶어 넣음)  (뒤 둘은 rosdet.py)"""
    kind, arg = spec
    if kind == "teacher":
        return Teacher(lead=bool(arg))
    if kind == "perceived":
        return Perceived(lead=bool(arg))
    if kind == "student":
        return Student(arg)
    if kind == "rosdet":
        from rosdet import RosDet
        return RosDet(int(arg))
    if kind == "raw500":
        from rosdet import RawBinned
        return RawBinned(make_actor(arg))
    raise ValueError(spec)

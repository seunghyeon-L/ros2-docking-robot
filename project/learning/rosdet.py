"""실제 로봇의 고전 방식(ROS 패키지 dock_robot)을 2D 시뮬레이터에서 돌리는 정책 fuzzy_rosdet.

project/ros2_ws/src/dock_robot 을 **읽기만** 한다. rclpy가 필요 없는 모듈은 그대로 import 한다:
  v_detector.py (detect, DockTracker, DetectorParams), fuzzy.py (aim_point, dock_errors, fuzzy_dock).
rclpy가 필요한 노드 두 개의 로직은 아래 RosDet 에 옮겨 썼다 (test_rosdet_wsl.py 가 실제 노드와 명령을 비교):
  dock_detector_node.py : 오도메트리로 옮기기 -> 2번 연속 확인 -> 지수 평균 0.3, 게이트 0.15m·25도, 3초 유지
  fuzzy_dock_node.py    : 축 앞점 겨누기, 못 찾으면 0.3rad/s 회전 최대 15초 뒤 정지,
                          마지막 d < 0.10m에서 놓치면 0.04m/s 직진 최대 3초 뒤 정지
  dock_controller.py    : 위 정지가 1초 이어지면 꺼짐(다시 보여도 움직이지 않음)
값은 config/dock_robot.yaml 과 같다 (같은 검사 스크립트가 비교).

시뮬레이터와 다른 점: 실제 퍼지 노드는 15Hz지만 인식 결과가 스캔(10Hz)마다만 바뀌어 그 사이 명령이 같으므로 스캔마다 한 번 계산.
멈춤 감시(stall)와 접점 디바운스는 넣지 않음: 시뮬레이터는 무엇이든 닿는 순간 끝나서 걸릴 일이 없다.

라이다 입력 (beams):
  500 = /scan 과 같은 원래 빔 500개(0.72도 간격). 실제 인식기는 이것을 받으므로 **이쪽이 공정한 비교**다.
  180 = 학생과 같은 180칸 스캔 (빔이 성겨 인식기에 불리함, 참고용)
"""
import math
import os
import sys

import numpy as np

import dock_config as C
from datafmt import BEAM_CENTERS_RAD, RANGE_MAX, bin_scan
from sim2d import LIDAR_DROPOUT, LIDAR_MAX, LIDAR_SIGMA

_ROS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ros2_ws", "src", "dock_robot")
if _ROS not in sys.path:
    sys.path.insert(0, _ROS)
_dwb, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # ros2_ws 에 __pycache__ 를 만들지 않음
from dock_robot.fuzzy import aim_point, dock_errors, fuzzy_dock  # noqa: E402
from dock_robot.v_detector import DetectorParams, DockTracker, detect  # noqa: E402
sys.dont_write_bytecode = _dwb

N_RAW = 500  # RPLIDAR C1: 초당 5000점 / 10Hz
RAW_ANGLES = -math.pi + 2.0 * math.pi / N_RAW * np.arange(N_RAW)


class RawLidar:
    """/scan 흉내: 원래 빔 500개. 잡음·무효·장착 각도 오차는 sim2d.Episode.scan 과 같은 모델.

    난수는 배치 씨앗으로 따로 만들어, 같은 배치에서는 정책이 달라도 첫 스캔이 같다."""

    def __init__(self, ep):
        self.ep = ep
        self.rng = np.random.default_rng([ep.w.seed, N_RAW])

    def __call__(self):
        ep = self.ep
        ox, oy = ep.x + C.LIDAR_X * math.cos(ep.th), ep.y + C.LIDAR_X * math.sin(ep.th)
        r = ep.w.raycast(ox, oy, ep.th + ep.w.lidar_yaw + RAW_ANGLES)
        r = r + self.rng.normal(0.0, LIDAR_SIGMA, size=r.shape)
        r[self.rng.random(r.shape) < LIDAR_DROPOUT] = np.inf
        r[r > LIDAR_MAX] = np.inf
        return r


class RawBinned:
    """180칸을 받는 정책을 원래 빔 500개 -> 180칸(칸마다 최솟값, 실제 policy_node 와 같은 전처리)으로 돌림.
    fuzzy_rosdet(500)과 센서 모델을 맞춘 비교용."""

    def __init__(self, policy):
        self.policy = policy
        self.reset()

    def reset(self):
        self.lidar = None
        if hasattr(self.policy, "reset"):
            self.policy.reset()

    def __call__(self, ep, scan):
        if self.lidar is None:
            self.lidar = RawLidar(ep)
        return self.policy(ep, bin_scan(RAW_ANGLES, self.lidar()))


class RosDet:
    # dock_detector / fuzzy_dock 파라미터 (config/dock_robot.yaml 과 같음)
    ALPHA, GATE, GATE_YAW, CONFIRM, SWITCH, HOLD = 0.3, 0.15, 25.0, 2, 5, 3.0
    AHEAD_MAX, AHEAD_GAIN, AHEAD_MIN_D = 0.25, 0.6, 0.15
    SEARCH_W, SEARCH_MAX = 0.3, 15.0
    FINAL_DIST, FINAL_V, FINAL_SEC = 0.10, 0.04, 3.0
    HALT_SEC = 1.0

    def __init__(self, beams=N_RAW):
        assert beams in (180, N_RAW)
        self.beams = beams
        self.P = DetectorParams()
        self.reset()

    def reset(self):
        self.lidar = None
        self.tracker = DockTracker(alpha=self.ALPHA, gate_dist=self.GATE, gate_yaw_deg=self.GATE_YAW,
                                   confirm=self.CONFIRM, switch=self.SWITCH, hold_sec=self.HOLD)
        self.odom_prev = None
        self.t_active = 0.0
        self.last_seen = self.last_d = None
        self.last_a = 0.0
        self.final_failed = False
        self.t_halt = None        # 정지해 있기 시작한 시각
        self.halted = False       # 완전히 꺼짐 (STOPPED)
        self.note = ""
        self.n_lost_total = 0     # 이번 스캔의 인식을 쓰지 못한 스텝 (Perceived.n_lost_total 과 같은 뜻)

    # ---- dock_detector_node._odom_delta / _on_scan ----
    def _odom_delta(self, cur):
        prev, self.odom_prev = self.odom_prev, cur
        if prev is None:
            return None
        dxw, dyw = cur[0] - prev[0], cur[1] - prev[1]
        c, s = math.cos(-prev[2]), math.sin(-prev[2])
        dth = (cur[2] - prev[2] + math.pi) % (2 * math.pi) - math.pi
        return c * dxw - s * dyw, s * dxw + c * dyw, dth

    def detect_step(self, now, angles, ranges, odom):
        """한 스캔 처리. 돌려줌: 충전대 자세 (x, y, yaw) 또는 None(못 찾음)."""
        cands = detect(angles, ranges, self.P)
        delta = self._odom_delta(odom)
        if delta is not None:
            self.tracker.predict(*delta)
        used = self.tracker.update(now, cands)
        self.n_lost_total += used is None
        return tuple(self.tracker.track) if self.tracker.found(now) else None

    # ---- fuzzy_dock_node.compute ----
    def compute(self, now, pose):
        if self.final_failed:
            return 0.0, 0.0
        if pose is not None:
            x, y, yaw = pose
            d, _, _ = dock_errors(x, y, yaw, C.CONTACT_X)
            gx, gy = aim_point(x, y, yaw, d, True, self.AHEAD_MAX, self.AHEAD_GAIN, self.AHEAD_MIN_D)
            a = math.degrees(math.atan2(gy, gx))
            self.last_seen, self.last_d, self.last_a = now, d, a
            self.note = "track"
            return fuzzy_dock(d, a)
        since = now - (self.last_seen if self.last_seen is not None else self.t_active)
        if self.last_d is not None and self.last_d < self.FINAL_DIST:
            if since < self.FINAL_SEC:
                self.note = "final"
                return self.FINAL_V, 0.0
            self.final_failed = True
            self.note = "final_fail"
            return 0.0, 0.0
        if since < self.SEARCH_MAX:
            self.note = "search"
            return 0.0, (1.0 if self.last_a >= 0 else -1.0) * self.SEARCH_W
        self.note = "stop"
        return 0.0, 0.0

    # ---- dock_controller.tick (정지 잠금 부분) ----
    def control_step(self, now, pose):
        if self.halted:
            return 0.0, 0.0
        v, w = self.compute(now, pose)
        if self.note in ("stop", "final_fail"):
            if self.t_halt is None:
                self.t_halt = now
            elif now - self.t_halt >= self.HALT_SEC:
                self.halted = True
        else:
            self.t_halt = None
        return v, w

    def __call__(self, ep, scan):
        if self.beams == 180:
            r = np.asarray(scan, float) * RANGE_MAX
            angles, ranges = BEAM_CENTERS_RAD, np.where(r < RANGE_MAX - 1e-3, r, np.inf)
        else:
            if self.lidar is None:
                self.lidar = RawLidar(ep)
            angles, ranges = RAW_ANGLES, self.lidar()
        return self.control_step(ep.t, self.detect_step(ep.t, angles, ranges, tuple(ep.odom)))

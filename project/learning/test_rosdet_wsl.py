"""rosdet.RosDet 이 실제 ROS 노드(dock_detector, fuzzy_dock)와 같은 명령을 내는지 대조. WSL(ROS 2 Jazzy)에서만 돈다.

    wsl -- bash -lc "source /opt/ros/jazzy/setup.bash && cd <저장소>/project/learning && python3 -B test_rosdet_wsl.py"

실제 노드 클래스를 config/dock_robot.yaml 값으로 만들고, 시각(now)만 시뮬레이터 시각으로 바꾼 뒤
같은 스캔·오도메트리를 넣어 찾음 여부, 상태(따라감/마지막 직진/찾기 회전/정지), (v, w) 를 스텝마다 비교한다.
"""
import collections
import math
import os
import sys
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import rclpy  # noqa: E402
from builtin_interfaces.msg import Time  # noqa: E402
from nav_msgs.msg import Odometry  # noqa: E402

import rosdet  # noqa: E402
from datafmt import BEAM_CENTERS_RAD, RANGE_MAX  # noqa: E402
from sim2d import Episode  # noqa: E402

from dock_robot.dock_detector_node import DockDetectorNode  # noqa: E402
from dock_robot.fuzzy_dock_node import FuzzyDock  # noqa: E402
from dock_robot.scan_preprocess import scan_angles  # noqa: E402


class RealNodes:
    """실제 노드 두 개를 토픽 없이 함수 호출로 이음."""

    def __init__(self):
        self.t = 0.0
        self.det, self.fz = DockDetectorNode(), FuzzyDock()
        for n in (self.det, self.fz):
            n.now = lambda: self.t
            n.get_logger().set_level(rclpy.logging.LoggingSeverity.FATAL)
        self.det.pub_state = SimpleNamespace(publish=self._state)
        self.det.pub_pose = SimpleNamespace(publish=lambda m: None)
        self.out = (0.0, 0.0)
        self.fz.publish = lambda v, w: setattr(self, "out", (v, w))
        self.fz._set_mode("ACTIVE", "시험")   # /dock/enable true 와 같음 (on_activate 포함)

    def _state(self, msg):
        self.found = msg.data[0] > 0.5
        self.fz._on_state(msg)

    def step(self, t, angle_min, inc, ranges, odom):
        self.t = t
        o = Odometry()
        o.pose.pose.position.x, o.pose.pose.position.y = float(odom[0]), float(odom[1])
        o.pose.pose.orientation.z, o.pose.pose.orientation.w = math.sin(odom[2] / 2), math.cos(odom[2] / 2)
        self.det._on_odom(o)
        self.det._on_scan(SimpleNamespace(ranges=ranges, angle_min=angle_min, angle_increment=inc,
                                          header=SimpleNamespace(stamp=Time())))
        self.out = (0.0, 0.0)                 # 꺼진 뒤(DISABLED)에는 아무것도 보내지 않음 = 정지
        self.fz.tick(t)
        return self.out

    def close(self):
        self.det.destroy_node(); self.fz.destroy_node()


def compare(ep, beams, blackout=None, frozen=False, t_end=30.0):
    """한 에피소드를 RosDet 명령으로 몰면서(frozen이면 세워 둔 채) 실제 노드와 비교."""
    mine, real = rosdet.RosDet(beams), RealNodes()
    lidar = rosdet.RawLidar(ep)
    n, worst, notes = 0, 0.0, collections.Counter()
    t = 0.0
    while ep.status == "running" and t < t_end:
        if beams == 180:
            r = ep.scan().astype(float) * RANGE_MAX
            r = np.where(r < RANGE_MAX - 1e-3, r, np.inf)
            a0, inc = BEAM_CENTERS_RAD[0], math.radians(2.0)
        else:
            r, a0, inc = lidar(), -math.pi, 2 * math.pi / rosdet.N_RAW
        # 노드와 같은 식으로 만든 각도를 넣음. rosdet.RAW_ANGLES 와는 1e-15 수준만 다르지만, 그 차이도 인식기의
        # 문턱 검사를 아주 가끔 뒤집어(자세 1cm 이내 차이) 로직 비교를 흐리므로 여기서는 같은 값을 씀
        ang = scan_angles(r.size, a0, inc)
        if blackout and blackout[0] <= t < blackout[1]:
            r = np.full(r.shape, np.inf)
        odom = tuple(ep.odom)
        pose = mine.detect_step(t, ang, r, odom)
        v, w = mine.control_step(t, pose)
        v2, w2 = real.step(t, a0, inc, r, odom)
        assert real.found == (pose is not None), (n, t, real.found, pose)
        # 노드의 상태 이름은 바뀔 때만 갱신됨. 마지막 실패 뒤에는 둘 다 정지 유지
        assert real.fz.note == mine.note, (n, t, real.fz.note, mine.note)
        worst = max(worst, abs(v - v2), abs(w - w2))
        assert (real.fz.mode != "ACTIVE") == mine.halted, (n, t, real.fz.mode, mine.halted)
        notes["halted" if mine.halted else mine.note] += 1
        n += 1
        if not frozen:
            ep.step(v, w)
        t = round(t + 0.1, 6)
    real.close()
    return n, worst, notes


def main():
    cfg = os.path.join(rosdet._ROS, "config", "dock_robot.yaml")
    rclpy.init(args=["--ros-args", "--params-file", cfg])
    tot, worst, notes = 0, 0.0, collections.Counter()

    def add(res):
        nonlocal tot, worst
        tot += res[0]; worst = max(worst, res[1]); notes.update(res[2])

    k = 0
    for beams in (500, 180):
        for wm in ("near", "far"):
            for cnd in ("clean", "clutter"):
                for s in range(6):   # 평가 배치(1000000~)가 아닌 씨앗
                    add(compare(Episode(3000 + k, cnd, wall_mode=wm), beams)); k += 1
    # 놓쳤을 때: 길게 가림 (3초 유지 -> 찾기 회전 15초 -> 정지 -> 1초 뒤 꺼짐 -> 다시 보여도 정지)
    for s in range(6):
        add(compare(Episode(4000 + s, "clutter"), 500, blackout=(1.5 + 0.5 * s, 24.0 + 0.5 * s)))
    # 판 앞 8cm에 세워 두고 가림 (마지막 직진 -> 정지 유지), 그 뒤 다시 보여도 정지
    for s in range(3):
        ep = Episode(5000 + s, "clean")
        ep.x, ep.y, ep.th = 0.12 + 0.08, 0.004 * (s - 1), math.pi
        add(compare(ep, 500, blackout=(2.0, 10.0), frozen=True, t_end=13.0))
    print(f"{tot}스텝 비교: 찾음 여부·상태 이름 모두 같음, 명령 최대 차이 {worst:.2e}, 지난 상태 {dict(notes)}")
    assert worst < 1e-4 and {"track", "search", "stop", "final", "final_fail", "halted"} <= set(notes)
    print("통과")
    rclpy.shutdown()


if __name__ == "__main__":
    main()

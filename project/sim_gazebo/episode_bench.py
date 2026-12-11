"""Gazebo 에피소드 속도 측정: /cmd_vel로 직진시키고 /odom·/scan·/clock을 받으며,
gz set_pose 서비스로 로봇을 되돌려 에피소드를 반복한다. (시뮬레이션이 이미 떠 있어야 함)
사용: python3 episode_bench.py [에피소드수] [에피소드당 시뮬레이션 초]
12/12 처음 속도 측정용(옛 충전대). 지금 월드는 real_time_factor=1(실시간)이라 이 측정값(약 12배)이 그대로 안 나옴.
최대 속도로 재려면 make_world.py의 world(..., rtf=0)으로 월드를 만들어 쓸 것.
"""
import sys, time, subprocess, math, random
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from rosgraph_msgs.msg import Clock

N = int(sys.argv[1]) if len(sys.argv) > 1 else 5
EP_SIM = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
USE_PY = False
try:
    from gz.transport13 import Node as GzNode
    from gz.msgs10.pose_pb2 import Pose
    from gz.msgs10.boolean_pb2 import Boolean
    USE_PY = True
    gznode = GzNode()

except Exception as e:
    print("gz python 바인딩 없음:", e)


def truth():
    """gz 실제 위치를 한 번만 읽음(subprocess, 약 1초). 매 에피소드 부르면 느려지므로 처음 몇 번만."""
    r = subprocess.run("gz topic -e -t /world/dock_world/pose/info -n 1 | grep -A12 \"name: .dockbot.\" | grep -E \"^    [xy]:\"",
                       shell=True, capture_output=True, text=True, timeout=10)
    v = [float(l.split(":")[1]) for l in r.stdout.split("\n") if ":" in l]
    return v[:2] if len(v) >= 2 else [float("nan")] * 2


def set_pose(x, y, yaw):
    if USE_PY:
        req = Pose(); req.name = "dockbot"
        req.position.x, req.position.y, req.position.z = x, y, 0.0325
        req.orientation.z, req.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        ok, rep = gznode.request("/world/dock_world/set_pose", req, Pose, Boolean, 2000)
        return ok and rep.data
    r = subprocess.run(["gz", "service", "-s", "/world/dock_world/set_pose", "--reqtype", "gz.msgs.Pose",
                        "--reptype", "gz.msgs.Boolean", "--timeout", "2000", "--req",
                        f'name: "dockbot", position: {{x: {x}, y: {y}, z: 0.0325}}, '
                        f'orientation: {{x: 0, y: 0, z: {math.sin(yaw/2)}, w: {math.cos(yaw/2)}}}'],
                       capture_output=True, text=True)
    return "true" in r.stdout


class B(Node):
    def __init__(self):
        super().__init__("bench")
        self.pub = self.create_publisher(Twist, "/cmd_vel", 10)
        self.odom = None; self.nscan = 0; self.scan = None; self.clock = 0.0
        self.create_subscription(Odometry, "/odom", lambda m: setattr(self, "odom", m), 10)
        self.create_subscription(LaserScan, "/scan", self.on_scan, 10)
        self.create_subscription(Clock, "/clock", lambda m: setattr(self, "clock", m.clock.sec + m.clock.nanosec * 1e-9), 10)

    def on_scan(self, m):
        self.nscan += 1; self.scan = m


rclpy.init(); n = B()
def spin_until(cond, timeout=10.0):
    t = time.monotonic()
    while not cond() and time.monotonic() - t < timeout:
        rclpy.spin_once(n, timeout_sec=0.01)

spin_until(lambda: n.odom is not None and n.scan is not None and n.clock > 0)
s = n.scan
fin = [r for r in s.ranges if math.isfinite(r)]
print(f"scan: {len(s.ranges)}개 빔, 각도 {math.degrees(s.angle_min):.0f}~{math.degrees(s.angle_max):.0f}도, "
      f"범위 {s.range_min}~{s.range_max}m, 유한 값 {len(fin)}개, 최소 {min(fin):.2f}m")

rng = random.Random(0)
res = []
for i in range(N):
    t_reset0 = time.monotonic()
    r, b, a = rng.uniform(0.6, 1.2), math.radians(rng.uniform(-30, 30)), math.radians(rng.uniform(-20, 20))
    ok = set_pose(r * math.cos(b), r * math.sin(b), math.atan2(-r*math.sin(b), -r*math.cos(b)) + a)
    t_reset = time.monotonic() - t_reset0
    n.odom = None; spin_until(lambda: n.odom is not None, 2)
    c0, w0, ns0 = n.clock, time.monotonic(), n.nscan
    tw = Twist(); tw.linear.x = 0.15
    while n.clock - c0 < EP_SIM:           # 시뮬레이션 시간 기준 EP_SIM초 동안 직진 명령
        n.pub.publish(tw); rclpy.spin_once(n, timeout_sec=0.005)
    n.pub.publish(Twist())
    wall = time.monotonic() - w0; sim = n.clock - c0
    p = n.odom.pose.pose.position
    T = truth() if i < 3 else [float("nan")] * 2
    res.append((ok, t_reset, wall, sim, n.nscan - ns0, p.x, p.y))
    print(f"ep{i}: set_pose={ok} reset {t_reset*1000:.0f}ms | wall {wall:.2f}s sim {sim:.2f}s (x{sim/wall:.1f}) scans {n.nscan-ns0} | odom=({p.x:.2f},{p.y:.2f}) 실제(gz)=({T[0]:.2f},{T[1]:.2f})")

tw_ = sum(r[2] for r in res); ts_ = sum(r[3] for r in res); tr_ = sum(r[1] for r in res)
print(f"합계: 에피소드 {N}개, 벽시계 {tw_+tr_:.1f}s (reset {tr_:.1f}s 포함), 시뮬 {ts_:.1f}s, "
      f"평균 {(tw_+tr_)/N:.2f}s/에피소드, 실시간 배수 {ts_/tw_:.1f}x, python바인딩={USE_PY}")
rclpy.shutdown()

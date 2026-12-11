import math, sys, os
import numpy as np
L = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project/learning
R = os.path.join(os.path.dirname(L), "ros2_ws", "src", "dock_robot")
sys.path.insert(0, L); sys.path.insert(0, R)
import datafmt
from dock_robot.scan_preprocess import preprocess_scan, beam_centers_deg
from dock_robot.mlp_policy import MlpPolicy
from policy_numpy import NumpyPolicy, load_policy, forward
import sim2d, dock_config as C

# 1) constants
print("bin centers equal:", np.allclose(beam_centers_deg(), datafmt.BEAM_CENTERS_DEG), datafmt.BEAM_CENTERS_DEG[[0,89,90,179]])
# 2) random LaserScans incl. rplidar-like angle_min=-pi, inf/0/nan, both increment signs, yaw offsets
rng = np.random.default_rng(123); nd = 0; worst = 0.0
for trial in range(2000):
    n = int(rng.choice([360, 450, 500, 540, 720, 1000, 1147]))
    r = rng.uniform(0.0, 13.0, n)
    r[rng.random(n) < 0.1] = np.inf; r[rng.random(n) < 0.05] = 0.0; r[rng.random(n) < 0.03] = np.nan
    if trial % 2: amin, inc = -math.pi, 2 * math.pi / n
    else: amin, inc = math.pi, -2 * math.pi / n           # descending convention
    yaw = float(rng.choice([0.0, math.pi, -math.pi / 2, rng.uniform(-3.2, 3.2)]))
    a = preprocess_scan(r, amin, inc, yaw_offset=yaw)
    b = datafmt.laserscan_to_bins(amin, inc, r, yaw_offset_rad=yaw)
    d = float(np.abs(a - b).max()); worst = max(worst, d); nd += (d > 0)
print(f"ROS preprocess vs datafmt.laserscan_to_bins: {nd} of 2000 random scans differ, max diff {worst}")
# 3) value range / invalid handling
x = datafmt.laserscan_to_bins(-math.pi, 2*math.pi/500, np.full(500, np.inf))
print("all-invalid -> ", x.min(), x.max(), " ; 0.01m ->", datafmt.bin_scan([0.0], [0.01])[90], " ; front bin index of angle 0:", int(np.floor((0+180)/2)))
# 4) policy files: keys/shapes and ROS MlpPolicy == learning NumpyPolicy
for nm in ("policy_A", "policy_A_eq", "policy_C"):
    p = os.path.join(L, "models", nm + ".npz")
    z = np.load(p, allow_pickle=False)
    print(nm, {k: (z[k].shape, str(z[k].dtype)) for k in z.files})
    xs = rng.uniform(0.05/3, 1.0, (5000, 180)).astype(np.float32)
    y1 = MlpPolicy(p)(xs); y2 = forward(load_policy(p), xs)
    print("   ROS MlpPolicy vs policy_numpy max diff:", float(np.abs(y1 - y2).max()), " describe:", MlpPolicy(p).describe())
# 5) sim beam model vs 'real-like' dense scan: 500 points/rev binned by min (what ROS does) vs sim 180 centre rays
pol = NumpyPolicy(os.path.join(L, "models", "policy_C.npz"))
diffs, dv, dw = [], [], []
for seed in range(1_000_000, 1_000_060):
    for cond in ("clean", "clutter"):
        ep = sim2d.Episode(seed, cond)
        ang_c = datafmt.BEAM_CENTERS_RAD
        rc = ep.w.raycast(ep.x, ep.y, ep.th + ang_c)
        sim_scan = datafmt.bin_scan(ang_c, rc)
        n = 500; amin = -math.pi; inc = 2 * math.pi / n
        ad = amin + inc * np.arange(n)
        rd = ep.w.raycast(ep.x, ep.y, ep.th + ad)
        ros_scan = preprocess_scan(rd, amin, inc)
        diffs.append(np.abs(sim_scan - ros_scan) * 3.0)
        y1, y2 = np.array(pol(sim_scan)), np.array(pol(ros_scan))
        dv.append(abs(y1[0]-y2[0])); dw.append(abs(y1[1]-y2[1]))
D = np.concatenate(diffs)
print(f"noise-free start scans: centre-ray(sim) vs 500pt min-binned(ROS) |diff| m: mean {D.mean():.4f}, p95 {np.percentile(D,95):.4f}, max {D.max():.3f}")
print(f"policy C output change from that: |dv| mean {np.mean(dv):.4f} max {np.max(dv):.4f} m/s; |dw| mean {np.mean(dw):.4f} max {np.max(dw):.4f} rad/s")

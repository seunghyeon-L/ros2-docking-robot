"""같은 출발점 S1~S6을 2D 시뮬레이터(project/learning, 읽기만 함)에서 여러 번 돌려 Gazebo 결과와 비교.

Windows: project\\learning\\.venv\\Scripts\\python.exe project\\sim_gazebo\\compare_2d.py [--n 30]
배치 네 가지 (로봇·센서 무작위화(모터 지연, 미끄러짐, 라이다 각도, 잡음)는 2D 기본 그대로):
  near: 2D 기본 방 (충전대 바로 뒤 1~25cm에 벽, 방 크기 무작위), 물건 없음 = 정책이 배운 환경
  far : 1차 시험 배치 (뒤 벽 1.6m, 앞 2.6m, 옆 ±1.8m), 물건 없음
  real: 실물 실험 배치 = Gazebo backwall (뒤 벽 10cm, 앞 2.6m, 옆 ±1.8m), 물건 없음
  real_clutter: Gazebo backwall_clutter 와 똑같은 물건 3개를 더함 (gz_geom.CLUTTER_WALL)
출발 자세만 S1~S6으로 바꿈(heading 0 = 충전대 축과 나란히 충전대를 봄). 결과: results/compare_2d.csv
"""
import argparse
import csv
import math
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
LEARN = os.path.join(HERE, "..", "learning")
sys.path.insert(0, LEARN)
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True                      # project/learning 에 __pycache__ 를 새로 만들지 않음
import gz_geom as G  # noqa: E402
import sim2d  # noqa: E402
from policies import make_actor  # noqa: E402

ACTORS = {"fuzzy": ("perceived", True),
          "policy_C": ("student", os.path.join(LEARN, "models", "policy_C_b180.npz")),
          "policy_A": ("student", os.path.join(LEARN, "models", "policy_A_b180.npz"))}
# 라이다 빔 500개 -> 180칸(칸마다 최솟값) = Gazebo·실제 policy_node와 같은 입력. 위 셋은 2D 학습과 같은 180빔
ACTORS500 = {"fuzzy_ros500": ("rosdet", 500),         # 실제 ROS 인식기(v_detector) + 같은 퍼지
             "policy_C500": ("raw500", ACTORS["policy_C"]),
             "policy_A500": ("raw500", ACTORS["policy_A"])}


LAYOUTS = ("near", "far", "real", "real_clutter")


def set_room(ep, x0, items=()):
    """방(뒤 벽 x0, 앞 2.6m, 옆 ±1.8m)과 물건을 Gazebo 월드와 같게 바꿈."""
    w = ep.w
    segs = [(np.array(a, float), np.array(b, float), k) for a, b, k in sim2d._dock_segments()]
    x1, y0, y1 = 2.6, -1.8, 1.8
    room = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
    segs += [(np.array(a, float), np.array(b, float), sim2d.WALL) for a, b in room]
    circ = []
    for o in items:
        if o[0] == "cyl":
            circ.append(o[1:4])
        else:
            _, cx, cy, sx, sy, _, yw = o
            p = [G.to_world(cx, cy, yw, a * sx / 2, b * sy / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            segs += [(np.array(p[i], float), np.array(p[(i + 1) % 4], float), sim2d.OBST) for i in range(4)]
    w.seg_a = np.array([s[0] for s in segs])
    w.seg_b = np.array([s[1] for s in segs])
    w.kind = np.array([s[2] for s in segs])
    w.circ = np.array(circ, float).reshape(-1, 3)
    w.x_min, w.x_max, w.y_min, w.y_max = x0, x1, y0, y1


def job(args):
    label, layout, start, seed = args
    actor = make_actor({**ACTORS, **ACTORS500}[label])
    if hasattr(actor, "reset"):
        actor.reset()
    ep = sim2d.Episode(seed, "clean")
    if layout != "near":
        set_room(ep, -1.6 if layout == "far" else G.WALL_BACK_X, G.CLUTTER_WALL if layout == "real_clutter" else ())
    x, y, h = G.TEST_STARTS[start]
    ep.x, ep.y, ep.th = x, y, G.start_yaw(h)
    while ep.status == "running":
        v, w = actor(ep, ep.scan())
        ep.step(v, w)
    return label, layout, start, seed, ep.status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30, help="출발점·배치·방식마다 횟수")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--beams500", action="store_true", help="빔 500개 입력으로 real·real_clutter만 -> results/compare_2d_500.csv")
    a = ap.parse_args()
    actors, layouts = (ACTORS500, ("real", "real_clutter")) if a.beams500 else (ACTORS, LAYOUTS)
    jobs = [(lab, lay, s, 2_000_000 + i) for lab in actors for lay in layouts
            for s in G.TEST_STARTS for i in range(a.n)]
    with Pool(a.workers) as pool:
        res = pool.map(job, jobs, chunksize=4)
    rows = []
    for lab in actors:
        for lay in layouts:
            for s in G.TEST_STARTS:
                st = [r[4] for r in res if r[0] == lab and r[1] == lay and r[2] == s]
                k = sum(x == "success" for x in st)
                causes = {c: st.count(c) for c in sorted(set(st)) if c != "success"}
                rows.append(dict(label=lab, layout=lay, start=s, n=len(st), success=k,
                                 rate=f"{100 * k / len(st):.0f}", failures=" ".join(f"{c}:{v}" for c, v in causes.items())))
    out = os.path.join(HERE, "results", "compare_2d_500.csv" if a.beams500 else "compare_2d.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"2D 시뮬레이터, 출발점마다 {a.n}회 (씨앗 2000000~): 성공 수")
    print(f"{'방식':13s} {'배치':12s} " + " ".join(f"{s:>6s}" for s in G.TEST_STARTS) + "   합계")
    for lab in actors:
        for lay in layouts:
            rr = [r for r in rows if r["label"] == lab and r["layout"] == lay]
            tot = sum(r["success"] for r in rr)
            print(f"{lab:13s} {lay:12s} " + " ".join(f"{r['success']:>3d}/{r['n']:<2d}" for r in rr)
                  + f"  {tot}/{sum(r['n'] for r in rr)}")
    print("->", out)


if __name__ == "__main__":
    main()

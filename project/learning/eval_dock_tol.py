"""손으로 만든 충전대가 설계와 조금 다를 때 성공률이 얼마나 떨어지나 (2D 시뮬레이션, 500점 입력, 뒷벽 8cm).

    .venv\\Scripts\\python.exe eval_dock_tol.py --models fuzzy C=models/policy_C.npz
인식기·퍼지·정책은 설계 치수(판 8cm, 날개 20cm, 축에서 60도, 접점 0.12m)를 그대로 믿고, 실제 물건만 바꾼다.
성공 기준은 같음: 접점이 실제 판 가운데에서 옆 2cm, 방향 10도 안.
"""
import argparse
import math
import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# 이름: dict(왼쪽 각도, 오른쪽 각도, 날개 길이, 판 폭, 판 기울기[도]) 중 바꿀 것
CASES = {
    "설계대로": {}, "두 날개 55도": dict(al=55, ar=55), "두 날개 65도": dict(al=65, ar=65),
    "두 날개 50도": dict(al=50, ar=50), "두 날개 70도": dict(al=70, ar=70),
    "한쪽만 52도": dict(al=52), "한쪽만 68도": dict(al=68), "날개 18cm": dict(L=0.18), "날개 22cm": dict(L=0.22),
    "판 7cm": dict(W=0.07), "판 9cm": dict(W=0.09), "통째로 5도 돌아감": dict(yaw=5.0),
}


def dock(al=60, ar=60, L=0.20, W=0.08, yaw=0.0):
    import numpy as np
    pl, pr = (0.0, W / 2), (0.0, -W / 2)
    tl = (L * math.cos(math.radians(al)), W / 2 + L * math.sin(math.radians(al)))
    tr = (L * math.cos(math.radians(ar)), -(W / 2 + L * math.sin(math.radians(ar))))
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    R = np.array([[c, -s], [s, c]])
    return [(R @ np.array(a), R @ np.array(b)) for a, b in ((pr, pl), (pl, tl), (pr, tr))]


def job(a):
    import numpy as np
    import sim2d
    from policies import make_actor
    spec, case, cnd, seeds = a
    act, out = make_actor(spec), []
    kw = CASES[case]
    d = dock(**kw)
    yaw = math.radians(kw.get("yaw", 0.0))
    for s in seeds:
        ep = sim2d.Episode(s, cnd)
        w = ep.w
        wall = w.kind == sim2d.WALL
        for seg in (w.seg_a, w.seg_b):          # 뒷벽은 8cm 뒤로 (실험 배치)
            seg[wall & np.isclose(seg[:, 0], w.x_min), 0] = -0.08
        idx = np.flatnonzero((w.kind == sim2d.PLATE) | (w.kind == sim2d.ARM))
        for i, (p, q) in zip(idx, d):
            w.seg_a[i], w.seg_b[i] = p, q
        if hasattr(act, "reset"):
            act.reset()
        while ep.status == "running":
            ep.step(*act(ep, ep.scan()))
        # 방향은 실제(돌아간) 충전대 축 기준으로 다시 봄
        ok = ep.status in ("success", "misaligned") and abs(ep.lat) <= 0.02 and abs(ep.head - math.degrees(yaw)) <= 10.0
        out.append(ok)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    from evaluate import make_pool
    pool = make_pool(a.workers)
    specs = {m.partition("=")[0]: (("rosdet", 500) if m == "fuzzy" else ("raw500", ("student", os.path.abspath(m.partition("=")[2]))))
             for m in a.models}
    print(f"| 충전대 | " + " | ".join(f"{k} (깨끗함 / 어지러움)" for k in specs) + f" |   칸마다 {a.n}회\n|" + "---|" * (len(specs) + 1))
    for case in CASES:
        cells = []
        for spec in specs.values():
            v = [100 * sum(sum(pool.map(job, [(spec, case, c, range(5_000_000 + i, 5_000_000 + min(i + 5, a.n)))
                                              for i in range(0, a.n, 5)]), [])) / a.n for c in ("clean", "clutter")]
            cells.append(f"{v[0]:.0f} / {v[1]:.0f}")
        print(f"| {case} | " + " | ".join(cells) + " |", flush=True)
    pool.shutdown()


if __name__ == "__main__":
    main()

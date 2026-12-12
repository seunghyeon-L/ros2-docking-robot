"""실제 방을 아직 모르므로, 충전대는 벽에 붙인 채 방 모양만 바꿔 정책이 버티는지 본다 (2D 시뮬레이션, 500점 입력).

    .venv\\Scripts\\python.exe eval_rooms.py --models fuzzy C=models/policy_C.npz ...
학습한 방(near): 뒷벽 틈 1~25cm, 옆벽 0.7~2m, 앞벽 1.7~4m, 네모난 방.
"""
import argparse
import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# 이름: (뒷벽 x, 앞벽 x, 오른쪽 벽 y, 왼쪽 벽 y, 뒷벽 길이 제한 또는 None)
ROOMS = {
    "배운 방과 비슷": (-0.08, 2.6, -1.5, 1.5, None),
    "옆벽 3m(안 보임)": (-0.08, 4.0, -3.2, 3.2, None),
    "왼쪽 벽만 1m": (-0.08, 4.0, -3.2, 1.0, None),
    "좁은 복도 0.6m": (-0.08, 4.0, -0.6, 0.6, None),
    "뒷벽 폭 1m만": (-0.08, 4.0, -3.2, 3.2, 0.5),
    "뒷벽 폭 0.6m만": (-0.08, 4.0, -3.2, 3.2, 0.3),
}


def job(a):
    import numpy as np
    import sim2d
    from policies import make_actor
    spec, room, cnd, seeds = a
    xb, xf, yr, yl, half = ROOMS[room]
    act, out = make_actor(spec), []
    for s in seeds:
        ep = sim2d.Episode(s, cnd)
        w = ep.w
        keep = w.kind != sim2d.WALL
        segs = [((xf, yr), (xf, yl)), ((-0.6 if half else xb, yl), (xf, yl)), ((-0.6 if half else xb, yr), (xf, yr))]
        segs += [((xb, -half), (xb, half))] if half else [((xb, yr), (xb, yl))]   # 벽에 붙인 판자·가구 폭만큼만
        A = np.array([p for p, _ in segs], float)
        B = np.array([q for _, q in segs], float)
        w.seg_a, w.seg_b = np.vstack([w.seg_a[keep], A]), np.vstack([w.seg_b[keep], B])
        w.kind = np.concatenate([w.kind[keep], np.full(len(segs), sim2d.WALL)])
        if hasattr(act, "reset"):
            act.reset()
        while ep.status == "running":
            ep.step(*act(ep, ep.scan()))
        out.append(ep.status == "success")
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    from evaluate import make_pool
    pool = make_pool(a.workers)
    print(f"성공률 % (깨끗함/어지러움, 칸마다 {a.n}회)  " + " | ".join(ROOMS))
    for m in a.models:
        k, _, p = m.partition("=")
        spec = ("rosdet", 500) if k == "fuzzy" else ("raw500", ("student", os.path.abspath(p)))
        cells = []
        for room in ROOMS:
            v = [100 * sum(sum(pool.map(job, [(spec, room, c, range(4_000_000 + i, 4_000_000 + min(i + 10, a.n)))
                                              for i in range(0, a.n, 10)]), [])) / a.n for c in ("clean", "clutter")]
            cells.append(f"{v[0]:3.0f}/{v[1]:3.0f}")
        print(f"{k:10s} " + " | ".join(cells), flush=True)
    pool.shutdown()


if __name__ == "__main__":
    main()

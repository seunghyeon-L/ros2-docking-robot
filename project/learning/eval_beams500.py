"""실물과 같은 입력(원래 빔 500개 -> 180칸)으로 정책 여러 개를 비교한다.

    .venv\\Scripts\\python.exe eval_beams500.py --set val  --models near0=runs/b500_near_s0/models/policy_C.npz ...
    .venv\\Scripts\\python.exe eval_beams500.py --set eval --models C500=models/policy_C500.npz --out results/beams500

--set val  : 고르기용 배치(씨앗 3,000,000~). 정책을 고를 때는 이것만 본다.
--set eval : 발표용 배치(씨앗 1,000,000~, rosdet_experiment.py와 같은 300개). 고른 뒤에 한 번 잰다.
--layout   : 실물 실험과 같은 자리(Gazebo backwall / backwall_clutter, 출발점 S1~S6)도 2D에서 잰다.
환경 변수 DOCK_SIM_BEAMS 없이 실행해야 예전 결과와 같은 난수·같은 배치가 된다(아래에서 확인).
"""
import argparse
import os
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CELLS = [(w, c) for w in ("near", "far") for c in ("clean", "clutter")]
BASE = {"val": 3_000_000, "eval": 1_000_000}


def _cell(args):
    from policies import make_actor
    from sim2d import rollout
    spec, wm, cnd, seeds = args
    act = make_actor(spec)
    return [rollout(s, cnd, act, wall_mode=wm) for s in seeds]


def _layout(args):
    sys.path.insert(0, os.path.join(HERE, "..", "sim_gazebo"))
    import compare_2d as C2
    spec, layout, start, seeds = args
    C2.ACTORS500["x"] = spec
    return [dict(zip(("label", "layout", "start", "seed", "status"), C2.job(("x", layout, start, s)))) for s in seeds]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    assert not os.environ.get("DOCK_SIM_BEAMS"), "DOCK_SIM_BEAMS 를 지우고 실행"
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True, help="이름=npz (이름이 fuzzy 면 실제 ROS 인식기)")
    ap.add_argument("--set", choices=BASE, default="val")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--layout", type=int, default=0, help="출발점마다 횟수 (0 = 안 함)")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    from evaluate import make_pool, summarize, write_csv
    specs = {}
    for m in a.models:
        k, _, p = m.partition("=")
        specs[k] = ("rosdet", 500) if k == "fuzzy" else ("raw500", ("student", os.path.abspath(p)))
    pool, rows, eps, lay, t0 = make_pool(a.workers), [], [], [], time.time()
    seeds = range(BASE[a.set], BASE[a.set] + a.n)
    print(f"{a.set} 배치, 칸마다 {a.n}회, 라이다 500점 입력 (2D 시뮬레이션)")
    for name, spec in specs.items():
        line = f"{name:12s}"
        for wm, cnd in CELLS:
            rr = [r for part in pool.map(_cell, [(spec, wm, cnd, seeds[i:i + 5]) for i in range(0, a.n, 5)]) for r in part]
            s = summarize(name, cnd, rr)
            rows.append(dict(policy=name, beams=500, eval_walls=wm, **{k: v for k, v in s.items() if k != "policy"}))
            eps += [dict(policy=name, eval_walls=wm, condition=cnd, seed=r["seed"], status=r["status"]) for r in rr]
            line += f"  {wm}/{cnd} {s['success']:3d} ({100 * s['success_rate']:.1f}%)"
        if a.layout:
            for lo in ("real", "real_clutter"):
                jobs = [(spec, lo, f"S{i}", range(2_000_000, 2_000_000 + a.layout)) for i in range(1, 7)]
                rr = [r for part in pool.map(_layout, jobs) for r in part]
                by = [sum(r["status"] == "success" for r in rr if r["start"] == f"S{i}") for i in range(1, 7)]
                lay.append(dict(policy=name, layout=lo, n=len(rr), success=sum(by), **{f"S{i + 1}": b for i, b in enumerate(by)}))
                line += f"  {lo} {sum(by)}/{len(rr)} {by}"
        print(f"[{time.time() - t0:6.1f}s] {line}", flush=True)
    pool.shutdown()
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        write_csv(rows, os.path.join(a.out, f"summary_{a.set}.csv"))
        write_csv(eps, os.path.join(a.out, f"episodes_{a.set}.csv"))
        if lay:
            write_csv(lay, os.path.join(a.out, "real_layout.csv"))


if __name__ == "__main__":
    main()

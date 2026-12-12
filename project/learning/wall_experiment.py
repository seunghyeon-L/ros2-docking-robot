"""벽 위치 일반화 실험 (12/12 추가). 주 결과(results/, models/의 A·A_eq·C)는 건드리지 않는다.

배경: 주 결과의 학습·평가 방은 모두 충전대가 뒷벽 앞(틈 1~25cm)에 있었다(sim2d.World wall_mode='near').
충전대를 방 가운데(모든 벽에서 1.5m 이상, wall_mode='far')에 두면 학생 정책이 크게 떨어진다는 보고가 있어
1) 기존 정책을 'far' 평가 배치에서 재고, 2) 벽을 반반 섞은 데이터('mix')로 A·C를 다시 만들어 둘 다에서 잰다.

순서:
    .venv\\Scripts\\python.exe run_all.py --wall-mode mix --out runs/wallmix --skip-perceived --no-same-data
    .venv\\Scripts\\python.exe wall_experiment.py
run_all(mix)는 주 결과와 같은 파이프라인·하이퍼파라미터·씨앗 구간을 쓰고 벽 방식만 다르다.
이 스크립트는 runs/wallmix/models/policy_{A,C}.npz 를 models/policy_{A,C}_wallmix.npz 로 복사하고,
모든 정책을 'near'·'far' 평가 배치(씨앗 1000000~, 주 결과와 같은 출발점·장애물)에서 평가한다.
결과: results/wall_generalization/ (summary.md, summary.csv, success_by_wall.png, run_info.json)
"""
import argparse
import csv
import json
import os
import shutil
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

EVAL_BASE = 1_000_000
CONDS = ("clean", "clutter")
WALLS = ("near", "far")
KO_WALL = {"near": "벽 가까이(틈 1~25cm)", "far": "벽에서 1.5m 이상"}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--mix-run", default=os.path.join(HERE, "runs", "wallmix"), help="run_all --wall-mode mix 의 --out 폴더")
    ap.add_argument("--n-eval", type=int, default=300)
    ap.add_argument("--workers", type=int, default=max(1, min(16, (os.cpu_count() or 4) - 2)))
    a = ap.parse_args()

    from evaluate import make_pool, run_parallel, summarize, write_csv
    import plots

    M = os.path.join(HERE, "models")
    R = os.path.join(HERE, "results", "wall_generalization")
    os.makedirs(R, exist_ok=True)
    for k in ("A", "C"):
        src = os.path.join(a.mix_run, "models", f"policy_{k}.npz")
        if not os.path.exists(src):
            raise SystemExit(f"{src} 가 없습니다. 먼저 run_all.py --wall-mode mix --out runs/wallmix ... 를 실행하세요.")
        shutil.copyfile(src, os.path.join(M, f"policy_{k}_wallmix.npz"))

    # (이름, 사양, 학습 데이터의 벽)
    policies = [
        ("oracle_fuzzy_lead", ("teacher", True), "-"),
        ("oracle_fuzzy_plain", ("teacher", False), "-"),
        ("fuzzy_perceived", ("perceived", True), "-"),
        ("A_bc", ("student", os.path.join(M, "policy_A_b180.npz")), "near"),
        ("A_bc_samedata", ("student", os.path.join(M, "policy_A_eq.npz")), "near"),
        ("C_dagger", ("student", os.path.join(M, "policy_C_b180.npz")), "near"),
        ("A_bc_wallmix", ("student", os.path.join(M, "policy_A_wallmix.npz")), "mix"),
        ("C_dagger_wallmix", ("student", os.path.join(M, "policy_C_wallmix.npz")), "mix"),
    ]
    T0 = time.time()
    pool = make_pool(a.workers)
    rows = []
    for wm in WALLS:
        for name, spec, train_w in policies:
            for cnd in CONDS:
                res = run_parallel(pool, "eval", spec, cnd, range(EVAL_BASE, EVAL_BASE + a.n_eval),
                                   chunk=5 if spec[0] == "perceived" else 20, opts={"wall_mode": wm})
                s = summarize(name, cnd, res)
                row = dict(policy=name, train_walls=train_w, eval_walls=wm)
                row.update({k: v for k, v in s.items() if k != "policy"})
                rows.append(row)
                print(f"[{time.time() - T0:6.1f}s] {wm:4s} {name:18s} {cnd:8s} {s['success']}/{s['n']} "
                      f"= {100 * s['success_rate']:.1f}% [{100 * s['ci_low']:.1f}, {100 * s['ci_high']:.1f}]", flush=True)
    pool.shutdown()
    elapsed = time.time() - T0

    # 주 결과와 같은지 (near 평가 배치는 주 결과와 같은 씨앗·같은 모델)
    main_sum = {(r["policy"], r["condition"]): int(r["success"])
                for r in csv.DictReader(open(os.path.join(HERE, "results", "summary.csv"), encoding="utf-8"))}
    same = [(r["policy"], r["condition"], r["success"], main_sum.get((r["policy"], r["condition"])))
            for r in rows if r["eval_walls"] == "near" and (r["policy"], r["condition"]) in main_sum]
    mismatch = [x for x in same if x[2] != x[3]]
    print(f"near 평가 = 주 결과 확인: {len(same)}개 중 다른 것 {len(mismatch)}개")

    write_csv(rows, os.path.join(R, "summary.csv"))
    _write_md(rows, os.path.join(R, "summary.md"), a.n_eval)
    _figure(rows, os.path.join(R, "success_by_wall.png"), a.n_eval, plots)
    info = dict(n_eval=a.n_eval, eval_seeds=f"{EVAL_BASE}~{EVAL_BASE + a.n_eval - 1}", eval_seconds=round(elapsed, 1),
                near_matches_main=len(mismatch) == 0, near_mismatch=mismatch)
    mi = os.path.join(a.mix_run, "results", "run_info.json")
    if os.path.exists(mi):
        d = json.load(open(mi, encoding="utf-8"))
        info["wallmix_training"] = dict(n_train_A=d.get("n_train_A"), n_train_C=d.get("n_train_C"),
                                        demo=d.get("demo"), dagger_rounds=d.get("dagger_rounds"),
                                        timing_s={k: round(v, 1) for k, v in d.get("timing", {}).items()},
                                        args={k: v for k, v in d.get("args", {}).items() if k != "out"})
    with open(os.path.join(R, "run_info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print(f"끝. 평가 {elapsed / 60:.1f}분. 결과: {R}")


def _cell(r):
    return (f"{r['success']}/{r['n']} = {100 * r['success_rate']:.1f}% "
            f"({100 * r['ci_low']:.1f}–{100 * r['ci_high']:.1f})")


def _write_md(rows, path, n):
    pols = list(dict.fromkeys(r["policy"] for r in rows))
    get = {(r["policy"], r["eval_walls"], r["condition"]): r for r in rows}
    L = [f"# 벽 위치 일반화 (평가 배치마다 n={n}, 성공률 95% Wilson 신뢰구간)", "",
         "near = 충전대가 뒷벽 앞(틈 1~25cm, 주 결과와 같은 배치). far = 충전대가 모든 벽에서 1.5m 이상.",
         "두 배치는 평가 씨앗이 같아 출발점·장애물 배치가 같고 벽만 다르다.", "",
         "| 정책 | 학습 데이터의 벽 | near 깨끗함 | near 어지러움 | far 깨끗함 | far 어지러움 |",
         "|---|---|---|---|---|---|"]
    for p in pols:
        tw = get[(p, "near", "clean")]["train_walls"]
        L.append(f"| {p} | {tw} | " + " | ".join(_cell(get[(p, w, c)]) for w in WALLS for c in CONDS) + " |")
    L += ["", "## 실패 종류 (비율)", "",
          "| 정책 | 평가 | 조건 | 충돌 | 팔 접촉 | 판 허용 밖 | 시간 초과 |", "|---|---|---|---|---|---|---|"]
    for p in pols:
        for w in WALLS:
            for c in CONDS:
                r = get[(p, w, c)]
                L.append(f"| {p} | {w} | {c} | {100 * r['collision_rate']:.1f}% | {100 * r['dock_arm_rate']:.1f}% | "
                         f"{100 * r['misaligned_rate']:.1f}% | {100 * r['timeout_rate']:.1f}% |")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def _figure(rows, path, n, plots):
    import numpy as np
    plt = plots.plt
    pols = list(dict.fromkeys(r["policy"] for r in rows))
    labels = {"oracle_fuzzy_lead": "선생\n축앞점", "oracle_fuzzy_plain": "선생\n그대로", "fuzzy_perceived": "고전\n기준선",
              "A_bc": "A", "A_bc_samedata": "A_eq", "C_dagger": "C",
              "A_bc_wallmix": "A_mix\n(벽 섞음)", "C_dagger_wallmix": "C_mix\n(벽 섞음)"}
    get = {(r["policy"], r["eval_walls"], r["condition"]): r for r in rows}
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.4), sharey=True)
    x = np.arange(len(pols))
    w = 0.38
    for ax, cnd in zip(axes, CONDS):
        for j, wm in enumerate(WALLS):
            rr = [get[(p, wm, cnd)] for p in pols]
            y = np.array([100 * r["success_rate"] for r in rr])
            lo = y - np.array([100 * r["ci_low"] for r in rr])
            hi = np.array([100 * r["ci_high"] for r in rr]) - y
            xs = x + (j - 0.5) * (w + 0.02)
            ax.bar(xs, y, w, color=plots.SERIES[j], label=KO_WALL[wm], edgecolor="white", linewidth=1)
            ax.errorbar(xs, y, yerr=[lo, hi], fmt="none", ecolor="#333333", elinewidth=1, capsize=2.5)
            for xi, yi, h in zip(xs, y, hi):
                ax.text(xi, yi + h + 1.2, f"{yi:.0f}", ha="center", va="bottom", fontsize=7, color=plots.TEXT)
        ax.axvline(5.5, color="#bbbbbb", lw=1, ls=":")
        ax.set_xticks(x)
        ax.set_xticklabels([labels.get(p, p) for p in pols], fontsize=8.5, color=plots.TEXT)
        ax.set_ylim(0, 112)
        ax.set_title(plots.COND_KO[cnd], fontsize=10, color=plots.TEXT)
        plots._style(ax)
    axes[0].set_ylabel("도킹 성공률 (%)", color=plots.TEXT)
    axes[1].legend(frameon=False, fontsize=9, loc="upper right")
    fig.suptitle(f"벽 위치에 따른 성공률 (평가 배치마다 {n}회, 오차막대 = 95% Wilson 신뢰구간). "
                 "점선 오른쪽 = 벽을 반반 섞어 다시 학습한 정책", fontsize=10.5, color=plots.TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()

"""한 번에 전부: 선생 시연 수집 -> A 학습 -> DAgger 수집·미세조정 -> C -> (같은 데이터 양의 A_eq) -> 평가 -> 그림.

    .venv\\Scripts\\python.exe run_all.py            # 기본(발표용) 크기
    .venv\\Scripts\\python.exe run_all.py --quick    # 빠른 점검 (몇 분)

결과: models/policy_A.npz, policy_C.npz (Pi용), results/summary.csv, summary.md, *.png
씨앗(seed) 구간을 나눠 학습·DAgger·평가 배치가 겹치지 않게 한다.
"""
import argparse
import json
import os
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "1")   # 병렬 작업 프로세스는 1스레드씩 (자식이 물려받음)
os.environ.setdefault("MKL_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

TRAIN_BASE, EXTRA_BASE, DAGGER_BASE, EVAL_BASE = 0, 300_000, 500_000, 1_000_000
CONDS = ("clean", "clutter")
LABELS = {
    "oracle_fuzzy_lead": "선생(정답 d·α)\n퍼지+축앞점",
    "oracle_fuzzy_plain": "선생(정답 d·α)\n퍼지 그대로",
    "fuzzy_perceived": "고전 기준선\nV자 인식+퍼지",
    "A_bc": "A\n시연만 BC",
    "A_bc_samedata": "A_eq\n시연만, C와 같은 양",
    "C_dagger": "C\nA+DAgger",
}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows 콘솔(cp949)에서 한글·기호 출력
    except AttributeError:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="작은 크기로 빠르게 끝까지")
    ap.add_argument("--n-demo", type=int, default=1000, help="조건마다 선생 시연 에피소드 수")
    ap.add_argument("--n-dagger", type=int, default=400, help="회차·조건마다 DAgger 에피소드 수")
    ap.add_argument("--rounds", type=int, default=3, help="DAgger 회차 수 (>=1)")
    ap.add_argument("--n-eval", type=int, default=300, help="정책·조건마다 평가 에피소드 수")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--ft-epochs", type=int, default=15)
    ap.add_argument("--workers", type=int, default=max(1, min(16, (os.cpu_count() or 4) - 2)))
    ap.add_argument("--skip-perceived", action="store_true", help="V자 인식 기준선 평가 생략(느림)")
    ap.add_argument("--no-same-data", action="store_true", help="A_eq(같은 데이터 양 BC) 생략")
    ap.add_argument("--seed", type=int, default=0,
                    help="학습 쪽 씨앗(시연·DAgger 배치, 신경망 초기값). 평가 배치는 바뀌지 않음")
    ap.add_argument("--out", default=HERE, help="data/, models/, results/ 를 만들 폴더 (기본: 이 폴더)")
    ap.add_argument("--wall-mode", default="near", choices=("near", "far", "mix", "rooms"),
                    help="학습 데이터(시연·DAgger·A_eq)의 벽 위치 방식 (sim2d.World). 기본 near = 주 결과")
    ap.add_argument("--eval-wall-mode", default="near", choices=("near", "far", "mix", "rooms"), help="평가 배치의 벽 위치 방식")
    a = ap.parse_args()
    if a.quick:
        a.n_demo, a.n_dagger, a.rounds, a.n_eval, a.epochs, a.ft_epochs = 120, 60, 1, 60, 15, 8

    import torch
    torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
    import plots
    from datafmt import concat, save_dataset
    from evaluate import make_pool, markdown_table, results_to_dataset, run_parallel, summarize, write_csv
    from train import export_npz, fit, group_keys
    import test_policy_numpy

    D, M, R = (os.path.join(a.out, x) for x in ("data", "models", "results"))
    off = 10_007 * a.seed  # 학습 쪽 씨앗 구간 이동 (평가 구간 EVAL_BASE~ 와는 겹치지 않음, seed <= 10)
    assert 0 <= a.seed <= 10
    for p in (D, M, R):
        os.makedirs(p, exist_ok=True)
    T0 = time.time()
    timing, info = {}, {"args": {**vars(a), "out": os.path.relpath(a.out, HERE)}}

    def log(*s):
        print(f"[{time.time() - T0:7.1f}s]", *s, flush=True)

    pool = make_pool(a.workers)
    log(f"작업 프로세스 {a.workers}개, 설정 {vars(a)}")

    # 1) 선생 시연 (정답 d, α + 퍼지 + 축 앞점 겨누기). 성공한 에피소드만 학습에 씀.
    t = time.time()
    demo_parts, demo_stats = [], {}
    for k, cnd in enumerate(CONDS):
        res = run_parallel(pool, "teacher", None, cnd, range(TRAIN_BASE + off, TRAIN_BASE + off + a.n_demo), chunk=20,
                           opts={"lead": True, "wall_mode": a.wall_mode})
        part = results_to_dataset(res, "sim_teacher", id_offset=k * 1_000_000, only_success=True)
        save_dataset(os.path.join(D, f"teacher_{cnd}.npz"), *part)
        demo_parts.append(part)
        demo_stats[cnd] = dict(episodes=len(res), success=int(sum(r["success"] for r in res)), steps=len(part[0]))
        log(f"선생 시연 {cnd}: {demo_stats[cnd]}")
    demo = concat(demo_parts)
    info["demo"] = demo_stats
    timing["collect_demo_s"] = time.time() - t

    # 2) A = 시연만 행동 복제(BC)
    t = time.time()
    hist = []
    model_A, h = fit(demo[0], demo[1], group_keys(demo[2]), epochs=a.epochs, lr=1e-3, log=log, tag="A", seed=a.seed)
    hist += h
    pA = os.path.join(M, "policy_A.npz")
    export_npz(model_A, pA)
    timing["train_A_s"] = time.time() - t
    log(f"A 저장: {pA}")

    # 3) DAgger: 학생이 운전, 선생(정답)이 방문한 장면마다 정답 명령을 붙임 -> 모은 데이터로 미세조정
    agg = demo
    cur_model, cur_path = model_A, pA
    dag_rows = []
    t = time.time()
    for rnd in range(1, a.rounds + 1):
        parts = []
        for k, cnd in enumerate(CONDS):
            seeds = range(DAGGER_BASE + off + rnd * 50_000, DAGGER_BASE + off + rnd * 50_000 + a.n_dagger)
            res = run_parallel(pool, "dagger", ("student", cur_path), cnd, seeds, chunk=20,
                               opts={"lead": True, "beta": 0.0, "wall_mode": a.wall_mode})
            part = results_to_dataset(res, "sim_dagger", id_offset=rnd * 10_000_000 + k * 1_000_000)
            save_dataset(os.path.join(D, f"dagger_r{rnd}_{cnd}.npz"), *part)
            parts.append(part)
            sr = float(np.mean([r["success"] for r in res]))
            dag_rows.append(dict(round=rnd - 1, condition=cnd, success_rate=sr, n=len(res), steps=len(part[0])))
            log(f"DAgger {rnd}회차 수집 {cnd}: 학생(이전 정책) 성공률 {sr:.3f}, 장면 {len(part[0])}개")
        agg = concat([agg] + parts)
        cur_model, h = fit(agg[0], agg[1], group_keys(agg[2]), init=cur_model, epochs=a.ft_epochs, lr=3e-4,
                           log=log, tag=f"C_r{rnd}", seed=a.seed)
        hist += h
        cur_path = os.path.join(M, f"policy_C_r{rnd}.npz")
        export_npz(cur_model, cur_path)
    pC = os.path.join(M, "policy_C.npz")
    export_npz(cur_model, pC)
    timing["dagger_s"] = time.time() - t
    info["dagger_rounds"] = dag_rows
    info["n_train_A"], info["n_train_C"] = len(demo[0]), len(agg[0])
    log(f"C 저장: {pC} (A 데이터 {len(demo[0])}장면, C 데이터 {len(agg[0])}장면)")

    # 4) A_eq: C와 같은 장면 수가 되도록 선생 시연을 더 모아 처음부터 BC (DAgger 효과 vs 데이터 양 효과 분리)
    policies = [("oracle_fuzzy_lead", ("teacher", True)), ("oracle_fuzzy_plain", ("teacher", False))]
    if not a.skip_perceived:
        policies.append(("fuzzy_perceived", ("perceived", True)))
    policies.append(("A_bc", ("student", pA)))
    if not a.no_same_data:
        t = time.time()
        need = len(agg[0]) - len(demo[0])
        steps_per_ep = max(1.0, len(demo[0]) / max(1, sum(s["success"] for s in demo_stats.values())))
        n_extra = int(need / steps_per_ep / len(CONDS) * 1.1) + 1
        parts = [demo]
        for k, cnd in enumerate(CONDS):
            res = run_parallel(pool, "teacher", None, cnd, range(EXTRA_BASE + off, EXTRA_BASE + off + n_extra), chunk=20,
                               opts={"lead": True, "wall_mode": a.wall_mode})
            parts.append(results_to_dataset(res, "sim_teacher", id_offset=5_000_000 + k * 1_000_000,
                                            only_success=True))
        eq = concat(parts)
        eq = tuple(x[: len(agg[0])] for x in eq) if len(eq[0]) > len(agg[0]) else eq
        model_eq, h = fit(eq[0], eq[1], group_keys(eq[2]), epochs=a.epochs, lr=1e-3, log=log, tag="A_eq", seed=a.seed)
        hist += h
        pEq = os.path.join(M, "policy_A_eq.npz")
        export_npz(model_eq, pEq)
        policies.append(("A_bc_samedata", ("student", pEq)))
        info["n_train_A_eq"] = len(eq[0])
        timing["A_eq_s"] = time.time() - t
        log(f"A_eq 저장: {pEq} ({len(eq[0])}장면)")
    policies.append(("C_dagger", ("student", pC)))

    # 5) 평가 (고정 씨앗, 학습과 겹치지 않음)
    t = time.time()
    rows, paths_by, ep_rows = [], {}, []
    path_seeds = [EVAL_BASE + i for i in range(3)]
    for name, spec in policies:
        for cnd in CONDS:
            res = run_parallel(pool, "eval", spec, cnd, range(EVAL_BASE, EVAL_BASE + a.n_eval),
                               chunk=5 if spec[0] == "perceived" else 20, opts={"path_seeds": path_seeds, "wall_mode": a.eval_wall_mode})
            rows.append(summarize(name, cnd, res))
            for r in res:
                ep_rows.append(dict(policy=name, condition=cnd, seed=r["seed"], status=r["status"],
                                    t=round(r["t"], 2), lat_cm=None if r["lat"] is None else round(100 * r["lat"], 2),
                                    head_deg=None if r["head"] is None else round(r["head"], 2)))
                if r["seed"] in path_seeds:
                    paths_by[(name, cnd, r["seed"])] = (r["status"], r["path"])
            rr = rows[-1]
            log(f"평가 {name:20s} {cnd:8s} 성공 {rr['success']}/{rr['n']} = {100 * rr['success_rate']:.1f}% "
                f"[{100 * rr['ci_low']:.1f}, {100 * rr['ci_high']:.1f}]")
    timing["eval_s"] = time.time() - t
    pool.shutdown()

    write_csv(rows, os.path.join(R, "summary.csv"))
    write_csv(ep_rows, os.path.join(R, "eval_episodes.csv"))
    write_csv(hist, os.path.join(R, "train_history.csv"))
    write_csv(dag_rows, os.path.join(R, "dagger_rounds.csv"))
    md = markdown_table(rows)
    with open(os.path.join(R, "summary.md"), "w", encoding="utf-8") as f:
        f.write(md + "\n")
    print(md)

    # 6) 그림
    plots.success_bars(rows, LABELS, os.path.join(R, "success_rates.png"))
    for cnd in CONDS:
        plots.trajectories(paths_by, {k: v.replace("\n", " ") for k, v in LABELS.items()}, path_seeds, cnd,
                           os.path.join(R, f"trajectories_{cnd}.png"), wall_mode=a.eval_wall_mode)
    plots.loss_curves(hist, os.path.join(R, "training_loss.png"))
    if dag_rows:
        plots.dagger_rounds(dag_rows, os.path.join(R, "dagger_rounds.png"))

    # 7) numpy == torch 확인
    ok = all(test_policy_numpy.check(p) for p in (pA, pC))
    timing["total_s"] = time.time() - T0
    info["timing"] = timing
    info["numpy_torch_match"] = ok
    with open(os.path.join(R, "run_info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    log(f"끝. 총 {timing['total_s'] / 60:.1f}분. numpy==torch: {ok}")


if __name__ == "__main__":
    main()

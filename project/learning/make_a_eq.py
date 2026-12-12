"""run_all.py 의 4단계(A_eq)만 따로: 이미 끝난 실행 폴더의 데이터와 같은 장면 수가 되게 선생 시연을 더 모아 처음부터 학습.

    $env:DOCK_SIM_BEAMS=500; .venv\\Scripts\\python.exe make_a_eq.py runs/b500_near_s0
"C가 좋아진 건 데이터가 많아서 아닌가?"를 확인하는 대조군. 씨앗 구간·계산식은 run_all.py와 같다(씨앗 0만).
"""
import glob
import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from datafmt import concat, load_dataset
    from evaluate import make_pool, results_to_dataset, run_parallel
    from run_all import CONDS, EXTRA_BASE
    from train import export_npz, fit, group_keys
    run = sys.argv[1]
    demo = concat([load_dataset(os.path.join(run, "data", f"teacher_{c}.npz")) for c in CONDS])
    n_dag = sum(len(load_dataset(p)[0]) for p in glob.glob(os.path.join(run, "data", "dagger_r*.npz")))
    n_ep = len(set(demo[2]["episode_id"].tolist()))
    n_extra = int(n_dag / (len(demo[0]) / n_ep) / len(CONDS) * 1.1) + 1
    pool, parts = make_pool(14), [demo]
    for k, c in enumerate(CONDS):
        res = run_parallel(pool, "teacher", None, c, range(EXTRA_BASE, EXTRA_BASE + n_extra), chunk=20,
                           opts={"lead": True, "wall_mode": "near"})
        parts.append(results_to_dataset(res, "sim_teacher", id_offset=5_000_000 + k * 1_000_000, only_success=True))
    pool.shutdown()
    eq = tuple(x[: len(demo[0]) + n_dag] for x in concat(parts))
    print("장면", len(demo[0]), "+ DAgger", n_dag, "-> A_eq", len(eq[0]), flush=True)
    m, _ = fit(eq[0], eq[1], group_keys(eq[2]), epochs=40, lr=1e-3, log=print, tag="A_eq", seed=0)
    out = os.path.join(run, "models", "policy_A_eq.npz")
    export_npz(m, out)
    print("저장", out)


if __name__ == "__main__":
    main()

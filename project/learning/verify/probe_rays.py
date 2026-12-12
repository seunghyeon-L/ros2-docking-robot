"""Robustness probe (not a claim check): evaluate with 3 rays per 2-deg bin (min of 3, ~540 pts/rev, closer to RPLIDAR C1)."""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")
L = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project/learning; sys.path.insert(0, L)
S = os.path.dirname(os.path.abspath(__file__))

def _init(n):
    import sim2d
    sim2d.RAYS_PER_BIN = n

def main():
    from concurrent.futures import ProcessPoolExecutor
    from evaluate import run_parallel, summarize
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    pool = ProcessPoolExecutor(max_workers=16, initializer=_init, initargs=(n,))
    M = os.path.join(L, "models")  # 읽기만 함
    pols = [("oracle_fuzzy_lead", ("teacher", True)), ("fuzzy_perceived", ("perceived", True)),
            ("A_bc", ("student", os.path.join(M, "policy_A_b180.npz"))),
            ("A_bc_samedata", ("student", os.path.join(M, "policy_A_eq.npz"))),
            ("C_dagger", ("student", os.path.join(M, "policy_C_b180.npz")))]
    t0 = time.time()
    for name, spec in pols:
        for c in ("clean", "clutter"):
            res = run_parallel(pool, "eval", spec, c, range(1_000_000, 1_000_300), chunk=5 if spec[0] == "perceived" else 20,
                               opts={"path_seeds": []})
            rr = summarize(name, c, res)
            print(f"[{time.time()-t0:5.1f}s] RAYS_PER_BIN={n} {name:18s} {c:8s} {rr['success']}/{rr['n']} = {100*rr['success_rate']:.1f}%  arm {100*rr['dock_arm_rate']:.1f}% coll {100*rr['collision_rate']:.1f}% timeout {100*rr['timeout_rate']:.1f}%", flush=True)
    pool.shutdown()

if __name__ == "__main__":
    main()

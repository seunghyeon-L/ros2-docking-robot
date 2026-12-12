import csv, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")
L = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project/learning
sys.path.insert(0, L)
S = os.path.dirname(os.path.abspath(__file__))
EVAL_BASE = 1_000_000

def main():
    from evaluate import make_pool, run_parallel, summarize, write_csv
    M = os.path.join(L, "models")  # 읽기만 함
    pols = [("oracle_fuzzy_lead", ("teacher", True)), ("oracle_fuzzy_plain", ("teacher", False)),
            ("fuzzy_perceived", ("perceived", True)),
            ("A_bc", ("student", os.path.join(M, "policy_A_b180.npz"))),
            ("A_bc_samedata", ("student", os.path.join(M, "policy_A_eq.npz"))),
            ("C_dagger", ("student", os.path.join(M, "policy_C_b180.npz")))]
    extra = sys.argv[1:]  # optional name=path extra students
    for e in extra:
        n, p = e.split("=", 1); pols.append((n, ("student", p)))
    if os.environ.get("ONLY_EXTRA"):
        pols = pols[6:]
    pool = make_pool(16)
    rows, ep = [], []
    t0 = time.time()
    for name, spec in pols:
        for cnd in ("clean", "clutter"):
            res = run_parallel(pool, "eval", spec, cnd, range(EVAL_BASE, EVAL_BASE + 300),
                               chunk=5 if spec[0] == "perceived" else 20, opts={"path_seeds": []})
            rr = summarize(name, cnd, res); rows.append(rr)
            for r in res:
                ep.append(dict(policy=name, condition=cnd, seed=r["seed"], status=r["status"], t=round(r["t"], 2)))
            print(f"[{time.time()-t0:6.1f}s] {name:20s} {cnd:8s} {rr['success']}/{rr['n']} = {100*rr['success_rate']:.1f}%", flush=True)
    pool.shutdown()
    tag = os.environ.get("TAG", "committed")
    write_csv(rows, os.path.join(S, f"summary_{tag}.csv"))
    write_csv(ep, os.path.join(S, f"episodes_{tag}.csv"))

if __name__ == "__main__":
    main()

"""Control: A + 3 rounds x 15 epochs fine-tune (lr 3e-4) on TEACHER-ONLY data with the same per-round sizes as DAgger.
Same schedule / gradient steps as C, only the data kind differs. Writes only into scratch."""
import os, sys, time, json
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")
L = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project/learning
sys.path.insert(0, L)
S = os.path.dirname(os.path.abspath(__file__))
import numpy as np

def main():
    import torch
    torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
    from datafmt import concat, load_dataset
    from evaluate import make_pool, run_parallel, results_to_dataset, summarize, write_csv
    from train import fit, export_npz, group_keys
    t0 = time.time()
    log = lambda *s: print(f"[{time.time()-t0:7.1f}s]", *s, flush=True)
    D = os.path.join(L, "data")
    demo = concat([load_dataset(os.path.join(D, f"teacher_{c}.npz")) for c in ("clean", "clutter")])
    log("demo", len(demo[0]))
    dag_sizes = {(r, c): len(load_dataset(os.path.join(D, f"dagger_r{r}_{c}.npz"))[0]) for r in (1, 2, 3) for c in ("clean", "clutter")}
    log("dagger sizes", dag_sizes)
    # 1) retrain A exactly like run_all (seed 0)
    model_A, _ = fit(demo[0], demo[1], group_keys(demo[2]), epochs=40, lr=1e-3, log=log, tag="A", seed=0)
    pA = os.path.join(S, "ctrl_policy_A_retrained.npz"); export_npz(model_A, pA)
    za, zc = np.load(pA), np.load(os.path.join(L, "models", "policy_A_b180.npz"))
    log("retrained A vs committed A max|dW1|", float(np.abs(za["W1"] - zc["W1"]).max()))
    # 2) extra teacher demos from the EXTRA range (300000..), same generator as A_eq
    pool = make_pool(16)
    extra = {}
    for k, c in enumerate(("clean", "clutter")):
        res = run_parallel(pool, "teacher", None, c, range(300_000, 301_700), chunk=20, opts={"lead": True})
        extra[c] = results_to_dataset(res, "sim_teacher", id_offset=5_000_000 + k * 1_000_000, only_success=True)
        log("extra", c, len(extra[c][0]))
    # 3) fine-tune rounds with matched sizes
    agg, cur = demo, model_A
    pos = {"clean": 0, "clutter": 0}
    hist_all = []
    for r in (1, 2, 3):
        parts = []
        for c in ("clean", "clutter"):
            n = dag_sizes[(r, c)]
            sl = slice(pos[c], pos[c] + n); pos[c] += n
            part = tuple(x[sl] for x in extra[c]); assert len(part[0]) == n, (c, len(part[0]), n)
            parts.append(part)
        agg = concat([agg] + parts)
        cur, h = fit(agg[0], agg[1], group_keys(agg[2]), init=cur, epochs=15, lr=3e-4, log=log, tag=f"ctrl_r{r}", seed=0)
        hist_all += h
        log(f"round {r} agg size {len(agg[0])}")
    pCtrl = os.path.join(S, "ctrl_policy_A_ft_demo.npz"); export_npz(cur, pCtrl)
    # 4) evaluate on the standard eval batch
    out = {}
    for name, p in (("A_retrained", pA), ("A_ft_demo_ctrl", pCtrl)):
        for c in ("clean", "clutter"):
            res = run_parallel(pool, "eval", ("student", p), c, range(1_000_000, 1_000_300), chunk=20, opts={"path_seeds": []})
            rr = summarize(name, c, res)
            out[f"{name}/{c}"] = (rr["success"], rr["n"], rr["dock_arm_rate"])
            log(f"EVAL {name} {c}: {rr['success']}/{rr['n']} arm {rr['dock_arm_rate']:.3f}")
            write_csv([dict(policy=name, condition=c, seed=x["seed"], status=x["status"]) for x in res],
                      os.path.join(S, f"ctrl_eps_{name}_{c}.csv"))
    pool.shutdown()
    json.dump(out, open(os.path.join(S, "control_result.json"), "w"), indent=1)
    write_csv(hist_all, os.path.join(S, "control_hist.csv"))

if __name__ == "__main__":
    main()

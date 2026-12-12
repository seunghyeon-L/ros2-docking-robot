"""C_real 리허설: 가짜 사람이 키보드로 끼어든 **시뮬레이션** 데이터로 finetune_real.py 의 설정을 고르고 한 번 평가한다.

실제 로봇·실제 사람의 결과가 아니다. 내일(실물)에는 세션이 하나뿐이므로, 세션(방·로봇·사람)마다 결과가 얼마나 흔들리는지를 본다.

단계 (결과: results/real_rehearsal/, 중간 기록: runs/rehearsal/):
  val  : 검증 세션(0~)과 검증 출발점 V1~V6, 검증용 무작위 배치로 설정·라벨 처리·개입 방식을 비교
  test : 고른 설정만 시험 세션(100~)에서 10/20/40 에피소드로 만들어 S1~S6 반복과 표준 near 평가 배치(1000000~)에서 한 번 평가
    .venv\\Scripts\\python.exe real_rehearsal.py val --jobs <묶음 이름>
    .venv\\Scripts\\python.exe real_rehearsal.py test
CPU를 나눠 쓰도록 낮은 우선순위, 기본 8프로세스로 돈다. 끝난 작업은 다시 하지 않고 이어서 한다.
"""
import argparse
import json
import os
import sys
import time

for _k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import rehearsal_sim as R  # noqa: E402

RUN = os.path.join(HERE, "runs", "rehearsal")
A_PATH = os.path.join(HERE, "models", "policy_A.npz")
C_SIM = os.path.join(HERE, "models", "policy_C.npz")
VAL_BASE, TEST_BASE = 2_000_000, 1_000_000        # 무작위 near 배치: 검증용 / 표준 평가 배치
CONDS = ("clean", "clutter")

# 설정 묶음 (검증에서 한 항목씩 바꿔 봄). 이름 -> (finetune 설정, 라벨 처리, 개입 방식)
OLD = dict(w_int=5.0, sim_max=100_000, epochs=8, lr=3e-4, unfold=False)
BASE = dict(human_share=0.25, sim_max=100_000, epochs=8, lr=3e-4, unfold=True)


def cfg(labels="raw", style="early-all", **kw):
    return dict(ft={**BASE, **kw}, labels=labels, style=style)


JOBS = {
    "weight": {
        "old_default(w5)": dict(ft=OLD, labels="raw", style="early-all"),
        "w5_unfold": dict(ft={**OLD, "unfold": True}, labels="raw", style="early-all"),
        "share25_folded": cfg(unfold=False),
        "share10": cfg(human_share=0.10), "share25": cfg(), "share50": cfg(human_share=0.50), "share75": cfg(human_share=0.75),
        "share50_sim20k": cfg(human_share=0.50, sim_max=20_000),
    },
    # 아래 묶음은 앞 묶음의 1등(WIN)에서 한 항목씩 바꿈
    "train": lambda: {"ep3": cfg(**{**WIN, "epochs": 3}), "ep20": cfg(**{**WIN, "epochs": 20}),
                      "lr1e-4": cfg(**{**WIN, "lr": 1e-4}), "lr1e-3": cfg(**{**WIN, "lr": 1e-3}),
                      "use_success": cfg(**{**WIN, "use_success": True})},
    "labels": lambda: {m: cfg(labels=m, **WIN) for m in ("raw", "smooth", "turn", "trim", "ok", "trim+shift", "ok+trim+shift",
                                                        "ok+trim+shift+smooth", "ok+trim+shift+turn")},
    "fuzzy": lambda: {m: cfg(labels=m, **WIN) for m in ("fuzzy", "fuzzyall")},
    "style": lambda: {m: cfg(style=m, **WIN) for m in ("early-short", "all", "short")},
}
WIN = {}   # 검증에서 고른 설정 (BASE와 다른 것만)


# ------------------------------------------------------------------ 라벨 처리
def fuzzy_labels(scan, cmd, use):
    """use 인 장면마다 스캔 한 장에서 충전대를 찾아 퍼지 명령을 정답으로. 못 찾은 장면은 뺌."""
    import math
    import dock_config as C
    from datafmt import BEAM_CENTERS_RAD, RANGE_MAX
    from rosdet import DetectorParams, aim_point, detect, dock_errors, fuzzy_dock
    P, cmd, ok = DetectorParams(), cmd.copy(), np.zeros_like(use)
    for k in np.where(use)[0]:
        r = scan[k].astype(float) * RANGE_MAX
        c = detect(BEAM_CENTERS_RAD, np.where(r < RANGE_MAX - 1e-3, r, np.inf), P)
        if c:
            d = dock_errors(c[0].x, c[0].y, c[0].yaw, C.CONTACT_X)[0]
            gx, gy = aim_point(c[0].x, c[0].y, c[0].yaw, d, True)
            cmd[k], ok[k] = fuzzy_dock(d, math.degrees(math.atan2(gy, gx))), True
    return cmd, ok


def relabel(e, mode):
    """사람 명령을 학습 정답으로 쓰기 전에 고치는 방법들 (기록은 그대로 두고 학습 때만). '+'로 이어 쓰면 차례로 적용.
    ok     : 성공(사람 판정 success_manual=1)으로 끝난 에피소드의 개입만 씀
    shift  : 사람은 0.4초쯤 전에 본 것에 반응하므로, 명령을 0.4초 앞 장면의 정답으로 옮김 (넘겨받기 직전 장면 포함)
    trim   : 손 뗀 뒤 0.5초(로봇은 서 있고 기록에만 마지막 명령이 남음)를 버림
    smooth : 앞뒤 0.3초 이동 평균 (켜고 끄는 명령 -> 부드러운 명령)
    turn   : 도는 방향만 믿음. 회전 크기는 퍼지의 '좌/우'(0.25 rad/s)
    fuzzy  : (대조용, 사람 명령이 아님) 사람이 몬 장면의 정답을 기록된 180칸 스캔 -> ROS 인식기 -> 퍼지 규칙으로 다시 붙임
    fuzzyall: 같은 방법을 모든 장면(정책이 몰던 장면 포함)에. 사람이 없어도 되는 방법"""
    for m in mode.split("+"):
        if m == "raw" or (not e["inter"].any() and m != "fuzzyall"):
            return e
        e = dict(e)
        cmd, old = e["cmd"].copy(), e["inter"]
        inter = np.zeros_like(old) if m in ("shift", "ok") else old.copy()
        if m == "ok":
            e["inter"] = old & bool(e["success"])
            continue
        if m in ("fuzzy", "fuzzyall"):
            e["cmd"], e["inter"] = fuzzy_labels(e["scan"], cmd, old if m == "fuzzy" else np.ones_like(old))
            continue
        d = np.diff(np.concatenate([[0], old.astype(int), [0]]))
        for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0]):     # 개입 한 번 = [a, b)
            c = e["cmd"][a:b]
            if m == "smooth":
                cmd[a:b] = np.stack([c[max(0, k - 3):k + 4].mean(0) for k in range(len(c))])
            elif m == "turn":
                cmd[a:b, 1] = 0.25 * np.sign(c[:, 1])
            elif m == "shift":
                a2 = max(0, a - 4)
                k = c[4 - (a - a2):] if a < 4 else c
                cmd[a2:a2 + len(k)] = k
                inter[a2:a2 + len(k)] = True
            elif m == "trim":
                if b < len(old):
                    inter[max(a, b - 5):b] = False
            else:
                raise ValueError(m)
        e["cmd"], e["inter"] = cmd, inter
    return e


# ------------------------------------------------------------------ 작업 (프로세스 안에서)
_SIM = {}


def low_priority():
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)   # BELOW_NORMAL


def _sim():
    if not _SIM:
        z = [np.load(os.path.join(RUN, f"sim_{k}.npy"), mmap_mode="r") for k in ("scan", "cmd")]
        _SIM["d"] = (z[0], z[1], None)
    return _SIM["d"]


def evaluate_policy(path, session, starts, reps, rand_base, n_rand):
    """(1) 그 세션의 방에서 출발점 반복, (2) 무작위 near 방. 스캔은 빔 500개를 180칸으로 묶은 것."""
    from policies import Student
    from rosdet import RawBinned
    from sim2d import rollout
    pol = Student(path)
    out = []
    for cnd in CONDS:
        for k in range(reps * len(starts)):
            name = list(starts)[k % len(starts)]
            e = R.run_episode(session.episode(starts[name], cnd, 500_000 + k), pol)
            w = e["cmd_sent"][:, 1]
            out.append(("start", cnd, name, k, e["status"], e["lat"], e["head"], e["time"], float(np.abs(np.diff(w)).mean())))
        act = RawBinned(pol)
        for s in range(rand_base, rand_base + n_rand):
            r = rollout(s, cnd, act)
            out.append(("random", cnd, "", s, r["status"], r["lat"], r["head"], r["t"], None))
    return out


def job(a):
    """한 작업: 세션에서 모으기(저장해 두고 다시 씀) -> 미세조정 -> 평가. 결과 파일이 있으면 건너뜀."""
    key, kind, ses_seed, n_ep, c, ev = a
    f = os.path.join(RUN, "out", key + ".json")
    if os.path.exists(f):
        return key, json.load(open(f, encoding="utf-8"))
    t0 = time.time()
    ses = R.Session(ses_seed)
    info = {}
    if kind == "policy":                 # 이미 있는 정책을 그대로 평가 (A, C_sim)
        path = c
    else:
        import finetune_real as F
        from policies import Student
        from train import export_npz
        cf = os.path.join(RUN, "col", f"s{ses_seed}_{c['style']}.npz")
        if os.path.exists(cf):
            eps = list(np.load(cf, allow_pickle=True)["eps"])
        else:
            eps = R.collect(ses, Student(A_PATH), max(40, n_ep) if ev["starts"] == "test" else n_ep, c["style"])
            tmp = cf + f".{os.getpid()}.npz"
            np.savez(tmp, eps=np.array(eps, dtype=object))
            os.replace(tmp, cf)
        use, got = [], 0                  # 앞에서부터 개입 에피소드 n_ep개까지 (10 ⊂ 20 ⊂ 40)
        for e in eps:
            if got >= n_ep:
                break
            use.append(e)
            got += bool(e["inter"].any())
        iv = [e for e in use if e["inter"].any()]
        info = dict(tries=len(use), n_inter_ep=len(iv), n_inter_rows=int(sum(e["inter"].sum() for e in iv)),
                    human_success=float(np.mean([e["success"] for e in iv])), tries_min=sum(e["time"] for e in use) / 60)
        model, st = F.finetune_episodes([relabel(e, c["labels"]) for e in use], _sim(), A_PATH, val_frac=0.0,
                                        seed=ses_seed, log=lambda *x: None, **c["ft"])
        info.update(human_share=st["human_share"], w_int=st["w_int"], ft_sec=time.time() - t0)
        path = os.path.join(RUN, "models", key + ".npz")
        export_npz(model, path)
    starts = R.TEST_STARTS if ev["starts"] == "test" else R.VAL_STARTS
    info.update(session=ses_seed, n_ep=n_ep, cfg=None if kind == "policy" else c,
                rows=evaluate_policy(path, ses, starts, ev["reps"], ev["rand_base"], ev["n_rand"]), sec=time.time() - t0)
    with open(f + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(info, fh)
    os.replace(f + ".tmp", f)
    return key, info


def prepare():
    for d in ("out", "models", "col"):
        os.makedirs(os.path.join(RUN, d), exist_ok=True)
    if not os.path.exists(os.path.join(RUN, "sim_cmd.npy")):
        from datafmt import concat, load_dataset
        s = concat([load_dataset(os.path.join(HERE, "data", f"teacher_{c}.npz")) for c in CONDS])
        np.save(os.path.join(RUN, "sim_scan.npy"), s[0])
        np.save(os.path.join(RUN, "sim_cmd.npy"), s[1])


def run(jobs, workers):
    from concurrent.futures import ProcessPoolExecutor, as_completed
    out, t0 = {}, time.time()
    with ProcessPoolExecutor(workers, initializer=low_priority) as ex:
        for k, fu in enumerate(as_completed([ex.submit(job, j) for j in jobs]), 1):
            key, r = fu.result()
            out[key] = r
            print(f"[{time.time() - t0:6.0f}s {k}/{len(jobs)}] {key}", flush=True)
    return out


def rate(rows, where, cnd=None):
    v = [r[4] == "success" for r in rows if r[0] == where and (cnd is None or r[1] == cnd)]
    return 100 * float(np.mean(v))


def val(names, sessions, n_ep, workers, tag="v2"):
    ev = dict(starts="val", reps=5, rand_base=VAL_BASE, n_rand=40)      # 정책마다 조건당 출발점 30회 + 무작위 40회
    cf = {k: v for g in names for k, v in (JOBS[g]() if callable(JOBS[g]) else JOBS[g]).items()}
    jobs = [(f"{tag}_A_s{s}", "policy", s, 0, A_PATH, ev) for s in sessions]
    jobs += [(f"{tag}_{k}_n{n_ep}_s{s}", "ft", s, n_ep, c, ev) for k, c in cf.items() for s in sessions]
    res = run(jobs, workers)
    base = {s: res[f"{tag}_A_s{s}"]["rows"] for s in sessions}
    print(f"\n검증 (세션 {list(sessions)}, 개입 에피소드 {n_ep}개). 숫자 = A 대비 성공률 차이 %p, 세션 평균 [세션마다]")
    cells = [("start", "clean"), ("start", "clutter"), ("random", "clean"), ("random", "clutter")]
    print("A 자체 성공률:", {f"{w}-{c}": round(np.mean([rate(base[s], w, c) for s in sessions]), 1) for w, c in cells})
    table = []
    for k in cf:
        d = {(w, c): [rate(res[f"{tag}_{k}_n{n_ep}_s{s}"]["rows"], w, c) - rate(base[s], w, c) for s in sessions] for w, c in cells}
        m = [np.mean(d[x]) for x in cells]
        sh = np.mean([res[f"{tag}_{k}_n{n_ep}_s{s}"]["human_share"] for s in sessions])
        table.append((np.mean(m), k))
        sv = [np.mean([d[x][i] for x in cells]) for i in range(len(sessions))]
        print(f"{k:22s} 몫 {100 * sh:3.0f}% | 출발점 {m[0]:+5.1f} {m[1]:+5.1f} | 무작위 {m[2]:+5.1f} {m[3]:+5.1f} | 평균 {np.mean(m):+5.1f} "
              f"± {np.std(sv, ddof=1) / len(sv) ** 0.5:.1f} "
              f"| 세션별 평균 {[round(np.mean([d[x][i] for x in cells])) for i in range(len(sessions))]}")
    print("순위:", [f"{k} {m:+.1f}" for m, k in sorted(table, reverse=True)])


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("val", "test"))
    ap.add_argument("--jobs", default="weight")
    ap.add_argument("--sessions", type=int, default=10)
    ap.add_argument("--n-ep", type=int, default=20)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    low_priority()
    prepare()
    if a.stage == "val":
        val(a.jobs.split(","), range(a.sessions), a.n_ep, a.workers)


if __name__ == "__main__":
    main()

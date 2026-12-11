"""병렬 실행(데이터 수집, DAgger, 평가)과 지표 계산.

평가 지표: 성공률 + 95% Wilson 신뢰구간, 평균 도킹 시간(성공한 것만), 닿았을 때 옆 어긋남·방향 오차,
충돌률(벽·장애물), 팔 접촉률, 판 접촉이지만 허용 밖 비율, 시간 초과율.
"""
import csv
import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from datafmt import concat, make_meta

STATUSES = ("success", "misaligned", "dock_arm", "collision", "timeout")


# ------------------------------------------------------------------ 병렬 작업
def _job(args):
    kind, spec, cond, seeds, opts = args
    from policies import Mixed, Student, Teacher, make_actor
    from sim2d import rollout
    out = []
    wm = opts.get("wall_mode", "near")  # 벽 위치 방식 (sim2d.World)
    if kind == "eval":
        actor = make_actor(spec)
        keep = set(opts.get("path_seeds", ()))
        for s in seeds:
            r = rollout(s, cond, actor, keep_path=s in keep, wall_mode=wm)
            r["n_lost"] = getattr(actor, "n_lost_total", 0)
            out.append(r)
    elif kind == "teacher":
        actor = Teacher(lead=opts.get("lead", True))
        for s in seeds:
            out.append(rollout(s, cond, actor, record=True, wall_mode=wm))
    elif kind == "dagger":
        teacher = Teacher(lead=opts.get("lead", True))
        actor = Mixed(Student(spec[1]), teacher, opts.get("beta", 0.0), np.random.default_rng(seeds[0]))
        for s in seeds:
            out.append(rollout(s, cond, actor, labeler=teacher, record=True, wall_mode=wm))
    else:
        raise ValueError(kind)
    return out


def run_parallel(pool, kind, spec, cond, seeds, chunk=10, opts=None):
    seeds = list(seeds)
    jobs = [(kind, spec, cond, seeds[i:i + chunk], opts or {}) for i in range(0, len(seeds), chunk)]
    out = []
    for part in pool.map(_job, jobs):
        out.extend(part)
    return out


def make_pool(workers):
    return ProcessPoolExecutor(max_workers=workers)


def results_to_dataset(results, source, id_offset=0, only_success=False):
    parts = []
    for k, r in enumerate(results):
        if only_success and not r["success"]:
            continue
        n = len(r["cmd"])
        if n == 0:
            continue
        meta = make_meta(n, id_offset + k, source, r["condition"], r["seed"], r["t_steps"])
        parts.append((r["scan"], r["cmd"], meta))
    return concat(parts)


# ------------------------------------------------------------------ 지표
def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def summarize(policy, condition, results):
    n = len(results)
    st = [r["status"] for r in results]
    k = st.count("success")
    lo, hi = wilson(k, n)
    succ_t = [r["t"] for r in results if r["success"]]
    touched = [r for r in results if r["status"] in ("success", "misaligned", "dock_arm")]
    return dict(
        policy=policy, condition=condition, n=n, success=k,
        success_rate=k / n if n else float("nan"), ci_low=lo, ci_high=hi,
        mean_time_s=float(np.mean(succ_t)) if succ_t else float("nan"),
        mean_abs_lat_cm=float(np.mean([abs(r["lat"]) * 100 for r in touched])) if touched else float("nan"),
        mean_abs_head_deg=float(np.mean([abs(r["head"]) for r in touched])) if touched else float("nan"),
        collision_rate=st.count("collision") / n, dock_arm_rate=st.count("dock_arm") / n,
        misaligned_rate=st.count("misaligned") / n, timeout_rate=st.count("timeout") / n,
    )


def write_csv(rows, path):
    keys = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})


def markdown_table(rows):
    lines = ["| 정책 | 조건 | 성공 | 성공률 (95% CI) | 평균 시간 s | 옆 어긋남 cm | 방향 오차 ° | 충돌 | 팔 접촉 | 판 허용 밖 | 시간 초과 |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['policy']} | {r['condition']} | {r['success']}/{r['n']} | "
            f"{100 * r['success_rate']:.1f}% ({100 * r['ci_low']:.1f}–{100 * r['ci_high']:.1f}) | "
            f"{r['mean_time_s']:.1f} | {r['mean_abs_lat_cm']:.2f} | {r['mean_abs_head_deg']:.1f} | "
            f"{100 * r['collision_rate']:.1f}% | {100 * r['dock_arm_rate']:.1f}% | "
            f"{100 * r['misaligned_rate']:.1f}% | {100 * r['timeout_rate']:.1f}% |")
    return "\n".join(lines)

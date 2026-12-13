"""공정한 고전 기준선: 실제 로봇이 쓰는 ROS 인식기(fuzzy_rosdet, rosdet.py)와 학생 정책 비교.

왜: 7~8장의 고전 기준선 fuzzy_perceived 는 이 폴더에서 짠 간단한 V자 인식기를 쓴다. 벽 가까이 어지러운 방에서 V자를
자주 놓쳐서, 'C가 고전보다 낫다'가 약한 인식기 때문일 수 있다.

평가 배치는 7·8장과 같다(씨앗 1000000~1000299, near/far x clean/clutter). 주 결과와 models/ 는 읽기만 한다.
라이다 입력 두 가지:
  빔 500 = 실제 /scan 처럼 원래 빔 500개. ROS 인식기는 이것을 그대로, 180칸 정책은 칸마다 최솟값으로 묶어 받음 (실제 로봇과 같음)
  빔 180 = 7·8장의 기본 스캔 (칸 가운데 빔 1개씩)

    .venv\\Scripts\\python.exe rosdet_experiment.py       # 결과: results/rosdet_baseline/
"""
import argparse
import csv
import hashlib
import json
import math
import os
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

EVAL_BASE = 1_000_000
CELLS = [(w, c) for w in ("near", "far") for c in ("clean", "clutter")]
KO_CELL = {("near", "clean"): "near 깨끗함", ("near", "clutter"): "near 어지러움",
           ("far", "clean"): "far 깨끗함", ("far", "clutter"): "far 어지러움"}
WRONG_LOCK = 0.10   # 추정한 충전대 위치가 정답에서 이보다 멀면 '엉뚱한 것을 따라감' [m]
M = os.path.join("models", "policy_{}.npz")


def policy_list():
    stu = {"A": "A_b180", "C_sim": "C_b180", "C_mix": "C_wallmix"}  # 12/12 아침에 180점으로 배운 판
    out = [("teacher", "180", ("teacher", True)),
           ("fuzzy_rosdet", "500", ("rosdet", 500)), ("fuzzy_rosdet", "180", ("rosdet", 180)),
           ("fuzzy_perceived", "180", ("perceived", True)), ("fuzzy_perceived", "500", ("raw500", ("perceived", True)))]
    for name, f in stu.items():
        spec = ("student", os.path.join(HERE, M.format(f)))
        out += [(name, "180", spec), (name, "500", ("raw500", spec))]
    return out


class Diag:
    """정책을 그대로 부르면서 인식 상태만 잰다 (명령은 바꾸지 않음)."""

    def __init__(self, actor):
        self.actor = actor
        self.inner = getattr(actor, "policy", actor)
        self.reset()

    def reset(self):
        if hasattr(self.actor, "reset"):
            self.actor.reset()
        self.steps = self.no_est = self.wrong = 0

    def _estimate(self, ep, found):
        """지금 쓰는 충전대 위치 (로봇 좌표) 또는 None."""
        p = self.inner
        if hasattr(p, "tracker"):
            return p.tracker.track[:2] if p.tracker.found(ep.t) else None
        if hasattr(p, "est"):
            if p.est is None or p.lost > p.hold_steps:
                return None
            ox, oy, oth = ep.odom
            dx, dy = p.est[0] - ox, p.est[1] - oy
            return math.cos(oth) * dx + math.sin(oth) * dy, -math.sin(oth) * dx + math.cos(oth) * dy
        return None

    def __call__(self, ep, scan):
        cmd = self.actor(ep, scan)
        self.steps += 1
        e = self._estimate(ep, True)
        if e is None:
            self.no_est += 1
        else:
            gx = math.cos(ep.th) * (-ep.x) + math.sin(ep.th) * (-ep.y)
            gy = -math.sin(ep.th) * (-ep.x) + math.cos(ep.th) * (-ep.y)
            self.wrong += math.hypot(e[0] - gx, e[1] - gy) > WRONG_LOCK
        return cmd


def _work(args):
    spec, wm, cnd, seeds = args
    from policies import make_actor
    from sim2d import rollout
    act = Diag(make_actor(spec))
    out = []
    for s in seeds:
        r = rollout(s, cnd, act, wall_mode=wm)
        r.update(steps=act.steps, lost=getattr(act.inner, "n_lost_total", None), no_est=act.no_est, wrong=act.wrong,
                 note=getattr(act.inner, "note", ""))
        out.append(r)
    return out


# ------------------------------------------------------------------ 짝 비교
def mcnemar_exact(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def paired(r1, r2):
    """같은 배치끼리 비교. b = 1만 성공, c = 2만 성공. 차이의 95% 구간은 짝 비율 차이의 Wald 식."""
    s1, s2 = {r["seed"]: r["success"] for r in r1}, {r["seed"]: r["success"] for r in r2}
    assert s1.keys() == s2.keys()
    n = len(s1)
    b = sum(s1[k] and not s2[k] for k in s1)
    c = sum(s2[k] and not s1[k] for k in s1)
    d = (b - c) / n
    h = 1.96 * math.sqrt(max(0.0, b + c - (b - c) ** 2 / n)) / n
    return dict(n=n, success_1=sum(s1.values()), success_2=sum(s2.values()), only_1=b, only_2=c,
                diff_pp=100 * d, diff_lo=100 * (d - h), diff_hi=100 * (d + h), p_mcnemar=mcnemar_exact(b, c))


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [0.0] * len(ps), 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-eval", type=int, default=300)
    ap.add_argument("--workers", type=int, default=max(1, min(16, (os.cpu_count() or 4) - 2)))
    ap.add_argument("--out", default=os.path.join(HERE, "results", "rosdet_baseline"))
    a = ap.parse_args()
    from evaluate import make_pool, summarize, write_csv
    import rosdet
    os.makedirs(a.out, exist_ok=True)
    ros = os.path.join(rosdet._ROS, "dock_robot")
    sha = {f: hashlib.sha256(open(os.path.join(ros, f), "rb").read()).hexdigest()[:12]
           for f in ("v_detector.py", "synthetic.py", "fuzzy.py", "dock_detector_node.py", "fuzzy_dock_node.py")}

    T0, res, rows = time.time(), {}, []
    seeds = list(range(EVAL_BASE, EVAL_BASE + a.n_eval))
    pool = make_pool(a.workers)
    for name, beams, spec in policy_list():
        for wm, cnd in CELLS:
            jobs = [(spec, wm, cnd, seeds[i:i + 5]) for i in range(0, len(seeds), 5)]
            rr = [r for part in pool.map(_work, jobs) for r in part]
            res[(name, beams, wm, cnd)] = rr
            s = summarize(name, cnd, rr)
            steps = sum(r["steps"] for r in rr)
            row = dict(policy=name, beams=beams, eval_walls=wm)
            row.update({k: v for k, v in s.items() if k != "policy"})
            has = rr[0]["lost"] is not None
            row.update(miss_rate=sum(r["lost"] for r in rr) / steps if has else "",
                       no_estimate_rate=sum(r["no_est"] for r in rr) / steps if has else "",
                       wrong_lock_rate=sum(r["wrong"] for r in rr) / steps if has else "")
            rows.append(row)
            print(f"[{time.time() - T0:6.1f}s] {name:16s} 빔{beams} {wm:4s} {cnd:8s} {s['success']}/{s['n']} = "
                  f"{100 * s['success_rate']:.1f}% [{100 * s['ci_low']:.1f}, {100 * s['ci_high']:.1f}]"
                  + (f"  놓침 {100 * row['miss_rate']:.1f}%" if has else ""), flush=True)
    pool.shutdown()
    elapsed = time.time() - T0

    # 선생도 실패한 배치인가 (퍼지 규칙의 한계와 인식 문제를 나눠 봄)
    for row in rows:
        key = (row["policy"], row["beams"], row["eval_walls"], row["condition"])
        tf = {r["seed"] for r in res[("teacher", "180", key[2], key[3])] if not r["success"]}
        row["fail_where_teacher_fails"] = sum(not r["success"] and r["seed"] in tf for r in res[key])

    # 짝 비교: 위 줄이 1번, ROS 기준선이 2번
    tests = []
    for label, k1, k2 in [
            ("C_sim(빔180) vs fuzzy_rosdet(빔500)", ("C_sim", "180"), ("fuzzy_rosdet", "500")),
            ("C_sim(빔500) vs fuzzy_rosdet(빔500)", ("C_sim", "500"), ("fuzzy_rosdet", "500")),
            ("C_sim(빔180) vs fuzzy_rosdet(빔180)", ("C_sim", "180"), ("fuzzy_rosdet", "180")),
            ("C_mix(빔500) vs fuzzy_rosdet(빔500)", ("C_mix", "500"), ("fuzzy_rosdet", "500")),
            ("teacher vs fuzzy_rosdet(빔500)", ("teacher", "180"), ("fuzzy_rosdet", "500")),
            ("fuzzy_perceived(빔180) vs fuzzy_rosdet(빔500)", ("fuzzy_perceived", "180"), ("fuzzy_rosdet", "500"))]:
        part = [dict(compare=label, eval_walls=w, condition=c, **paired(res[(*k1, w, c)], res[(*k2, w, c)]))
                for w, c in CELLS]
        for t, p in zip(part, holm([t["p_mcnemar"] for t in part])):
            t["p_holm4"] = p
        tests += part

    # 기존 결과와 같은지 (빔 180 정책은 8장 표와 같은 배치·같은 모델)
    old = {(r["policy"], r["eval_walls"], r["condition"]): int(r["success"]) for r in csv.DictReader(
        open(os.path.join(HERE, "results", "wall_generalization", "summary.csv"), encoding="utf-8"))}
    alias = {"teacher": "oracle_fuzzy_lead", "fuzzy_perceived": "fuzzy_perceived", "A": "A_bc", "C_sim": "C_dagger",
             "C_mix": "C_dagger_wallmix"}
    chk = [(r["policy"], r["eval_walls"], r["condition"], r["success"], old[(alias[r["policy"]], r["eval_walls"], r["condition"])])
           for r in rows if r["beams"] == "180" and r["policy"] in alias] if a.n_eval == 300 else []
    bad = [x for x in chk if x[3] != x[4]]
    print(f"8장 결과와 비교: {len(chk)}칸 중 다른 것 {len(bad)}칸")

    write_csv(rows, os.path.join(a.out, "summary.csv"))
    with open(os.path.join(a.out, "paired_tests.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(tests[0]))
        w.writeheader()
        w.writerows({k: f"{v:.4g}" if isinstance(v, float) else v for k, v in t.items()} for t in tests)
    write_csv([dict(policy=k[0], beams=k[1], eval_walls=k[2], condition=k[3], seed=r["seed"], status=r["status"],
                    t=round(r["t"], 2), steps=r["steps"], lost=r["lost"], no_est=r["no_est"], wrong=r["wrong"], note=r["note"])
               for k, rr in res.items() for r in rr], os.path.join(a.out, "episodes.csv"))
    _write_md(rows, tests, os.path.join(a.out, "summary.md"), a.n_eval)
    _figure(rows, os.path.join(a.out, "success_rosdet.png"), a.n_eval)
    with open(os.path.join(a.out, "run_info.json"), "w", encoding="utf-8") as f:
        json.dump(dict(n_eval=a.n_eval, eval_seeds=f"{seeds[0]}~{seeds[-1]}", eval_seconds=round(elapsed, 1),
                       ros_file_sha256_12=sha, wrong_lock_m=WRONG_LOCK, matches_wall_generalization=not bad,
                       mismatch=bad), f, ensure_ascii=False, indent=1)
    print(f"끝. 평가 {elapsed / 60:.1f}분. 결과: {a.out}")


def _pct(r):
    return f"{100 * r['success_rate']:.1f}% ({100 * r['ci_low']:.1f}–{100 * r['ci_high']:.1f})"


def _p(p):
    return f"{p:.1e}" if p < 0.001 else f"{p:.3f}"


def _write_md(rows, tests, path, n):
    get = {(r["policy"], r["beams"], r["eval_walls"], r["condition"]): r for r in rows}
    pols = list(dict.fromkeys((r["policy"], r["beams"]) for r in rows))
    L = [f"# 공정한 고전 기준선 fuzzy_rosdet (칸마다 n={n}, 성공률과 95% Wilson 구간)", "",
         "fuzzy_rosdet = 실제 로봇의 ROS 인식기(v_detector)와 노드 로직 + 같은 퍼지 규칙. fuzzy_perceived = 이 폴더의 간단한 인식기.",
         "빔 500 = 실제 /scan 처럼 원래 빔(180칸 정책은 칸마다 최솟값으로 묶어 받음). 빔 180 = 7·8장의 기본 스캔.", "",
         "| 정책 | 빔 | " + " | ".join(KO_CELL[c] for c in CELLS) + " |", "|---|---|" + "---|" * 4]
    L += [f"| {p} | {b} | " + " | ".join(_pct(get[(p, b, *c)]) for c in CELLS) + " |" for p, b in pols]
    L += ["", "## 짝 비교 (같은 배치, McNemar 정확 검정, 양쪽)", "",
          "차이 = 앞 - 뒤 [%p] (95% 구간). '앞만/뒤만' = 한쪽만 성공한 배치 수. Holm = 네 조건을 함께 보정한 p.", "",
          "| 비교 | 조건 | 앞 | 뒤 | 차이 %p | 앞만/뒤만 | p | p (Holm) |", "|---|---|---|---|---|---|---|---|"]
    L += [f"| {t['compare']} | {KO_CELL[(t['eval_walls'], t['condition'])]} | {t['success_1']} | {t['success_2']} | "
          f"{t['diff_pp']:+.1f} ({t['diff_lo']:+.1f}~{t['diff_hi']:+.1f}) | {t['only_1']}/{t['only_2']} | "
          f"{_p(t['p_mcnemar'])} | {_p(t['p_holm4'])} |" for t in tests]
    L += ["", "## 인식 상태 (전체 스텝 대비 %)", "",
          f"놓침 = 이번 스캔의 인식을 쓰지 못함. 추정 없음 = 유지 시간(3초)도 지나 찾는 중. 엉뚱 = 추정 위치가 정답에서 {100 * WRONG_LOCK:.0f}cm 넘게 벗어남.", "",
          "| 정책 | 빔 | 조건 | 놓침 | 추정 없음 | 엉뚱 |", "|---|---|---|---|---|---|"]
    L += [f"| {r['policy']} | {r['beams']} | {KO_CELL[(r['eval_walls'], r['condition'])]} | {100 * r['miss_rate']:.1f} | "
          f"{100 * r['no_estimate_rate']:.1f} | {100 * r['wrong_lock_rate']:.1f} |" for r in rows if r["miss_rate"] != ""]
    L += ["", "## 실패 종류 (회)", "",
          "'선생도 실패' = 같은 배치에서 정답 위치를 아는 선생(같은 퍼지 규칙)도 실패한 수.", "",
          "| 정책 | 빔 | 조건 | 실패 | 충돌 | 팔 접촉 | 판 허용 밖 | 시간 초과 | 그중 선생도 실패 |", "|---|---|---|---|---|---|---|---|---|"]
    L += [f"| {r['policy']} | {r['beams']} | {KO_CELL[(r['eval_walls'], r['condition'])]} | {r['n'] - r['success']} | "
          + " | ".join(str(round(r[k] * r["n"])) for k in ("collision_rate", "dock_arm_rate", "misaligned_rate", "timeout_rate"))
          + f" | {r['fail_where_teacher_fails']} |" for r in rows]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def _figure(rows, path, n, show=None, title=None):
    import numpy as np
    import plots
    plt = plots.plt
    show = show or [("fuzzy_perceived", "180", "간단한 인식기\n+퍼지"), ("fuzzy_rosdet", "500", "ROS 인식기\n+퍼지"),
                    ("A", "180", "A"), ("C_sim", "180", "C_sim"), ("C_mix", "180", "C_mix\n(벽 섞음)")]
    get = {(r["policy"], r["beams"], r["eval_walls"], r["condition"]): r for r in rows}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    x, w = np.arange(len(show)), 0.38
    for ax, cnd in zip(axes, ("clean", "clutter")):
        for j, (wm, lab) in enumerate((("near", "벽 가까이(틈 1~25cm)"), ("far", "벽에서 1.5m 이상"))):
            rr = [get[(p, b, wm, cnd)] for p, b, _ in show]
            y = np.array([100 * r["success_rate"] for r in rr])
            lo, hi = y - [100 * r["ci_low"] for r in rr], np.array([100 * r["ci_high"] for r in rr]) - y
            xs = x + (j - 0.5) * (w + 0.02)
            ax.bar(xs, y, w, color=("#4A4A4A", "#CFCFCF")[j], label=lab, edgecolor="#4A4A4A", linewidth=.8)   # 단색
            ax.errorbar(xs, y, yerr=[lo, hi], fmt="none", ecolor="#333333", elinewidth=1, capsize=2.5)
            for xi, yi, h in zip(xs, y, hi):
                ax.text(xi, yi + h + 1.2, f"{yi:.0f}", ha="center", va="bottom", fontsize=8, color=plots.TEXT)
        ax.axvline(1.5, color="#bbbbbb", lw=1, ls=":")
        ax.set_xticks(x)
        ax.set_xticklabels([s[2] for s in show], fontsize=9, color=plots.TEXT)
        ax.set_ylim(0, 118)
        ax.set_yticks(range(0, 101, 20))
        ax.set_title(plots.COND_KO[cnd], fontsize=10, color=plots.TEXT)
        plots._style(ax)
    axes[0].set_ylabel("도킹 성공률 (%)", color=plots.TEXT)
    axes[1].legend(frameon=False, fontsize=8.5, loc="upper right", ncol=2)
    fig.suptitle(title or f"고전 방식(점선 왼쪽)과 학습 정책 (2D 시뮬레이션, 칸마다 {n}회, 오차막대 = 95% Wilson 구간)\n"
                 "ROS 인식기는 원래 빔 500개, 나머지는 180칸 스캔", fontsize=10, color=plots.TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()

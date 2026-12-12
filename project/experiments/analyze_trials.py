"""실물 도킹 실험 결과 정리 (README 10-3, 10-4).

입력: 기록지 CSV 여러 개(make_schedule.py로 만든 schedule_*.csv에 결과를 채운 것, 또는
      Pi의 episode_recorder가 쓴 요약 CSV). 칸 이름은 영어/한국어 몇 가지를 받아 줌.
출력: summary.md(발표용 표), summary.csv, success_rates.png(matplotlib가 있으면)
사용: python analyze_trials.py schedule_clean.csv schedule_clutter.csv [--out results_real]

정직하게: 성공률에는 항상 95% 신뢰구간(Wilson)을 붙임. 횟수가 적으면 구간이 넓게 나옴(README 10-2).
방식끼리의 차이는 Fisher 정확검정 p값으로 보조 표시(scipy가 있을 때).
"""
import argparse
import csv
import math
import os
from collections import defaultdict

ALIASES = {
    "controller": ["controller", "방식", "policy", "mode"],
    "condition": ["condition", "조건", "env"],
    "success": ["success_manual", "success", "성공", "result", "결과"],
    "time_s": ["time_s", "time_to_dock", "시간", "time"],
    "collision": ["collision", "충돌"],
    "interventions": ["interventions", "개입", "intervention_count"],
    "failure_cause": ["failure_cause", "실패원인", "실패 원인", "cause"],
    "start_id": ["start_id", "출발점", "start", "start_pose"],
}
TRUE = {"1", "true", "t", "y", "yes", "o", "성공", "s", "success"}
FALSE = {"0", "false", "f", "n", "no", "x", "실패", "fail", "failure"}
ORDER_CTRL = ["fuzzy", "policy_A", "policy_C", "policy_C_real"]
LABEL = {"fuzzy": "퍼지(고전)", "policy_A": "A(시뮬만)", "policy_C": "C_sim(시뮬 자동 교정)",
         "policy_C_real": "C_real(실물 사람 개입)",
         "clean": "깨끗함", "clutter": "어지러움"}


def pick(row, key):
    for k in ALIASES[key]:
        for col in row:
            if col and col.strip().lower() == k.lower():
                v = row[col]
                return v.strip() if isinstance(v, str) else v
    return ""


def to_bool(v):
    v = (v or "").strip().lower()
    if v in TRUE:
        return True
    if v in FALSE:
        return False
    return None


def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, min(p, max(0.0, c - h)), max(p, min(1.0, c + h))  # 6/6처럼 끝에 있을 때 반올림 오차로 구간이 p를 벗어나지 않게


def fisher_p(k1, n1, k2, n2):
    try:
        from scipy.stats import fisher_exact
        return fisher_exact([[k1, n1 - k1], [k2, n2 - k2]])[1]
    except Exception:
        return None


def read_csv(path):
    """utf-8(BOM 있든 없든) 또는 한국어 엑셀이 저장한 cp949."""
    for enc in ("utf-8-sig", "cp949"):
        try:
            with open(path, encoding=enc, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"{path}: 글자 형식을 읽을 수 없음(utf-8, cp949 아님)")


def redo_notes(path):
    """episodes.csv에서 평가용(S*) 시도 중 버리고 다시 한 횟수와 이유. 발표에 같이 적는다(좋은 것만 골랐는지 보이게)."""
    n = defaultdict(lambda: defaultdict(int))
    for r in read_csv(path):
        if (r.get("start_pose") or "").upper().startswith("S") and (r.get("result") or "").strip().lower() == "abort":
            n[r.get("controller") or "?"][(r.get("failure_cause") or "이유 없음").strip()] += 1
    if not n:
        return ["평가 시도 중 버리고 다시 한 것: 0회"]
    return ["평가 시도 중 버리고 다시 한 것 — " + "; ".join(
        f"{LABEL.get(c, c)} {sum(w.values())}회({', '.join(f'{k} {v}' for k, v in w.items())})" for c, w in sorted(n.items()))]


def load(paths):
    """평가에 넣을 시도만 고른다. 뺀 것은 이유별로 세어서 보여 준다(조용히 빠지면 성공률이 왜곡됨)."""
    rows, skipped, scales = [], defaultdict(list), set()
    for p in paths:
        for i, r in enumerate(read_csv(p), 1):
                tag = f"{os.path.basename(p)} {i}번째 줄"
                start = pick(r, "start_id")
                result = (r.get("result") or "").strip().lower()
                if start.upper().startswith("T"):
                    skipped["개입 데이터용 출발점(T1~T5) — 평가 아님"].append(tag)
                    continue
                if result == "abort":
                    skipped["abort(버린 시도)"].append(tag)
                    continue
                s = to_bool(pick(r, "success"))
                if s is None:
                    if result == "contact":
                        skipped["**접점은 닿았는데 success_manual이 빈칸 — 자·각도기로 재서 1/0을 적어야 함**"].append(tag)
                    else:
                        skipped["아직 안 한 시도(빈칸)"].append(tag)
                    continue
                cause = pick(r, "failure_cause")
                inter = to_float(pick(r, "interventions")) or 0.0
                if s and inter > 0:  # 사람이 운전한 성공은 자율 도킹 성공이 아님 (실험_절차.md 2장)
                    s, cause = False, "사람 개입(자율 성공 아님)"
                for part in (r.get("mode") or "").split():
                    if part.startswith("speed_scale="):
                        scales.add(part.split("=", 1)[1])
                rows.append(dict(controller=pick(r, "controller") or "?", condition=pick(r, "condition") or "?",
                                 success=s, time_s=to_float(pick(r, "time_s")),
                                 collision=(None if not any((c or "").strip().lower() in ALIASES["collision"] for c in r)
                                            else bool(to_bool(pick(r, "collision")))),
                                 interventions=inter, failure_cause=cause, start_id=start,
                                 source=os.path.basename(p)))
    notes = [f"{why}: {len(t)}회" + (f" ({', '.join(t[:5])}{' …' if len(t) > 5 else ''})" if "**" in why else "")
             for why, t in skipped.items()]
    if len(scales) > 1:
        notes.append(f"**speed_scale이 섞여 있음({', '.join(sorted(scales))}) — 같은 값끼리만 비교해야 함**")
    unknown = sorted({r["controller"] for r in rows} - set(ORDER_CTRL))
    if unknown:
        notes.append(f"**모르는 방식 이름: {', '.join(unknown)} (쓸 수 있는 이름: {', '.join(ORDER_CTRL)})**")
    return rows, notes


def summarize(rows):
    g = defaultdict(list)
    for r in rows:
        g[(r["condition"], r["controller"])].append(r)
    out = []
    for (cond, ctrl), rs in sorted(g.items(), key=lambda kv: (kv[0][0], ORDER_CTRL.index(kv[0][1]) if kv[0][1] in ORDER_CTRL else 99)):
        n = len(rs)
        k = sum(r["success"] for r in rs)
        p, lo, hi = wilson(k, n)
        ts = sorted(r["time_s"] for r in rs if r["success"] and r["time_s"] is not None)
        causes = defaultdict(int)
        for r in rs:
            if not r["success"]:
                causes[r["failure_cause"] or "미기록"] += 1
        out.append(dict(condition=cond, controller=ctrl, n=n, success=k, rate=p, ci_low=lo, ci_high=hi,
                        time_mean=(sum(ts) / len(ts)) if ts else None, time_median=(ts[len(ts) // 2] if ts else None),
                        collisions=("–" if all(r["collision"] is None for r in rs) else sum(bool(r["collision"]) for r in rs)),
                        interventions=sum(r["interventions"] for r in rs),
                        failure_causes="; ".join(f"{c} {v}" for c, v in sorted(causes.items(), key=lambda x: -x[1]))))
    return out


def fmt_pct(x):
    return "-" if x is None or x != x else f"{100 * x:.0f}%"


def write_md(summary, path, notes=()):
    lines = ["# 실물 도킹 실험 결과 (자동 생성: analyze_trials.py)", "",
             "| 조건 | 방식 | 횟수 | 성공 | 성공률 [95% 신뢰구간] | 성공 시 평균 시간 | 충돌 | 실패 원인 |",
             "|---|---|---:|---:|---|---:|---:|---|"]
    for s in summary:
        t = f"{s['time_mean']:.1f}초" if s["time_mean"] is not None else "-"
        lines.append(f"| {LABEL.get(s['condition'], s['condition'])} | {LABEL.get(s['controller'], s['controller'])} | {s['n']} | {s['success']} | "
                     f"{fmt_pct(s['rate'])} [{fmt_pct(s['ci_low'])}, {fmt_pct(s['ci_high'])}] | {t} | {s['collisions']} | {s['failure_causes'] or '-'} |")
    lines += ["", "## 방식끼리 차이 (Fisher 정확검정, 보조 지표)", ""]
    by = {(s["condition"], s["controller"]): s for s in summary}
    conds = sorted({s["condition"] for s in summary})
    any_p = False
    for c in conds:
        for a, b in [("fuzzy", "policy_A"), ("fuzzy", "policy_C_real"), ("policy_A", "policy_C_real"),
                     ("fuzzy", "policy_C"), ("policy_A", "policy_C"), ("policy_C", "policy_C_real")]:
            if (c, a) in by and (c, b) in by:
                sa, sb = by[(c, a)], by[(c, b)]
                p = fisher_p(sa["success"], sa["n"], sb["success"], sb["n"])
                if p is not None:
                    any_p = True
                    lines.append(f"- {LABEL.get(c, c)}: {LABEL.get(a, a)} {sa['success']}/{sa['n']} vs {LABEL.get(b, b)} {sb['success']}/{sb['n']} → p = {p:.3f}")
    if not any_p:
        lines.append("- (scipy가 없거나 비교할 쌍이 없음)")
    lines += ["", "- 성공률 구간은 Wilson 95% 신뢰구간. 횟수가 적으면 넓다(README 10-2).",
              "- p값은 '두 방식의 실제 성공률이 같다고 가정할 때, 이만큼 이상 차이가 우연히 나올 확률'. 0.05보다 크면 '차이가 있다고 말하기 어렵다'로 읽는다. 비교를 여러 번 하면 우연히 0.05 아래가 나올 확률도 커진다."]
    if notes:
        lines += ["", "## 뺀 시도와 주의", ""] + [f"- {x}" for x in notes]
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")


def plot(summary, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import font_manager
    except Exception:
        print("matplotlib 없음 → 그림은 건너뜀 (project/learning/.venv 의 python으로 돌리면 됨)")
        return
    for name in ("Malgun Gothic", "NanumGothic", "AppleGothic"):
        if any(name == f.name for f in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False
    conds = [c for c in ("clean", "clutter") if any(s["condition"] == c for s in summary)] or sorted({s["condition"] for s in summary})
    ctrls = [c for c in ORDER_CTRL if any(s["controller"] == c for s in summary)]
    by = {(s["condition"], s["controller"]): s for s in summary}
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=200)
    w = 0.8 / max(1, len(ctrls))
    colors = {"fuzzy": "#7a7a7a", "policy_A": "#4C78A8", "policy_C": "#F58518", "policy_C_real": "#54A24B"}
    for i, c in enumerate(ctrls):
        xs, ys, el, eh = [], [], [], []
        for j, cond in enumerate(conds):
            s = by.get((cond, c))
            if not s:
                continue
            xs.append(j + (i - (len(ctrls) - 1) / 2) * w)
            ys.append(100 * s["rate"]); el.append(100 * (s["rate"] - s["ci_low"])); eh.append(100 * (s["ci_high"] - s["rate"]))
            ax.text(xs[-1], 100 * s["ci_high"] + 2, f"{s['success']}/{s['n']}", ha="center", fontsize=8)
        ax.bar(xs, ys, w * 0.95, yerr=[el, eh], capsize=4, label=LABEL.get(c, c), color=colors.get(c))
    ax.set_xticks(range(len(conds)))
    ax.set_xticklabels([LABEL.get(c, c) for c in conds])
    ax.set_ylim(0, 112)
    ax.set_ylabel("도킹 성공률 (%)")
    ax.set_title("실물 로봇 도킹 성공률 (막대 = 95% 신뢰구간)")
    ax.legend(frameon=False, ncol=len(ctrls), loc="upper center", bbox_to_anchor=(0.5, -0.08))
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path)
    print("그림:", path)


def main():
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # 파일·파이프로 보낼 때 한글이 깨져 멈추지 않게
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="+")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "results_real"))
    ap.add_argument("--episodes", help="Pi의 episodes.csv. 버리고 다시 한 횟수를 표 아래에 적음")
    a = ap.parse_args()
    rows, notes = load(a.csv)
    if a.episodes:
        notes += redo_notes(a.episodes)
    if not rows:
        print("평가에 쓸 시도가 없음")
        print("\n".join("- " + x for x in notes))
        return
    os.makedirs(a.out, exist_ok=True)
    summary = summarize(rows)
    with open(os.path.join(a.out, "summary.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    write_md(summary, os.path.join(a.out, "summary.md"), notes)
    plot(summary, os.path.join(a.out, "success_rates.png"))
    print(open(os.path.join(a.out, "summary.md"), encoding="utf-8").read())


if __name__ == "__main__":
    main()

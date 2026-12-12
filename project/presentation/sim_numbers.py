"""발표·보고서에 쓰는 2D 시뮬레이션 숫자를 결과 파일에서 바로 읽음 (손으로 옮기지 않기).

출처: project/learning/results/beams500/summary_eval.csv (라이다 500점 입력, 칸마다 300회, eval_beams500.py)
      선생(정답 위치)은 라이다를 쓰지 않으므로 results/rosdet_baseline/summary.csv 의 값.
    python sim_numbers.py          # 표(markdown) 출력
    python sim_numbers.py --fig    # figs/sim_success_500.png
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEARN = HERE.parent / "learning"
CELLS = [("near", "clean"), ("near", "clutter"), ("far", "clean"), ("far", "clutter")]
KO = {"teacher": "선생 (정답 위치, 참고용 상한)", "fuzzy": "고전 (V자 인식 + 퍼지)",
      "A": "A 시연만 · 한 종류 방", "C_sim": "C_sim 교정 · 한 종류 방",
      "A_rooms": "A 시연만 · 여러 방", "C_rooms": "C_sim 교정 · 여러 방"}


def _read(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


ROWS = {(r["policy"], r["eval_walls"], r["condition"]): r for r in _read(LEARN / "results/beams500/summary_eval.csv")}
ROWS.update({("teacher", r["eval_walls"], r["condition"]): r
             for r in _read(LEARN / "results/rosdet_baseline/summary.csv") if r["policy"] == "teacher"})


def pct(pol, wall, cnd, digits=1):
    return f"{100 * float(ROWS[pol, wall, cnd]['success_rate']):.{digits}f}%"


def ci(pol, wall, cnd):
    r = ROWS[pol, wall, cnd]
    return f"{100 * float(r['ci_low']):.1f}–{100 * float(r['ci_high']):.1f}"


def diff(a, b, wall, cnd):
    """a - b [%p], 반올림한 정수에 부호."""
    d = 100 * (float(ROWS[a, wall, cnd]["success_rate"]) - float(ROWS[b, wall, cnd]["success_rate"]))
    return f"{d:+.0f}%p".replace("-", "−")


def pair(pol, wall, digits=1):
    return f"{pct(pol, wall, 'clean', digits)} / {pct(pol, wall, 'clutter', digits)}"


def layout(pol, lay="real_clutter"):
    """실물 실험과 같은 자리(출발점 S1~S6, 물건 3개)에서의 성공 수 '300번 중 171번'."""
    r = next(r for r in _read(LEARN / "results/beams500/real_layout.csv") if r["policy"] == pol and r["layout"] == lay)
    return f"{r['n']}번 중 {r['success']}번"


def table_md(with_ci=True):
    L = ["| 정책 | 벽 가까이 깨끗함 | 벽 가까이 어지러움 | 벽 멀리 깨끗함 | 벽 멀리 어지러움 |", "|---|---|---|---|---|"]
    for k, ko in KO.items():
        L.append(f"| {ko} | " + " | ".join(pct(k, *c) + (f" ({ci(k, *c)})" if with_ci else "") for c in CELLS) + " |")
    return "\n".join(L)


def figure(path):
    sys.path.insert(0, str(LEARN))
    from rosdet_experiment import _figure
    rows = [dict(policy=p, beams="500", eval_walls=w, condition=c, **{k: float(r[k]) for k in ("success_rate", "ci_low", "ci_high")})
            for (p, w, c), r in ROWS.items()]
    _figure(rows, str(path), 300, show=[("teacher", "500", "선생\n(상한)"), ("fuzzy", "500", "고전\n(퍼지)"),
                                        ("A", "500", "A\n(한 종류 방)"), ("C_sim", "500", "C_sim\n(한 종류 방)"),
                                        ("A_rooms", "500", "A\n(여러 방)"),
                                        ("C_rooms", "500", "C_sim\n(여러 방)")],
            title="도킹 성공률: 사람이 쓴 규칙(점선 왼쪽)과 학습 정책\n2D 시뮬레이션, 칸마다 300회, 오차막대 = 95% 구간, 라이다 500점 입력")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(table_md())
    if "--fig" in sys.argv:
        figure(HERE / "figs" / "sim_success_500.png")

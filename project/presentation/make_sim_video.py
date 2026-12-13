"""시연 영상에 넣을 2차원 시뮬레이션 비교 장면 (고전 / 정책 A / 정책 C 를 같은 출발점에서 나란히).

    ..\\learning\\.venv\\Scripts\\python.exe make_sim_video.py [--n 6] [--speed 4] [--out 파일.mp4]

- 발표용 평가 배치(씨앗 1,000,000부터, 어지러움, 벽 가까이)를 **앞에서부터 차례로** 쓴다. 잘 된 것만 고르지 않는다.
- 다시 돌린 결과가 results/beams500/episodes_eval.csv 와 다르면 멈춘다.
- 끝에는 300번 전체 결과를 붙인다(앞 몇 번만 보고 순위를 오해하지 않게).
- 화면에 '2차원 시뮬레이션(실물 아님)'과 배속을 항상 적는다.
"""
import argparse
import csv
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LEARN = HERE.parent / "learning"
sys.path[:0] = [str(LEARN), str(HERE)]
import diagram_style  # noqa: E402,F401  (글꼴 설정)
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402

import dock_config as C  # noqa: E402
from policies import make_actor  # noqa: E402
from sim2d import CTRL_DT, World, draw_world, rollout  # noqa: E402

BASE, COND, WALL = 1_000_000, "clutter", "near"
MODELS = LEARN / "models"
PANELS = [  # (결과 파일의 이름, 화면 이름, 정책)
    ("fuzzy", "고전 방식 (V자 인식 + 퍼지)", ("rosdet", 500)),
    ("A_rooms", "학습 A (시연만)", ("raw500", ("student", str(MODELS / "policy_A.npz")))),
    ("C_rooms", "학습 C (고쳐서 다시 배움)", ("raw500", ("student", str(MODELS / "policy_C.npz")))),
]
KO = {"success": "성공", "misaligned": "실패: 비뚤게 닿음", "dock_arm": "실패: 날개에 닿음",
      "collision": "실패: 부딪힘", "timeout": "실패: 시간 초과"}
GOOD, BAD, INK, SUB = "#137333", "#B3261E", "#202124", "#4B5563"


def recorded():
    with open(LEARN / "results/beams500/episodes_eval.csv", encoding="utf-8") as f:
        return {(r["policy"], int(r["seed"])): r["status"] for r in csv.DictReader(f)
                if r["eval_walls"] == WALL and r["condition"] == COND}


def totals():
    with open(LEARN / "results/beams500/summary_eval.csv", encoding="utf-8") as f:
        return {r["policy"]: (int(r["success"]), int(r["n"]), float(r["ci_low"]), float(r["ci_high"]))
                for r in csv.DictReader(f) if r["eval_walls"] == WALL and r["condition"] == COND}


def end_card(W, H, n):
    """앞 몇 번만 보면 순위를 오해할 수 있어, 전체 평가 결과를 마지막에 보여 준다."""
    tot = totals()
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    fig.text(0.06, 0.88, f"{tot['fuzzy'][1]}번 모두 돌린 결과 (물건이 있는 방)", fontsize=38, weight="bold", color=INK, va="center")
    fig.text(0.94, 0.88, "2차원 시뮬레이션 (실물 아님)", fontsize=22, color=BAD, ha="right", va="center")
    ax = fig.add_axes([0.30, 0.30, 0.48, 0.46])
    for i, (name, label, _) in enumerate(PANELS):
        k, m, lo, hi = tot[name]
        ax.barh(-i, 100 * k / m, height=0.5, color="#1A56C4")
        ax.plot([100 * lo, 100 * hi], [-i, -i], color=INK, lw=3)
        ax.text(-2, -i, label, fontsize=22, color=INK, ha="right", va="center")
        ax.text(100 * hi + 2, -i, f"{100 * k / m:.1f}%", fontsize=30, weight="bold", color=INK, va="center")
    ax.set(xlim=(0, 100), ylim=(-2.6, 0.6), xticks=[], yticks=[])
    for sp in ax.spines.values():
        sp.set_visible(False)
    fig.text(0.06, 0.19, "고쳐서 다시 배운 C는 시연만 배운 A보다 크게 나아졌지만, 고전 방식을 이기지는 못함", fontsize=24, color=INK, va="center")
    fig.text(0.06, 0.12, f"검은 선 = 95% 신뢰구간. 앞의 {n}번은 장면을 보여 주려는 것이라 방식끼리 비교하는 근거가 아님", fontsize=18, color=SUB, va="center")
    fig.canvas.draw()
    buf = bytes(fig.canvas.buffer_rgba())
    plt.close(fig)
    return buf


def outline(x, y, th):
    c, s = np.cos(th), np.sin(th)
    for x0, x1, y0, y1 in C.FOOTPRINT_RECTS:
        p = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
        yield p @ np.array([[c, s], [-s, c]]) + [x, y]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--speed", type=int, default=4, help="배속")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--out", default=str(HERE.parents[1] / "submit/영상/시뮬레이션_비교.mp4"))
    a = ap.parse_args()
    rec, runs = recorded(), {}
    for name, _, spec in PANELS:
        actor = make_actor(spec)
        for s in range(BASE, BASE + a.n):
            r = rollout(s, COND, actor, keep_path=True, wall_mode=WALL)
            if r["status"] != rec[(name, s)]:
                sys.exit(f"기록과 다름: {name} {s} 지금 {r['status']} / 기록 {rec[(name, s)]}")
            runs[(name, s)] = r
    print(f"{len(runs)}개 장면이 저장된 평가 기록과 같음")

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    W, H = 1920, 1080
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                           "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                           "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    wins, frames = {n: 0 for n, _, _ in PANELS}, 0
    for k in range(a.n):
        s = BASE + k
        fig, axes = plt.subplots(1, 3, figsize=(W / 100, H / 100), dpi=100)
        fig.subplots_adjust(left=0.02, right=0.98, top=0.80, bottom=0.17, wspace=0.04)
        fig.text(0.02, 0.945, "같은 출발점에서 세 방식 비교", fontsize=30, weight="bold", color=INK, va="center")
        fig.text(0.98, 0.945, f"2차원 시뮬레이션 (실물 아님) · {a.speed}배속", fontsize=22, color=BAD, ha="right", va="center")
        fig.text(0.02, 0.035, f"평가 배치 300개 중 앞에서부터 {a.n}개를 차례로 보여 줌 ({k + 1}/{a.n}) · 물건이 있는 방 · "
                 "주황 = 접점판, 검정 = 충전대 날개, 갈색 = 물건", fontsize=17, color=SUB, va="center")
        art = []
        for ax, (name, label, _) in zip(axes, PANELS):
            draw_world(ax, World(s, COND, WALL))
            ax.set(xlim=(-0.32, 1.42), ylim=(-0.87, 0.87), xticks=[], yticks=[], aspect="equal")
            for sp in ax.spines.values():
                sp.set_color("#cccccc")
            ax.set_title(label, fontsize=22, color=INK, pad=12)
            line, = ax.plot([], [], color="#1A56C4", lw=2.5, zorder=3)
            body = [ax.add_patch(Polygon(np.zeros((4, 2)), color="#1A56C4", alpha=0.85, lw=0, zorder=4))
                    for _ in C.FOOTPRINT_RECTS]
            txt = ax.text(0.5, -0.035, "", transform=ax.transAxes, fontsize=22, weight="bold", ha="center", va="top")
            art.append((line, body, txt))
        last = max(len(runs[(n, s)]["path"]) for n, _, _ in PANELS)
        step = a.speed / a.fps / CTRL_DT                       # 화면 한 장에 지나가는 제어 주기 수
        idx = list(np.arange(0, last, step)) + [last] * int(a.fps * 1.5)
        before, done = dict(wins), set()
        for i in idx:
            for (name, _, _), (line, body, txt) in zip(PANELS, art):
                r = runs[(name, s)]
                p = r["path"]
                j = min(int(i), len(p) - 1)
                q = p[:j + 1]
                line.set_data(q[:, 0] + C.CONTACT_X * np.cos(q[:, 2]), q[:, 1] + C.CONTACT_X * np.sin(q[:, 2]))
                for poly, xy in zip(body, outline(*p[j])):
                    poly.set_xy(xy)
                if j == len(p) - 1:
                    if name not in done:
                        done.add(name)
                        wins[name] = before[name] + r["success"]
                    txt.set_text(f"{KO[r['status']]}   ({wins[name]}/{k + 1})")
                    txt.set_color(GOOD if r["success"] else BAD)
                else:
                    txt.set_text(f"{j * CTRL_DT:.1f}초")
                    txt.set_color(SUB)
            fig.canvas.draw()
            ff.stdin.write(fig.canvas.buffer_rgba())
            frames += 1
        plt.close(fig)
        print(f"{k + 1}/{a.n} 씨앗 {s}: " + ", ".join(f"{n} {runs[(n, s)]['status']}" for n, _, _ in PANELS), flush=True)
    card = end_card(W, H, a.n)
    for _ in range(a.fps * 6):
        ff.stdin.write(card)
        frames += 1
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg 실패")
    print(f"{out} ({frames / a.fps:.0f}초)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""논문 형식(2단, 한 단 폭 67mm) 보고서용 작은 그림. 실제 인쇄 크기에서 글자가 7pt 아래로 내려가지 않게 그린다.

    python project/presentation/make_paper_figs.py     -> figs/paper_*.png
막대 숫자는 결과 파일에서 읽는다(sim_numbers.py).
"""
import math

import diagram_style as D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

import sim_numbers as N

plt = D.plt
W = 2.64                                            # 67mm
INK, SUB = D.INK, D.SUB


def canvas(h):
    fig = plt.figure(figsize=(W, h), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 67)
    ax.set_ylim(0, h * 25.4)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, kind, title, sub="", fs=7.6):
    f, e = D.PAL[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=f, ec=e, lw=0.9))
    n = sub.count("\n") + 1 if sub else 0
    ax.text(x + w / 2, y + h / 2 + (1.55 * n if sub else 0), title, ha="center", va="center", fontsize=fs, weight="bold", color=e)
    if sub:
        ax.text(x + w / 2, y + h / 2 - 1.75, sub, ha="center", va="center", fontsize=6.9, color=INK, linespacing=1.15)


def arrow(ax, a, b, color=INK, style="-|>", cs="arc3", lw=1.1):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=8, color=color, lw=lw, connectionstyle=cs, shrinkA=0, shrinkB=0))


def save(fig, name):
    fig.savefig(D.OUT / name, dpi=500, facecolor="white")
    plt.close(fig)


def system():
    fig, ax = canvas(3.05)
    f, e = D.PAL["pi"]
    ax.add_patch(FancyBboxPatch((1.5, 30.5), 64, 33, boxstyle="round,pad=0,rounding_size=1.5", fc="none", ec=e, lw=0.9, ls=(0, (3, 2))))
    ax.text(30.5, 65.2, "Raspberry Pi 5 (ROS 2)", fontsize=7.4, color=e, weight="bold", va="center")
    box(ax, 3, 67, 27, 8.6, "hw", "2차원 라이다", "360° 거리값")
    box(ax, 37, 67, 27, 8.6, "human", "사람 키보드", "틀어질 때 개입")
    box(ax, 4, 46, 26, 11.5, "pi", "고전 방식", "V자 인식\n+ 퍼지 규칙 15개")
    box(ax, 33, 46, 22, 11.5, "data", "학습 정책", "라이다 180칸\n→ 신경망")
    box(ax, 9, 32.5, 46, 8, "pi", "명령 선택", "사람 명령이 항상 먼저")
    arrow(ax, (15, 67), (15, 57.8))
    arrow(ax, (23, 67), (41, 57.8))
    arrow(ax, (17, 46), (22, 40.8)); arrow(ax, (44, 46), (39, 40.8))
    ax.plot([60.5, 60.5], [67, 36.5], color=D.PAL["human"][1], lw=1.1)
    arrow(ax, (60.5, 36.5), (55.3, 36.5), D.PAL["human"][1])
    box(ax, 9, 15, 46, 10, "esp", "ESP32 (FreeRTOS)", "바퀴 속도 제어 100 Hz\n명령이 끊기면 정지")
    arrow(ax, (26, 32.5), (26, 25.3)); arrow(ax, (38, 25), (38, 32.2), SUB)
    ax.text(24.5, 28.6, "속도 명령", fontsize=6.9, ha="right", va="center", color=INK)
    ax.text(39.5, 28.6, "위치·기울기·접점", fontsize=6.9, ha="left", va="center", color=SUB)
    box(ax, 3, 1.5, 27, 8.6, "hw", "모터 드라이버", "바퀴 모터 2개")
    box(ax, 37, 1.5, 27, 8.6, "hw", "센서", "엔코더·기울기·접점")
    arrow(ax, (18, 15), (17, 10.4)); arrow(ax, (50, 10.1), (48, 14.7), SUB)
    save(fig, "paper_system.png")


def loop():
    fig, ax = canvas(2.35)
    H = 8.4
    box(ax, 2, 49, 63, H, "data", "① 자동 선생의 시연", "정답 위치를 알고 도킹하는 프로그램")
    box(ax, 2, 36, 63, H, "data", "② 정책 A 학습", "라이다 값만 보고 선생의 명령을 따라 함")
    box(ax, 2, 20, 28, 10, "pi", "③ 직접 운전", "학생 신경망이\n스스로 도킹")
    box(ax, 37, 20, 28, 10, "human", "④ 정답 붙이기", "틀어진 장면에\n바른 명령을 붙임")
    box(ax, 15, 3.5, 37, 10, "data", "⑤ 다시 학습 (정책 C)", "처음 시연 + 고친 장면")
    arrow(ax, (33.5, 49), (33.5, 44.7)); arrow(ax, (16, 36), (16, 30.3))
    arrow(ax, (30.2, 25), (36.8, 25)); arrow(ax, (51, 20), (44, 13.8)); arrow(ax, (22, 13.6), (15, 19.7))
    ax.text(33.5, 16.8, "3~4번 되풀이", fontsize=6.9, ha="center", va="center", color=SUB)
    save(fig, "paper_loop.png")


def dock():
    fig, ax = canvas(2.15)
    k, cx, y0 = 118, 33.5, 46                       # 1m = 118mm(그림), 접점판 위치
    hw, L, a = .04 * k, .20 * k, math.radians(60)
    tip = [(cx + s * (hw + L * math.sin(a)), y0 - L * math.cos(a)) for s in (-1, 1)]
    ax.plot([tip[0][0], cx - hw, cx + hw, tip[1][0]], [tip[0][1], y0, y0, tip[1][1]], color=INK, lw=3, solid_joinstyle="miter")
    ax.plot([cx - hw + .6, cx + hw - .6], [y0 - .9, y0 - .9], color=D.PAL["esp"][1], lw=2.2)
    ax.plot([cx, cx], [y0 - 1.8, 6], color=SUB, lw=.7, ls=(0, (6, 3)))
    f, e = D.PAL["pi"]                              # 로봇 앞부분
    top = y0 - 12
    ax.add_patch(Rectangle((cx - .02 * k, top), .04 * k, .04 * k, fc=D.PAL["esp"][0], ec=D.PAL["esp"][1], lw=.9))
    ax.add_patch(FancyBboxPatch((cx - .075 * k, top - 15), .15 * k, 15, boxstyle="round,pad=0,rounding_size=1.5", fc=f, ec=e, lw=.9))
    ax.text(cx, top - 7.5, "로봇", fontsize=7.6, ha="center", va="center", color=e, weight="bold", bbox=dict(fc=f, ec="none", pad=1))
    ax.annotate("접점판 8 cm", (cx, y0 + .6), (cx, y0 + 4.6), fontsize=7.2, ha="center", va="center", color=INK)
    ax.text(tip[1][0] - 3, y0 - 2.5, "날개 20 cm", fontsize=7.2, rotation=-30, ha="center", va="center", color=INK)
    ax.text(tip[0][0] + 2, y0 - 2.5, "축에서 60°", fontsize=7.2, rotation=30, ha="center", va="center", color=INK)
    yb = tip[0][1] - 1.6
    ax.text(6.5, yb - 1.4, "입구 43 cm", fontsize=7.2, ha="left", va="center", color=SUB)
    ax.text(cx + .075 * k + 1.5, top - 7, "접점이 범퍼보다\n4 cm 앞에 있음", fontsize=7.0, ha="left", va="center", color=D.PAL["esp"][1], linespacing=1.2)
    arrow(ax, (cx + .075 * k + 3.5, top - 3.6), (cx + .02 * k + .5, top + 2.4), D.PAL["esp"][1], lw=.8)
    ax.text(cx, 3, "성공: 옆 2 cm, 각도 10° 안으로 닿음", fontsize=7.2, ha="center", va="center", color=INK)
    save(fig, "paper_dock.png")


def dock_size():
    """충전대 크기(위에서 본 모습)와 가운데 판 앞면의 높이. 값: 안내서 8장, experiments/real_1214/결과_실물도킹.md 5장"""
    fig, ax = canvas(2.5)
    k, cx, y0 = 74, 17, 47                          # 왼쪽: 1 m = 74 mm
    hw, L, a = .04 * k, .20 * k, math.radians(60)
    tx, ty = hw + L * math.sin(a), y0 - L * math.cos(a)
    ax.plot([cx - tx, cx - hw, cx + hw, cx + tx], [ty, y0, y0, ty], color=INK, lw=2.6, solid_joinstyle="miter")
    ax.text(cx, 60, "위에서 본 모습", fontsize=7.4, weight="bold", ha="center", va="center", color=INK)
    ax.text(cx, y0 + 3, "가운데 판 8 cm", fontsize=6.9, ha="center", va="center", color=INK)
    arrow(ax, (cx - tx, ty - 3.2), (cx + tx, ty - 3.2), SUB, style="<|-|>", lw=.8)
    ax.text(cx, ty - 6.2, "입구 42.6 cm", fontsize=6.9, ha="center", va="center", color=INK)
    arrow(ax, (cx, ty), (cx, y0 - .6), SUB, style="<|-|>", lw=.8)
    ax.text(cx + 1, ty + 1.9, "10 cm", fontsize=6.9, ha="left", va="center", color=INK)
    ax.text(cx, 26.4, "양옆 판은 길이 20 cm,\n가운데 축에서 60°씩", fontsize=6.9, ha="center", va="center", color=SUB, linespacing=1.25)
    h, x0, yb, w = .23, 44, 8, 18                 # 오른쪽: 앞면. 높이 1 mm = .23 mm, 폭은 1 mm = .2 mm
    ax.text(x0 + w / 2, 60, "가운데 판 앞면", fontsize=7.4, weight="bold", ha="center", va="center", color=INK)
    ax.add_patch(Rectangle((x0, yb), w, 200 * h, fc="white", ec=INK, lw=1.1))
    for n in range(8):
        ax.add_patch(Rectangle((x0, yb + (35 + 7 * n) * h), w, 5 * h, fc="#8E8E8E", ec="none"))
    ax.plot([x0 - 1, x0 + w + 1], [yb + 135 * h] * 2, color=INK, lw=.8, ls=(0, (3, 2)))
    ax.plot([41, 66], [yb, yb], color=INK, lw=1.1)
    for y, s in ((135, "13.5 cm"), (90, "9 cm"), (35, "3.5 cm")):
        ax.text(x0 - 1.4, yb + y * h, s, fontsize=6.9, ha="right", va="center", color=INK)
    ax.text(x0 + w / 2, yb + 146 * h, "라이다 높이", fontsize=6.9, ha="center", va="center", color=INK)
    ax.text(x0 + w / 2, yb + 103 * h, "동테이프", fontsize=6.9, ha="center", va="center", color=INK)
    arrow(ax, (x0 + w + 2, yb + 45 * h), (x0 + w + 2, yb + 75 * h), INK, style="<|-|>", lw=.9)
    ax.text(x0 + w / 2 - 3, 4.6, "화살표: 로봇 접점 4.5~7.5 cm", fontsize=6.6, ha="center", va="center", color=INK)
    save(fig, "paper_dock_size.png")


def contact():
    """닿음을 알아내는 회로"""
    fig, ax = canvas(1.75)
    E, P = D.PAL["esp"], D.PAL["pi"]
    box(ax, 1.5, 26, 14, 8.5, "esp", "3.3 V", "ESP32")
    box(ax, 1.5, 7, 14, 8.5, "esp", "23번 핀", "ESP32")
    for y, name in ((30.2, "A"), (11.2, "B")):
        ax.plot([15.5, 42], [y, y], color=INK, lw=1.2)
        ax.add_patch(Rectangle((42, y - 4), 3.2, 8, fc=E[0], ec=E[1], lw=1))
        ax.text(43.6, y + 6.2, "접점 " + name, fontsize=7.2, ha="center", va="center", color=E[1], weight="bold")
    ax.add_patch(Rectangle((23, 28.6), 10, 3.2, fc="white", ec=INK, lw=1)); ax.text(28, 34.2, "1 kΩ", fontsize=7.2, ha="center", va="center", color=INK)
    ax.plot([28, 28], [11.2, 8.2], color=INK, lw=1.2); ax.add_patch(Rectangle((26.4, 2.8), 3.2, 5.4, fc="white", ec=INK, lw=1))
    ax.text(31.2, 5.5, "10 kΩ → 0 V", fontsize=7.2, ha="left", va="center", color=INK)
    ax.add_patch(Rectangle((50.5, 5), 4.2, 31, fc="#D6D6D6", ec=E[1], lw=1.2))
    ax.text(57.6, 20.7, "충전대 동테이프", fontsize=7.2, rotation=90, ha="center", va="center", color=INK)
    arrow(ax, (45.8, 20.7), (49.8, 20.7), P[1])
    ax.text(45, 20.7, "닿으면 이어짐", fontsize=7.2, ha="right", va="center", color=P[1], weight="bold")
    save(fig, "paper_contact.png")


STARTS = [("S1", .80, 0, 0), ("S2", .80, .15, 0), ("S3", .80, -.15, 0), ("S4", .60, 0, 20), ("S5", .60, 0, -20), ("S6", 1.00, .20, -15)]


def starts():
    """실물 시험 출발점(project/experiments/실험_절차.md): 접점판 가운데에서 앞으로 x, 충전대를 등지고 볼 때 왼쪽(+)으로 y [m], 방향[도]"""
    fig, ax = canvas(2.35)
    k, cx, y0 = 46, 30, 53.5
    X = lambda x, y: (cx + y * k * 1.35, y0 - x * k)         # y(+)는 충전대를 등지고 볼 때 왼쪽 = 이 그림의 오른쪽(gz_geom.py와 같음)
    ax.add_patch(Rectangle((2, 57), 63, 1.6, fc="#CCCCCC", ec="none")); ax.text(64.5, 55.2, "벽", fontsize=7.2, ha="right", va="center", color=SUB)
    ax.plot([X(.1, .213)[0], X(0, .04)[0], X(0, -.04)[0], X(.1, -.213)[0]], [X(.1, 0)[1], y0, y0, X(.1, 0)[1]], color=INK, lw=2.6)
    ax.text(cx, y0 - 2.4, "충전대", fontsize=7.2, ha="center", va="center", color=INK, weight="bold")
    ax.plot([cx, cx], [y0 - 4.6, y0 - 1.06 * k], color=SUB, lw=.7, ls=(0, (5, 3)))
    for n, x, y, h in STARTS:
        a, b = X(x, y)
        t = math.radians(h)
        arrow(ax, (a, b), (a - 7 * math.sin(t), b + 7 * math.cos(t)), INK, lw=1.3)
        ax.plot([a], [b], "o", ms=4.2, color=INK)
        dx, dy = {"S4": (-6.2, 3.5), "S5": (6.2, 3.5)}.get(n, (3.4, -.6))
        ax.text(a + dx, b + dy, n, fontsize=7.4, ha="center", va="center", color=INK, weight="bold")
    for d in (.6, .8, 1.0):
        ax.text(57, y0 - d * k, "%.0f cm" % (100 * d), fontsize=7, ha="left", va="center", color=SUB)
        ax.plot([4, 56], [y0 - d * k] * 2, color=GRID, lw=.6, zorder=0)
    save(fig, "paper_starts.png")


DARK, LIGHT, GRID = "#4A4A4A", "#CFCFCF", "#E4E4E4"       # 단색: 깨끗함 = 진한 회색, 어지러움 = 연한 회색


def bars(name, groups, h=1.8, ymax=100):
    """groups: [(이름, [(정책, 벽, 조건)...2개])]"""
    fig = plt.figure(figsize=(W, h), facecolor="white")
    ax = fig.add_axes([.135, .22, .85, .64])
    bw = .34
    for g, (label, cells) in enumerate(groups):
        for j, c in enumerate(cells):
            r = N.ROWS[c]
            v, lo, hi = (100 * float(r[k]) for k in ("success_rate", "ci_low", "ci_high"))
            x = g + (j - .5) * (bw + .04)
            ax.bar(x, v, bw, color=(DARK, LIGHT)[j], ec=DARK, lw=.7, zorder=2)
            ax.errorbar(x, v, [[v - lo], [hi - v]], color=INK, lw=.8, capsize=2, zorder=3)
            ax.text(x, hi + 1.5, "%.0f" % v, ha="center", va="bottom", fontsize=7.4, color=INK)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups], fontsize=7.2, color=INK, linespacing=1.15)
    ax.set_yticks([0, 50, 100], ["0", "50", "100"], fontsize=7, color=SUB)
    ax.set_ylim(0, ymax + 4)
    ax.set_xlim(-.55, len(groups) - .45)
    ax.grid(axis="y", color=GRID, lw=.6, zorder=0)
    ax.tick_params(length=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#9A9A9A")
    ax.set_ylabel("성공률 (%)", fontsize=7, color=SUB, labelpad=1)
    hs = [Rectangle((0, 0), 1, 1, fc=c, ec=DARK, lw=.7) for c in (DARK, LIGHT)]
    fig.legend(hs, ["깨끗함", "어지러움"], loc="upper center", ncol=2, frameon=False, fontsize=7.2, handlelength=1, handleheight=1, columnspacing=1.6, borderaxespad=.1)
    save(fig, name)


def tolerance():
    """충전대를 잘못 세웠을 때(고전 방식). 숫자: learning/results/beams500/dock_tolerance.md"""
    rows = {}
    for line in (D.HERE.parent / "learning/results/beams500/dock_tolerance.md").read_text(encoding="utf-8").splitlines():
        c = [v.strip() for v in line.strip("| ").split("|")]
        if len(c) >= 3 and c[1][:1].isdigit():
            rows[c[0]] = [int(v) for v in c[1].split("/")]
    order = [("50°", "두 날개 50도"), ("55°", "두 날개 55도"), ("60°\n(설계)", "설계대로"), ("65°", "두 날개 65도"), ("70°", "두 날개 70도")]
    for n, (label, key) in enumerate(order):
        for c, v in zip(("clean", "clutter"), rows[key]):
            p, z, m = v / 100, 1.96, 100                                  # Wilson 95% 구간, 칸마다 100회
            mid = (p + z * z / (2 * m)) / (1 + z * z / m)
            half = z * math.sqrt(p * (1 - p) / m + z * z / (4 * m * m)) / (1 + z * z / m)
            N.ROWS["tol", n, c] = dict(success_rate=p, ci_low=mid - half, ci_high=mid + half)
    bars("paper_tolerance.png", [(l, [("tol", n, "clean"), ("tol", n, "clutter")]) for n, (l, _) in enumerate(order)])


def main():
    D.OUT.mkdir(exist_ok=True)
    system(); loop(); dock(); dock_size(); contact(); starts(); tolerance()
    two = lambda p, w: [(p, w, "clean"), (p, w, "clutter")]
    bars("paper_result.png", [("고전\n(퍼지)", two("fuzzy", "near")), ("정책 A\n(시연만)", two("A_rooms", "near")), ("정책 C\n(데이터 루프)", two("C_rooms", "near"))])
    bars("paper_walls.png", [("고전\n(퍼지)", two("fuzzy", "far")), ("정책 C\n한 종류 방", two("C_sim", "far")), ("정책 C\n여러 방", two("C_rooms", "far"))])
    print("paper_system, paper_loop, paper_dock, paper_result, paper_walls")


if __name__ == "__main__":
    main()

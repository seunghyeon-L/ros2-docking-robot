#!/usr/bin/env python3
"""12/14 새벽 실물 도킹 9회 기록(.npz)에서 표와 그림을 만든다.

    project/presentation/.venv/Scripts/python.exe -X utf8 project/experiments/real_1214/analyze_real.py

- 표: 화면에 markdown으로 찍는다(결과_실물도킹.md에 옮긴 값).
- 그림: project/presentation/figs/real_paths.png, real_scan.png, paper_real_paths.png, paper_real_scan.png
좌표(충전대 기준): 접점판 가운데가 0. 앞 = 판에서 로봇 쪽(+), 옆 = 충전대를 마주 본 사람의 오른쪽(+).
모든 값은 로봇의 라이다 인식(/dock/state)과 바퀴 센서(/odom)로 계산했다. 자로 잰 값이 아니다.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "presentation"))
import diagram_style as DS  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

plt = DS.plt
OFF = 0.119                                    # 바퀴축 -> 접점 블록 앞면 [m] (12/14 사용자가 잼)
RUNS = [("fz01", "퍼지", .5), ("fz02", "퍼지", .5), ("fz03", "퍼지", .5), ("fz04", "퍼지", .5), ("fz05_side", "퍼지", 1.), ("fz06_side", "퍼지", 1.),
        ("fz07_back", "퍼지", 1.), ("C01_right", "모방학습 C", 1.), ("C02_left", "모방학습 C", 1.)]
COL = {"퍼지": "#1A1A1A", "모방학습 C": "#8A8A8A"}         # 단색: 검정 실선 / 회색 점선
LS = {"퍼지": "-", "모방학습 C": (0, (5, 1.6))}
INK, SUB, GRID = "#1A1A1A", "#4A4A4A", "#E4E4E4"


def pose(x, y, yaw):
    """로봇이 본 판 가운데(x, y)와 축 방향(yaw, 라디안) -> 충전대 좌표에서 로봇의 (앞, 옆, 방향)"""
    c, s = np.cos(yaw), np.sin(yaw)
    return -(c * x + s * y), s * x - c * y, np.pi - yaw          # 방향: 0이면 충전대를 똑바로 봄


def load(name):
    z = np.load(HERE / (name + ".npz"))
    s, t0 = z["state"], float(z["t_on"])
    s = s[(s[:, 1] > .5) & np.isfinite(s[:, 5:8]).all(1)]
    t = s[:, 0] - t0
    f, l, h = pose(s[:, 5], s[:, 6], np.radians(s[:, 7]))
    o = z["odom"]
    return dict(z=z, t=t, d=s[:, 2], phi=s[:, 4], f=f, l=l, bf=f - OFF * np.cos(h), bl=l + OFF * np.sin(h) * -1, h=h,
                ot=o[:, 0] - t0, o=o[:, 1:4], te=float(z["t_end"]) - t0, tp=float(z["t_press"]) - t0 if "t_press" in z and z["t_press"] > 0 else None,
                contact=z["contact"], why=str(z["why"]))


def odom_path(r, tref):
    """바퀴 센서 경로를 시각 tref의 라이다 인식에 맞춰 충전대 좌표로 옮김"""
    i, j = np.searchsorted(r["t"], tref), np.searchsorted(r["ot"], tref)
    x, y, th = r["o"][j]
    dx, dy = r["o"][:, 0] - x, r["o"][:, 1] - y
    a, b = np.cos(th) * dx + np.sin(th) * dy, -np.sin(th) * dx + np.cos(th) * dy   # 그때 로봇 좌표
    h = r["h"][i]                                                                    # 로봇 앞 = (-cos h, -sin h)... 아래에서 씀
    fx, fy = -np.cos(h), -np.sin(h)
    lx, ly = np.sin(h), -np.cos(h)                                                   # 로봇 왼쪽
    return r["f"][i] + fx * a + lx * b, r["l"][i] + fy * a + ly * b


def table():
    print("|회차|방식|속도|출발: 앞 / 옆 / 방향|판까지|도착 때 옆 / 각도|멈춘 뒤 옆 / 각도|접점 신호|")
    print("|---|---|---|---|---|---|---|---|")
    for n, kind, sp in RUNS:
        r = load(n)
        a = int(np.argmax(r["t"] > -.5)) if n != "fz07_back" else None
        near = int(np.argmax((r["t"] > 0) & (r["d"] < .03)))
        st = "등지고 약 0.86 m 앞" if a is None else f"{r['f'][a]*100:.0f} cm / {r['l'][a]*100:+.0f} cm / {r['phi'][a]:+.0f}°"
        c = r["contact"]
        on = (c[:, 1] > .5)
        tc = c[on][0, 0] - float(r["z"]["t_on"]) if on.any() else None
        after = c[(c[:, 0] > float(r["z"]["t_end"]) + .3), 1]
        e = slice(-5, None)
        print(f"|{n}|{kind}|{sp}|{st}|{r['t'][near]:.1f}초 (가장 가까이 d={r['d'][r['t']>0].min():.3f})|{r['bl'][near]*100:+.1f} cm / {r['phi'][near]:+.1f}°|"
              f"{np.median(r['bl'][e])*100:+.1f} cm / {np.median(r['phi'][e]):+.1f}°|" + (f"닿음({tc:.1f}초, 멈춘 뒤 {100*after.mean():.0f}% 이어짐)" if on.any() else "없음") + "|")


def dock(ax, lw=3):
    s = np.sin(np.radians(60))
    ax.plot([-.04 - .2 * s, -.04, .04, .04 + .2 * s], [-.1, 0, 0, -.1], color=INK, lw=lw, solid_capstyle="round", solid_joinstyle="round", zorder=5)


def style(ax, fs):
    ax.set_aspect("equal")
    ax.grid(color=GRID, lw=.6)
    ax.set_axisbelow(True)
    for k in ("top", "right", "left", "bottom"):
        ax.spines[k].set_visible(False)
    ax.tick_params(length=0, labelsize=fs, colors=SUB)


def paths(size, fs, lw):
    """위에서 본 그림: 충전대가 위. 가로 = 옆(오른쪽 +), 세로 = 판에서의 거리"""
    fig, axs = plt.subplots(1, 2, figsize=size, facecolor="white", gridspec_kw=dict(width_ratios=[1, 1.62], wspace=.06))
    for k, ax in enumerate(axs):
        dock(ax, 2.4 * lw)
        for n, kind, _ in RUNS:
            if (n == "fz07_back") != (k == 1):
                continue
            r = load(n)
            near = int(np.argmax((r["t"] > 0) & (r["d"] < .03)))
            if k == 0:
                m = (r["t"] >= -.3) & (r["t"] <= r["t"][near] + .6)
                x, y = r["l"][m], -r["f"][m]
            else:
                f, l = odom_path(r, 24.)
                m = (r["ot"] >= 0) & (r["ot"] <= 24.)
                g = (r["t"] >= 24.) & (r["t"] <= r["t"][near] + .6)
                x, y = np.r_[l[m], r["l"][g]], np.r_[-f[m], -r["f"][g]]
            ax.plot(x, y, color=COL[kind], lw=lw, ls=LS[kind], zorder=3)
            ax.plot(x[0], y[0], "o", ms=3.6 * lw, color=COL[kind], mec="white", mew=.8, zorder=4)
        style(ax, fs)
        ax.set_yticks([0, -.25, -.5, -.75, -1.], ["0", "25", "50", "75", "100 cm"] if k == 0 else [""] * 5)
    a, b = axs
    a.set_xlim(-.38, .38); a.set_ylim(-1.02, .1)
    a.set_xticks([-.25, 0, .25], ["왼쪽 25", "0", "오른쪽 25"])
    b.set_xlim(-.32, .91); b.set_ylim(-1.02, .1)
    b.set_xticks([-.25, 0, .25, .5, .75], ["왼쪽 25", "0", "오른쪽 25", "50", "75 cm"])
    a.set_title("충전대를 보고 출발 (8번)", fontsize=fs + 1, color=INK, loc="left", pad=5)
    b.set_title("등지고 출발 (1번)", fontsize=fs + 1, color=INK, loc="left", pad=5)
    return fig, axs


def legend(fig, fs, lw, real="", **kw):
    hs = [Line2D([], [], color=COL[k], lw=lw, ls=LS[k]) for k in COL]
    fig.legend(hs, [real + "퍼지 7번", real + "모방학습(정책 C) 2번"], frameon=False, fontsize=fs, ncol=2, handlelength=1.9 if real else 2.6, columnspacing=1 if real else 1.6, labelcolor=INK, **kw)


def fig_paths():
    fig, (a, b) = paths((7.6, 4.35), 9, 1.7)
    fig.subplots_adjust(left=.075, right=.985, top=.83, bottom=.115)
    fig.suptitle("실물 로봇이 지나간 길 9번 (위에서 본 모습, 12월 14일)", fontsize=12, weight="bold", color=INK, x=.075, ha="left", y=.985)
    legend(fig, 9.5, 1.7, loc="upper right", bbox_to_anchor=(.99, .935), borderaxespad=0)
    for ax in (a, b):
        ax.text(0, .045, "충전대", fontsize=9.5, weight="bold", color=INK, ha="center", va="center")
    b.text(-.05, -.80, "① 등지고 출발", fontsize=9, color=INK, ha="center", va="center")
    b.text(.55, -.955, "② 다른 물건을\n충전대로 착각", fontsize=9, color=INK, ha="left", va="center", linespacing=1.3)
    b.text(.30, -.50, "③ 되돌아 찾은\n진짜 충전대로", fontsize=9, color=INK, ha="left", va="center", linespacing=1.3)
    fig.text(.985, .012, "로봇의 라이다와 바퀴 센서로 계산한 길. 점은 출발한 곳, 선은 바퀴축 가운데.", fontsize=8, color=SUB, ha="right", va="bottom")
    fig.savefig(DS.OUT / "real_paths.png", dpi=220, facecolor="white")
    plt.close(fig)


def scan_points():
    z = np.load(HERE / "find_dock_080.npz")
    r, (a0, da) = z["ranges"], z["angle"]
    med = np.median(np.where(np.isfinite(r) & (r > .05), r, np.nan), axis=0)
    a = a0 + da * np.arange(med.size) + np.pi                    # 라이다는 180도 돌려 달았음(SCAN_YAW)
    keep = np.isfinite(med) & ~((np.degrees(np.angle(np.exp(1j * a))) > -141) & (np.degrees(np.angle(np.exp(1j * a))) < -131))   # 로봇 자신이 보이는 방향은 뺌
    st = np.median(z["state"][z["state"][:, 0] > .5], axis=0)
    return med[keep] * np.cos(a[keep]) - .007, med[keep] * np.sin(a[keep]), st, len(r), len(z["state"]), int((z["state"][:, 0] > .5).sum())


def scan_ax(ax, fs, ms, lw):
    x, y, st, *_ = scan_points()
    X, Y, w = st[4], st[5], np.radians(st[6])
    R = np.array([[np.cos(w), -np.sin(w)], [np.sin(w), np.cos(w)]])
    s3 = np.sin(np.radians(60))
    P = np.array([[.1, -.04 - .2 * s3], [0, -.04], [0, .04], [.1, .04 + .2 * s3]]) @ R.T + [X, Y]
    ax.plot(-P[:, 1], P[:, 0], color="#C6C6C6", lw=lw * 4.2, solid_capstyle="round", solid_joinstyle="round", zorder=2)
    ax.plot(-y, x, "o", ms=ms, color="#111111", mew=0, zorder=3)
    ax.add_patch(plt.Polygon(np.array([[-.05, -.12], [.05, -.12], [.05, .08], [-.05, .08]]), fc="#DADADA", ec=SUB, lw=.8, zorder=1))
    ax.annotate("", (0, .16), (0, 0), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.1, mutation_scale=9), zorder=4)
    style(ax, fs)
    return X, Y


def fig_scan():
    fig, ax = plt.subplots(figsize=(5.6, 4.5), facecolor="white")
    X, Y = scan_ax(ax, 9, 3, 1.4)
    ax.set_xlim(-.62, .72); ax.set_ylim(-.16, .96)
    ax.set_xticks([-.5, -.25, 0, .25, .5], ["왼쪽 50", "25", "0", "25", "오른쪽 50 cm"])
    ax.set_yticks([0, .25, .5, .75], ["0", "25", "50", "75 cm"])
    ax.text(.08, -.03, "로봇", fontsize=10, color=INK, va="center")
    ax.text(-Y + .25, X - .02, "프로그램이 찾은\n충전대", fontsize=10, color=INK, va="center")
    fig.suptitle("실제 라이다가 본 모습과 찾은 충전대 (12월 14일)", fontsize=12, weight="bold", color=INK, x=.02, ha="left", y=.975)
    fig.text(.02, .885, "검은 점: 라이다로 잰 거리(4초의 가운데 값).  굵은 회색 선: 로봇이 찾았다고 한 자리에 그린 충전대", fontsize=8.4, color=SUB, ha="left")
    fig.subplots_adjust(left=.085, right=.985, top=.87, bottom=.065)
    fig.savefig(DS.OUT / "real_scan.png", dpi=220, facecolor="white")
    plt.close(fig)


def fig_paper():
    """논문 2단(한 단 67 mm)용. 글자는 인쇄했을 때 7pt 이상"""
    fig, ax = plt.subplots(figsize=(2.64, 2.62), facecolor="white")
    dock(ax, 2.6)
    for n, kind, _ in RUNS:
        r = load(n)
        near = int(np.argmax((r["t"] > 0) & (r["d"] < .03)))
        if n == "fz07_back":
            f, l = odom_path(r, 24.)
            m, g = (r["ot"] >= 0) & (r["ot"] <= 24.), (r["t"] >= 24.) & (r["t"] <= r["t"][near] + .6)
            x, y = np.r_[l[m], r["l"][g]], np.r_[-f[m], -r["f"][g]]
        else:
            m = (r["t"] >= -.3) & (r["t"] <= r["t"][near] + .6)
            x, y = r["l"][m], -r["f"][m]
        ax.plot(x, y, color=COL[kind], lw=1.1, ls=LS[kind], zorder=3)
        ax.plot(x[0], y[0], "o", ms=3.4, color=COL[kind], mec="white", mew=.6, zorder=4)
    style(ax, 7)
    ax.set_xlim(-.36, .66); ax.set_ylim(-1.04, .07)
    ax.set_xticks([-.25, 0, .25, .5], ["왼 25", "0", "오른 25", "50 cm"])
    ax.set_yticks([0, -.25, -.5, -.75, -1.], ["0", "25", "50", "75", "100"])
    ax.text(0, .035, "충전대", fontsize=7.2, weight="bold", color=INK, ha="center", va="center")
    ax.text(.25, -.33, "등지고 출발한 길\n(다른 물건에 갔다\n되돌아 찾음)", fontsize=7, color=INK, ha="left", va="center", linespacing=1.25)
    legend(fig, 7.1, 1.1, "실물 ", loc="upper center", borderaxespad=.1)
    fig.subplots_adjust(left=.105, right=.995, top=.925, bottom=.075)
    fig.savefig(DS.OUT / "paper_real_paths.png", dpi=500, facecolor="white")
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(2.64, 2.2), facecolor="white")
    X, Y = scan_ax(ax, 7, 1.7, .8)
    ax.set_xlim(-.42, .56); ax.set_ylim(-.13, .9)
    ax.set_xticks([-.25, 0, .25, .5], ["왼 25", "0", "오른 25", "50 cm"])
    ax.set_yticks([0, .25, .5, .75], ["0", "25", "50", "75"])
    ax.text(.075, -.03, "로봇", fontsize=7.2, color=INK, va="center")
    ax.text(.02, .60, "검은 점: 실제 라이다 거리값\n회색 선: 로봇이 찾은 충전대", fontsize=7.2, color=INK, va="center", ha="center", linespacing=1.3)
    fig.subplots_adjust(left=.09, right=.995, top=.99, bottom=.09)
    fig.savefig(DS.OUT / "paper_real_scan.png", dpi=500, facecolor="white")
    plt.close(fig)


def fig_pose():
    """멈춘 뒤의 자세(로봇이 계산한 값)와 성공 기준. 속을 채운 점 = 접점이 닿음"""
    fig, ax = plt.subplots(figsize=(2.64, 2.5), facecolor="white")
    ax.add_patch(plt.Rectangle((-2, -10), 4, 20, fc="#EFEFEF", ec=SUB, lw=.9, ls=(0, (3, 2)), zorder=1))
    for n, kind, _ in RUNS:
        r = load(n)
        x, y, hit = 100 * np.median(r["bl"][-5:]), np.median(r["phi"][-5:]), n in ("fz04", "fz07_back")
        ax.plot(x, y, "o" if kind == "퍼지" else "s", ms=5.2, mfc="#111111" if hit else "white", mec="#111111", mew=1, zorder=3)
        if hit:
            ax.text(x + (.22 if n == "fz04" else -.22), y, "성공" if n == "fz04" else "경계", fontsize=7, ha="left" if n == "fz04" else "right", va="center", color=INK)
    style(ax, 7); ax.set_aspect("auto")
    ax.set_xlim(-3.1, 3.1); ax.set_ylim(-14, 16)
    ax.set_xticks([-2, 0, 2], ["왼 2", "0", "오른 2"]); ax.set_yticks([-10, 0, 10], ["-10", "0", "10"])
    ax.set_xlabel("옆 어긋남 (cm)", fontsize=7, color=SUB, labelpad=1); ax.set_ylabel("각도 (°)", fontsize=7, color=SUB, labelpad=0)
    ax.text(0, -12.1, "점선 안 = 옆 2 cm, 각도 10° 안", fontsize=6.8, ha="center", va="center", color=SUB)
    hs = [Line2D([], [], marker=m, ls="", ms=4.8, mfc=f, mec="#111111", mew=1) for m, f in (("o", "#111111"), ("o", "white"), ("s", "white"))]
    fig.legend(hs, ["퍼지, 닿음", "퍼지, 안 닿음", "모방학습, 안 닿음"], loc="upper center", ncol=3, frameon=False, fontsize=6.6, handletextpad=.1, columnspacing=.7, borderaxespad=.1, labelcolor=INK)
    fig.subplots_adjust(left=.13, right=.99, top=.92, bottom=.125)
    fig.savefig(DS.OUT / "paper_real_pose.png", dpi=500, facecolor="white")
    plt.close(fig)


def main():
    table()
    fig_paths()
    fig_scan()
    fig_paper()
    fig_pose()


if __name__ == "__main__":
    main()

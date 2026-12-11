"""결과 그림 (results/*.png). 글꼴은 Windows의 맑은 고딕."""
import os

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import dock_config as C  # noqa: E402
from sim2d import World, draw_world  # noqa: E402

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False
TEXT, TEXT2, GRID = "#191919", "#666666", "#e5e5e5"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
GOOD, BAD = "#0aac23", "#d03b3b"
COND_KO = {"clean": "깨끗함", "clutter": "어지러움(장애물 1~4개)"}


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#999999")
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def success_bars(rows, labels, path):
    pols = list(dict.fromkeys(r["policy"] for r in rows))
    conds = ["clean", "clutter"]
    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    width = 0.38
    x = np.arange(len(pols))
    for j, cnd in enumerate(conds):
        rr = [next(r for r in rows if r["policy"] == p and r["condition"] == cnd) for p in pols]
        y = np.array([100 * r["success_rate"] for r in rr])
        lo = y - np.array([100 * r["ci_low"] for r in rr])
        hi = np.array([100 * r["ci_high"] for r in rr]) - y
        xs = x + (j - 0.5) * (width + 0.02)
        ax.bar(xs, y, width, color=SERIES[j], label=COND_KO[cnd], edgecolor="white", linewidth=1)
        ax.errorbar(xs, y, yerr=[lo, hi], fmt="none", ecolor="#333333", elinewidth=1, capsize=3)
        for xi, yi, h in zip(xs, y, hi):
            ax.text(xi, yi + h + 1.5, f"{yi:.0f}", ha="center", va="bottom", fontsize=8, color=TEXT)
    ax.set_xticks(x)
    ax.set_xticklabels([labels.get(p, p) for p in pols], fontsize=9, color=TEXT)
    ax.set_ylim(0, 112)
    ax.set_ylabel("도킹 성공률 (%)", color=TEXT)
    n = rows[0]["n"]
    ax.set_title(f"2D 시뮬레이션 도킹 성공률 (조건마다 {n}회, 오차막대 = 95% Wilson 신뢰구간)", fontsize=11, color=TEXT)
    ax.legend(frameon=False, fontsize=9, loc="upper right", ncol=2)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def trajectories(paths_by, labels, seeds, cond, path, wall_mode="near"):
    """paths_by[(policy, cond, seed)] = (status, path array)"""
    pols = list(dict.fromkeys(k[0] for k in paths_by))
    nr, nc = len(seeds), len(pols)
    fig, axes = plt.subplots(nr, nc, figsize=(2.6 * nc, 2.5 * nr), squeeze=False)
    for i, s in enumerate(seeds):
        w = World(s, cond, wall_mode)
        for j, p in enumerate(pols):
            ax = axes[i, j]
            draw_world(ax, w)
            st, pa = paths_by[(p, cond, s)]
            cx = pa[:, 0] + C.CONTACT_X * np.cos(pa[:, 2])
            cy = pa[:, 1] + C.CONTACT_X * np.sin(pa[:, 2])
            col = GOOD if st == "success" else BAD
            ax.plot(cx, cy, color=col, lw=1.6, zorder=3)
            ax.plot(cx[0], cy[0], "o", color=TEXT2, ms=4, zorder=4)
            ax.plot(cx[-1], cy[-1], "x" if st != "success" else "s", color=col, ms=5, zorder=4)
            ax.set_xlim(-0.3, 1.45)
            ax.set_ylim(-0.75, 0.75)
            ax.set_aspect("equal")
            ax.set_xticks([]); ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_color("#cccccc")
            ax.text(0.97, 0.03, {"success": "성공"}.get(st, f"실패: {st}"), transform=ax.transAxes,
                    fontsize=8, color=TEXT, ha="right")
            if i == 0:
                ax.set_title(labels.get(p, p), fontsize=9, color=TEXT)
            if j == 0:
                ax.set_ylabel(f"배치 {s}", fontsize=8, color=TEXT2)
    fig.suptitle(f"예시 궤적 ({COND_KO[cond]}) — 선 = 접점 궤적, 원 = 출발, 초록 성공 / 빨강 실패. "
                 f"주황 = 접점판, 검정 = V자 팔, 갈색 = 장애물", fontsize=9.5, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def loss_curves(hist, path):
    """hist: list of dict(tag, epoch, train, val)"""
    tags = list(dict.fromkeys(h["tag"] for h in hist))
    fig, ax = plt.subplots(figsize=(8.5, 4.0))
    chain_end = 0  # A 끝 -> C 1회차 -> C 2회차 ... 순서로 이어 붙임 (A_eq는 0부터)
    for k, t in enumerate(tags):
        hh = [h for h in hist if h["tag"] == t]
        off = chain_end if t.startswith("C") else 0
        e = np.array([h["epoch"] for h in hh]) + off
        col = SERIES[k % len(SERIES)]
        ax.plot(e, [h["train"] for h in hh], color=col, lw=2, label=f"{t} 학습")
        ax.plot(e, [h["val"] for h in hh], color=col, lw=2, ls="--", label=f"{t} 검증")
        if t == "A" or t.startswith("C"):
            chain_end = e[-1]
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("에포크 (A 다음에 DAgger 미세조정 회차를 이어 붙임)", color=TEXT)
    ax.set_ylabel("MSE (v/v_max, w/w_max 단위)", color=TEXT)
    ax.set_title("학습 손실 (실선 학습, 점선 검증 = 떼어 둔 에피소드)\n"
                 "C 회차의 데이터·검증에는 학생이 틀어진 장면(DAgger)이 섞여 A보다 손실이 큼", fontsize=10, color=TEXT)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def dagger_rounds(rows, path):
    """rows: list of dict(round, condition, success_rate, n)"""
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for j, cnd in enumerate(["clean", "clutter"]):
        rr = [r for r in rows if r["condition"] == cnd]
        ax.plot([r["round"] for r in rr], [100 * r["success_rate"] for r in rr], "-o", color=SERIES[j],
                lw=2, ms=6, label=COND_KO[cnd])
    ax.set_xlabel("DAgger 회차 (0 = A가 직접 운전한 수집 에피소드)", color=TEXT)
    ax.set_ylabel("수집 중 학생 성공률 (%)", color=TEXT)
    ax.set_ylim(0, 105)
    ax.set_title("DAgger 수집 에피소드에서 학생의 성공률 (학습용 배치)", fontsize=10, color=TEXT)
    ax.legend(frameon=False, fontsize=9)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)

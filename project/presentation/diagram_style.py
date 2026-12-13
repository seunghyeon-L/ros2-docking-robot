"""발표 그림 공통 스타일과 그리기 도우미 (matplotlib).

색: 실제 사진 말고는 모두 검정·회색(단색). 구분은 진하기, 선 굵기(사람 명령이 가장 굵음), 점선(기록)으로 한다.
좌표: 그림 크기(인치) x 12 = 좌표 단위(1단위 = 1/12인치 = 6pt). 글자 크기는 pt.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "figs"

_FONT_DIR = Path("C:/Windows/Fonts")
for _f in ("malgun.ttf", "malgunbd.ttf"):
    if (_FONT_DIR / _f).exists():
        fm.fontManager.addfont(str(_FONT_DIR / _f))
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

# (채움, 테두리·글자 강조). 12/14 사용자 요청으로 모두 검정·회색. 구분은 진하기, 선 굵기, 점선으로 한다.
PAL = {
    "desk": ("#F6F6F6", "#3A3A3A"),
    "pi": ("#ECECEC", "#2E2E2E"),
    "esp": ("#F6F6F6", "#3B3B3B"),
    "hw": ("#FFFFFF", "#6B6B6B"),
    "human": ("#FFFFFF", "#000000"),
    "data": ("#F6F6F6", "#555555"),
    "plain": ("#FFFFFF", "#3C3C3C"),
    "ok": ("#E2E2E2", "#111111"),
    "bad": ("#FFFFFF", "#111111"),
}
HUMAN_LW = 1.5                 # 사람 명령 선은 다른 선보다 이만큼 굵게
INK = "#1A1A1A"
SUB = "#4A4A4A"
LINE = "#707070"
UNIT = 12  # 1인치당 좌표 단위

FS_NAME = 15      # 상자 제목
FS_SUB = 12.5     # 상자 설명
FS_TOPIC = 13     # 화살표 글자
FS_HEAD = 16      # 묶음 제목


def new_fig(w_in, h_in):
    fig = plt.figure(figsize=(w_in, h_in), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w_in * UNIT)
    ax.set_ylim(0, h_in * UNIT)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def save(fig, name, dpi=250):
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{name}.png"
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)
    return path


def container(ax, x, y, w, h, kind, head=None, head_sub=None, r=1.6, lw=2.0, z=1, head_fs=FS_HEAD):
    """큰 묶음 상자(기기). 제목은 왼쪽 위."""
    fill, edge = PAL[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fill, ec=edge, lw=lw, zorder=z))
    if head:
        t = ax.text(x + 1.5, y + h - 1.2, head, ha="left", va="top", fontsize=head_fs,
                    fontweight="bold", color=edge, zorder=z + 1)
        if head_sub:
            ax.annotate(head_sub, xy=(1, 0.5), xycoords=t, xytext=(8, 0), textcoords="offset points",
                        ha="left", va="center", fontsize=FS_SUB, color=SUB, zorder=z + 1)


def box(ax, x, y, w, h, kind="plain", name=None, sub=None, fs=FS_NAME, sub_fs=FS_SUB, r=1.0, lw=1.8,
        z=3, fill=None, name_color=None, gap=0.35, ls="-"):
    """노드 상자. 제목(굵게) + 설명(작게)을 가운데 정렬."""
    f, edge = PAL[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fill or ("white" if kind not in ("ok", "bad") else f), ec=edge, lw=lw,
                                zorder=z, ls=ls))
    cx, cy = x + w / 2, y + h / 2
    if name and sub:
        n_lines = sub.count("\n") + 1
        name_h = fs / 6 * 0.95
        sub_h = sub_fs / 6 * 1.15 * n_lines
        total = name_h + gap * 2 + sub_h
        top = cy + total / 2
        ax.text(cx, top - name_h / 2, name, ha="center", va="center", fontsize=fs, fontweight="bold",
                color=name_color or INK, zorder=z + 1)
        ax.text(cx, top - name_h - gap * 2 - sub_h / 2, sub, ha="center", va="center", fontsize=sub_fs,
                color=SUB, zorder=z + 1, linespacing=1.15)
    elif name:
        ax.text(cx, cy, name, ha="center", va="center", fontsize=fs, fontweight="bold",
                color=name_color or INK, zorder=z + 1, linespacing=1.2)
    return (x, y, w, h)


def label(ax, x, y, text, color=LINE, fs=FS_TOPIC, bold=True, bg="white", ha="center", va="center", z=6,
          pad=0.15, rot=0):
    """화살표 위 글자(흰 바탕)."""
    kw = dict(boxstyle=f"round,pad={pad}", fc=bg, ec="none") if bg else None
    return ax.text(x, y, text, ha=ha, va=va, fontsize=fs, fontweight="bold" if bold else "normal",
                   color=color, bbox=kw, zorder=z, rotation=rot, linespacing=1.15)


def arrow(ax, p1, p2, color=LINE, lw=2.0, ls="-", both=False, z=4, ms=18, shrink=0):
    style = "<|-|>" if both else "-|>"
    if color == PAL["human"][1]:
        lw += HUMAN_LW
    a = FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=ms, color=color, lw=lw, ls=ls,
                        zorder=z, shrinkA=shrink, shrinkB=shrink, joinstyle="miter", capstyle="butt")
    ax.add_patch(a)
    return a


def path_arrow(ax, pts, color=LINE, lw=2.0, ls="-", z=4, ms=18, both=False):
    """꺾인 화살표: 마지막 구간에만 화살촉."""
    xs = [p[0] for p in pts[:-1]]
    ys = [p[1] for p in pts[:-1]]
    if len(pts) > 2:
        ax.plot(xs, ys, color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt",
                solid_joinstyle="miter")
    if both and len(pts) > 2:
        arrow(ax, pts[1], pts[0], color=color, lw=lw, ls=ls, z=z, ms=ms)
    arrow(ax, pts[-2], pts[-1], color=color, lw=lw, ls=ls, z=z, ms=ms, both=both and len(pts) == 2)

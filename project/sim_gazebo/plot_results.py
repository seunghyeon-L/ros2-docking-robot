"""Gazebo 종단 시험 그림 6장 (발표용). 정답 자세 기록(run_episodes.py), 카메라 원본(render_views.py),
2D 비교(compare_2d.py)로 만든다.

Windows:  project\\learning\\.venv\\Scripts\\python.exe -B project\\sim_gazebo\\plot_results.py
          (한글 글꼴 Malgun Gothic 필요. WSL에는 한글 글꼴이 없어 Windows에서 그림)
입력: results/run1/{clean,backwall,clutter}/results.csv, ep_*.npz,  results/render/,  results/compare_2d.csv
      results/run2/{backwall,backwall_clutter}/, results/run2/safety/  (2차: 실물 실험 배치, 정지·잠금 시험)
출력: figs/gz_real_layout_trajectories.png, figs/gz_safety_traces.png (2차)
      figs/gz_render_top.png, figs/gz_render_persp.png, figs/gz_trajectories.png, figs/gz_layout_effect_2d.png (1차)
"""
import csv
import glob
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, Polygon  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gz_geom as G  # noqa: E402

RES = os.path.join(HERE, "results", "run1")
RES2 = os.path.join(HERE, "results", "run2")
RENDER = os.path.join(HERE, "results", "render")
FIGS = os.path.join(HERE, "figs")

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False
TEXT, MUTED, GRID = "#191919", "#666666", "#e3e3e3"
OK_C, FAIL_C = "#257de0", "#f47230"                       # 성공 / 실패 (실패는 점선으로도 구분)
NAMES = {"fuzzy": "퍼지(V자 인식)", "policy_C": "정책 C_sim", "policy_A": "정책 A"}
ROWS = {"clean": "실험 절차 배치(벽 1.5m 이상)", "backwall": "학습 배치(충전대 뒤 10cm 벽)",
        "clutter": "어지러움(물건 3개, 벽 1.5m 이상)"}
ROWS2 = {"backwall": "깨끗함", "backwall_clutter": "어지러움(물건 3개)"}
LIM_X, LIM_Y = (-0.3, 1.12), (-0.8, 0.62)


def load(cond, res=RES):
    path = os.path.join(res, cond, "results.csv")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        f = glob.glob(os.path.join(res, cond, f"ep_{int(r['ep']):03d}_*.npz"))
        r["gt"] = np.load(f[0])["gt"] if f else np.zeros((0, 4))
    return rows


def draw_dock(ax, cond):
    for (x0, y0), (x1, y1) in G.WINGS:
        ax.plot([x0, x1], [y0, y1], color="#444444", lw=2.2, solid_capstyle="butt", zorder=3)
    ax.plot([0, 0], [-G.PLATE_W / 2, G.PLATE_W / 2], color="#b5651d", lw=3.2, solid_capstyle="butt", zorder=4)
    if cond.startswith("backwall"):
        ax.fill_between([-0.3, G.WALL_BACK_X], -1.0, LIM_Y[1], color="#d9d9d9", zorder=1, lw=0)
        ax.text(-0.2, 0.5, "벽", ha="center", fontsize=9, color=MUTED)
    if "clutter" in cond:
        for o in (G.CLUTTER if cond == "clutter" else G.CLUTTER_WALL):
            if o[0] == "box":
                _, cx, cy, sx, sy, _, yw = o
                c, s = math.cos(yw), math.sin(yw)
                pts = [(cx + c * px - s * py, cy + s * px + c * py)
                       for px, py in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2))]
                ax.add_patch(Polygon(pts, closed=True, fc="#d9d9d9", ec="#9a9a9a", lw=0.8, zorder=2))
            else:
                _, cx, cy, r, _ = o
                ax.add_patch(Circle((cx, cy), r, fc="#d9d9d9", ec="#9a9a9a", lw=0.8, zorder=2))


def draw_robot(ax, x, y, yaw, color):
    for poly in G.footprint_polys(x, y, yaw):
        ax.add_patch(Polygon(poly, closed=True, fc="none", ec=color, lw=1.0, zorder=5))


def fig_trajectories(data):
    labels = ["fuzzy", "policy_C", "policy_A"]
    conds = [c for c in ("clean", "backwall", "clutter") if data[c]]
    fig, axes = plt.subplots(len(conds), 3, figsize=(13, 4.2 * len(conds)), squeeze=False)
    for i, cond in enumerate(conds):
        for j, lab in enumerate(labels):
            ax = axes[i][j]
            rows = [r for r in data[cond] if r["label"] == lab]
            draw_dock(ax, cond)
            used = {r["start"] for r in rows}
            spots = {}                                    # 같은 자리(S4·S5)는 이름을 한 번에
            for k, (sx, sy, _) in G.TEST_STARTS.items():
                if k in used:
                    spots.setdefault((sx, sy), []).append(k)
            for (sx, sy), ks in spots.items():
                ax.plot(sx, sy, marker="+", ms=8, color=MUTED, mew=1.0, zorder=1)
                ax.annotate("·".join(ks), (sx, sy), xytext=(5, 5), textcoords="offset points", fontsize=8, color=MUTED)
            n_ok = 0
            off = []
            for r in rows:
                g = r["gt"]
                if len(g) == 0:
                    continue
                ok = r["verdict"] == "success"
                n_ok += ok
                col = OK_C if ok else FAIL_C
                ax.plot(g[:, 1], g[:, 2], color=col, lw=1.6, ls="-" if ok else "--", zorder=6)
                if g[-1, 2] > LIM_Y[1]:                   # 화면 밖(옆벽)으로 나간 경우
                    off.append(f"{r['start']}(y={g[-1, 2]:.2f}m)")
                else:
                    draw_robot(ax, g[-1, 1], g[-1, 2], g[-1, 3], col)
            if off:
                ax.text(0.40, 0.56, "↑ 옆벽까지 가서 멈춤: " + ", ".join(off), ha="center", va="top",
                        fontsize=7.5, color=TEXT, bbox=dict(fc="white", ec="none", alpha=0.8, pad=1.5), zorder=8)
            ax.set_title(f"{NAMES[lab]} — 성공 {n_ok}/{len(rows)}", fontsize=11, color=TEXT)
            ax.set_xlim(*LIM_X)
            ax.set_ylim(*LIM_Y)
            ax.set_aspect("equal")
            ax.grid(color=GRID, lw=0.6)
            ax.tick_params(labelsize=8, colors=MUTED)
            for s in ax.spines.values():
                s.set_color(GRID)
            if j == 0:
                ax.set_ylabel(f"{ROWS[cond]}\n\ny [m] (충전대 축 왼쪽 +)", fontsize=9, color=TEXT)
            if i == len(conds) - 1:
                ax.set_xlabel("x [m] (접점판에서 앞으로)", fontsize=9, color=MUTED)
    h = [plt.Line2D([], [], color=OK_C, lw=1.8, label="성공 (접점 옆 ±2cm, 방향 ±10° 안, 날개 안 닿음)"),
         plt.Line2D([], [], color=FAIL_C, lw=1.8, ls="--", label="실패"),
         plt.Line2D([], [], color="#b5651d", lw=3, label="접점판"),
         plt.Line2D([], [], color="#444444", lw=2, label="날개(60°)")]
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.012))
    fig.suptitle("Gazebo 종단 시험: 실제 ROS 2 노드(인식·퍼지·정책·기록기)로 도킹한 바퀴축 가운데 궤적 (출발점마다 1회)",
                 fontsize=12, color=TEXT)
    fig.text(0.5, 0.045, "시뮬레이션(Gazebo Harmonic, 실시간 속도) 정답 자세. 실제 로봇 성능이 아님. 네모 = 마지막 자세의 차체·접점 블록. "
             "정책 A·C는 '충전대 바로 뒤에 벽'인 2D 방에서만 배움.", ha="center", fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.06, 1, 0.97))
    out = os.path.join(FIGS, "gz_trajectories.png")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def fig_real_layout():
    data = {c: load(c, RES2) for c in ROWS2}
    conds = [c for c in ROWS2 if data[c]]
    if not conds:
        print("run2 결과 없음")
        return None
    fig, axes = plt.subplots(len(conds), 3, figsize=(13, 4.3 * len(conds) + 0.6), squeeze=False)
    for i, cond in enumerate(conds):
        for j, lab in enumerate(("fuzzy", "policy_A", "policy_C")):
            ax = axes[i][j]
            rows = [r for r in data[cond] if r["label"] == lab]
            draw_dock(ax, cond)
            spots = {}
            for k, (sx, sy, _) in G.TEST_STARTS.items():
                spots.setdefault((sx, sy), []).append(k)
            for (sx, sy), ks in spots.items():
                ax.plot(sx, sy, marker="+", ms=8, color=MUTED, mew=1.0, zorder=7)
                ax.annotate("·".join(ks), (sx, sy), xytext=(5, 5), textcoords="offset points", fontsize=8, color=TEXT)
            for r in sorted(rows, key=lambda r: r["verdict"] != "success"):
                g, ok = r["gt"], r["verdict"] == "success"
                ax.plot(g[:, 1], g[:, 2], color=OK_C if ok else FAIL_C, lw=1.1, ls="-" if ok else "--",
                        alpha=0.55 if ok else 0.95, zorder=5 if ok else 6)
                if not ok:
                    draw_robot(ax, g[-1, 1], g[-1, 2], g[-1, 3], FAIL_C)
            k = sum(r["verdict"] == "success" for r in rows)
            ax.set_title(f"{NAMES[lab]} · {ROWS2[cond]} — 성공 {k}/{len(rows)}", fontsize=11, color=TEXT)
            ax.set_xlim(*LIM_X)
            ax.set_ylim(-0.92, LIM_Y[1])
            ax.set_aspect("equal")
            ax.grid(color=GRID, lw=0.6)
            ax.tick_params(labelsize=8, colors=MUTED)
            for s in ax.spines.values():
                s.set_color(GRID)
            if j == 0:
                ax.set_ylabel("y [m] (충전대 축 왼쪽 +)", fontsize=9, color=MUTED)
            if i == len(conds) - 1:
                ax.set_xlabel("x [m] (접점판에서 앞으로)", fontsize=9, color=MUTED)
    h = [plt.Line2D([], [], color=OK_C, lw=1.8, label="성공 (접점 옆 ±2cm, 방향 ±10° 안, 날개·물건 안 닿음)"),
         plt.Line2D([], [], color=FAIL_C, lw=1.8, ls="--", label="실패 (네모 = 마지막 자세)"),
         plt.Line2D([], [], color="#b5651d", lw=3, label="접점판"),
         plt.Line2D([], [], color="#444444", lw=2, label="날개(60°)")]
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.005))
    n_rep = len(data[conds[0]]) // (3 * len(G.TEST_STARTS))
    fig.suptitle(f"시뮬레이션(Gazebo): 실물 실험 배치(충전대 뒤가 벽)에서 실제 ROS 2 노드로 도킹한 궤적 (출발점 6개 × {n_rep}회)",
                 fontsize=12, color=TEXT)
    fig.text(0.5, 0.045, "선 = 바퀴축 가운데의 정답 위치. 같은 조건의 반복은 라이다 잡음만 달라 거의 같은 길로 감(독립 시험이 아님). "
             "실제 로봇 성능이 아님.", ha="center", fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.065, 1, 0.97))
    out = os.path.join(FIGS, "gz_real_layout_trajectories.png")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


SAFETY = [  # (파일, 제목, 기준 시각 이벤트, 표시할 이벤트 {이름: 글자}, 그릴 범위 [초])
    ("enable_false", "달리는 중 /dock/enable false", "enable_false", {"enable_false": "끄기"}, (-1.5, 4)),
    ("dock_stop", "/dock_stop 잠금 → 풀기", "lock", {"lock": "잠금", "teleop_start": "사람 명령", "unlock": "풀기"}, (-1.5, 6)),
    ("teleop", "사람 개입 2초 → 자동 복귀", "teleop_start", {"teleop_start": "사람 시작", "teleop_last": "마지막 사람 명령"}, (-1.5, 5)),
    ("contact", "접점 닿음", "contact", {"contact": "접점"}, (-2, 4)),
    ("detector_kill", "달리는 중 인식 노드 죽음", "kill", {"kill": "dock_detector 죽임"}, (-1.5, 6)),
    ("final_straight", "코앞에서 충전대 안 보임 + 접점 없음", "lost", {"lost": "안 보임", "stop": "정지"}, (-1.5, 6)),
    ("no_contact", "접점 회로 고장 (인식은 됨)", "touch", {"touch": "판에 닿음"}, (-2, 12)),
]


def fig_safety():
    d0 = os.path.join(RES2, "safety")
    if not os.path.exists(os.path.join(d0, "safety_results.json")):
        print("safety 결과 없음")
        return None
    with open(os.path.join(d0, "safety_results.json"), encoding="utf-8") as fh:
        res = {r["test"]: r for r in json.load(fh)}
    fig, axes = plt.subplots(2, 4, figsize=(15, 6.6), sharey=True)
    for ax, (name, title, ref, evs, (a, b)) in zip(axes.flat, SAFETY):
        z = np.load(os.path.join(d0, f"{name}.npz"))
        ev = json.loads(str(z["events"]))
        t0, c, g = ev[ref], z["cmd"], z["gt"]
        k = 5                                             # 0.1초 간격 차분 (50Hz 정답 자세)
        sp = np.hypot(g[k:, 1] - g[:-k, 1], g[k:, 2] - g[:-k, 2]) / np.maximum(g[k:, 0] - g[:-k, 0], 1e-6)
        ax.plot(g[k:, 0] - t0, sp, color=FAIL_C, lw=1.6, zorder=3)
        ax.plot(c[:, 0] - t0, c[:, 1], ls="none", marker="o", ms=3, color=OK_C, zorder=4)
        for i, (e, text) in enumerate(evs.items()):
            if e in ev:
                x = ev[e] - t0
                ax.axvline(x, color=MUTED, lw=0.9, ls=":", zorder=1)
                ax.text(x + 0.02 * (b - a), 0.118 - 0.011 * i, text, fontsize=8, color=TEXT, va="top")
        ok = res[name]["passed"]
        ax.set_title(f"{title}\n{'○ 합격' if ok else '× 불합격'}", fontsize=10, color=TEXT)
        ax.set_xlim(a, b)
        ax.set_ylim(-0.005, 0.122)
        ax.grid(color=GRID, lw=0.6)
        ax.tick_params(labelsize=8, colors=MUTED)
        for s in ax.spines.values():
            s.set_color(GRID)
        ax.set_xlabel("기준 시각부터 [초]", fontsize=8.5, color=MUTED)
    for ax in axes[:, 0]:
        ax.set_ylabel("속도 [m/s]", fontsize=9, color=MUTED)
    ax = axes.flat[-1]
    ax.set_axis_off()
    ax.legend(handles=[plt.Line2D([], [], ls="none", marker="o", ms=5, color=OK_C, label="/cmd_vel 직진 명령 (점 하나 = 메시지 하나)"),
                       plt.Line2D([], [], color=FAIL_C, lw=1.8, label="로봇이 실제로 움직인 속도(정답)")],
              loc="center left", frameon=False, fontsize=9)
    fig.suptitle("시뮬레이션(Gazebo): 정지·잠금·개입 시험 (퍼지 노드, 각 1회)", fontsize=12, color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    out = os.path.join(FIGS, "gz_safety_traces.png")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def fig_layout_2d():
    path = os.path.join(HERE, "results", "compare_2d.csv")
    if not os.path.exists(path):
        print("compare_2d.csv 없음")
        return None
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    labels = ["fuzzy", "policy_C", "policy_A"]
    lays = [("near", "충전대 뒤 1~25cm에 벽 (학습과 같음)", OK_C), ("far", "벽이 1.5m 이상 떨어짐 (실험 절차)", FAIL_C)]
    fig, ax = plt.subplots(figsize=(8.4, 4.6))
    wbar = 0.34
    for li, (lay, name, col) in enumerate(lays):
        for j, lab in enumerate(labels):
            rr = [r for r in rows if r["label"] == lab and r["layout"] == lay]
            k, n = sum(int(r["success"]) for r in rr), sum(int(r["n"]) for r in rr)
            lo, hi = wilson(k, n)
            x = j + (li - 0.5) * (wbar + 0.03)
            ax.bar(x, 100 * k / n, width=wbar, color=col, label=name if j == 0 else None, zorder=2)
            ax.errorbar(x, 100 * k / n, yerr=[[max(0.0, 100 * (k / n - lo))], [max(0.0, 100 * (hi - k / n))]], fmt="none",
                        ecolor="#333333", elinewidth=1, capsize=3, zorder=3)
            ax.text(x, 100 * hi + 2, f"{k}/{n}", ha="center", va="bottom", fontsize=8.5, color=TEXT)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels([NAMES[l] for l in labels], fontsize=10, color=TEXT)
    ax.set_ylim(0, 115)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel("성공률 [%]", fontsize=9, color=MUTED)
    ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
    ax.tick_params(labelsize=8, colors=MUTED)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.legend(frameon=False, fontsize=9, loc="upper right", bbox_to_anchor=(1.0, 1.02), ncol=1)
    ax.set_title("충전대 뒤 벽 위치에 따른 성공률 (2D 시뮬레이터, 깨끗함, 출발점 S1~S6 × 50회)", fontsize=11, color=TEXT)
    gz = gz_summary()
    fig.text(0.5, 0.015, "오차막대 = 95% Wilson 신뢰구간. 같은 경향을 Gazebo(출발점마다 1회)에서도 봄: " + gz,
             ha="center", fontsize=8, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    out = os.path.join(FIGS, "gz_layout_effect_2d.png")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def gz_summary():
    parts = []
    for cond, name in (("backwall", "뒤 벽 가까이"), ("clean", "멀리")):
        rows = load(cond)
        s = []
        for lab, short in (("fuzzy", "퍼지"), ("policy_C", "C"), ("policy_A", "A")):
            rr = [r for r in rows if r["label"] == lab]
            if rr:
                s.append(f"{short} {sum(r['verdict'] == 'success' for r in rr)}/{len(rr)}")
        parts.append(f"{name} " + "·".join(s))
    return ", ".join(parts)


def top_px(x, y, z=G.WHEEL_R, w=1600, h=1000, cam=(0.45, 0.0, 2.0), hfov=1.0):
    """위 카메라(make_world.py, 아래를 봄)에서 높이 z인 점 -> 화면 픽셀."""
    f = (w / 2) / math.tan(hfov / 2)
    depth = cam[2] - z
    return w / 2 + f * (np.asarray(x) - cam[0]) / depth, h / 2 - f * (np.asarray(y) - cam[1]) / depth


def fig_render():
    if not os.path.exists(os.path.join(RENDER, "top_bg.png")):
        print("카메라 원본 없음:", RENDER)
        return []
    with open(os.path.join(RENDER, "info.json"), encoding="utf-8") as fh:
        info = json.load(fh)
    bg = plt.imread(os.path.join(RENDER, "top_bg.png"))[..., :3]
    frames = sorted(glob.glob(os.path.join(RENDER, "top_[0-9][0-9].png")))
    out_img = bg.copy()
    for k, f in enumerate(frames):
        fr = plt.imread(f)[..., :3]
        mask = np.abs(fr - bg).max(axis=2) > 0.08
        a = 1.0 if k == len(frames) - 1 else 0.25 + 0.45 * k / max(1, len(frames) - 1)
        out_img[mask] = a * fr[mask] + (1 - a) * out_img[mask]
    gt = np.load(os.path.join(RES, info["world"], info["episode"]))["gt"]
    u, v = top_px(gt[:, 1], gt[:, 2])
    fig, ax = plt.subplots(figsize=(10, 6.6))
    ax.imshow(out_img)
    ax.plot(u, v, color="#ffffff", lw=3.2, alpha=0.9)
    ax.plot(u, v, color=OK_C if info["verdict"] == "success" else FAIL_C, lw=1.6)
    ax.set_axis_off()
    ax.set_title(f"Gazebo 화면(위에서 내려다봄): {info['title']}, 실제 ROS 2 노드로 도킹", fontsize=11, color=TEXT)
    fig.text(0.5, 0.02, "Gazebo 카메라 화면에 같은 에피소드의 자세 7개를 겹침(잔상, 마지막이 진함). 선 = 바퀴축 가운데 궤적. "
             "노란 십자 = 출발점 S1~S6. 시뮬레이션 화면이며 실제 로봇 사진이 아님.", ha="center", fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    out1 = os.path.join(FIGS, "gz_render_top.png")
    fig.savefig(out1, dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
    for ax, name, t in zip(axes, ("persp_mid.png", "persp_end.png"), ("다가가는 중", "도킹 (접점 닿음)")):
        ax.imshow(plt.imread(os.path.join(RENDER, name)))
        ax.set_axis_off()
        ax.set_title(t, fontsize=11, color=TEXT)
    fig.suptitle(f"Gazebo 화면(비스듬히): {info['title']}", fontsize=12, color=TEXT)
    fig.text(0.5, 0.02, "주황 = 접점 블록(범퍼 앞 4cm), 갈색 판 = 접점판(폭 8cm), 파랑 = 날개(20cm, 60°). "
             "시뮬레이션 화면이며 실제 로봇 사진이 아님.", ha="center", fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    out2 = os.path.join(FIGS, "gz_render_persp.png")
    fig.savefig(out2, dpi=150)
    plt.close(fig)
    return [out1, out2]


def main():
    os.makedirs(FIGS, exist_ok=True)
    data = {c: load(c) for c in ("clean", "backwall", "clutter")}
    outs = [fig_real_layout(), fig_safety()] + fig_render() + [fig_trajectories(data), fig_layout_2d()]
    for o in outs:
        if o:
            print("그림:", o)


if __name__ == "__main__":
    main()

"""발표·보고서용 설계 그림 6장을 만든다 (figs/*.png).

실행 (project/presentation 폴더에서):
    .venv/Scripts/python make_diagrams.py            # 전부
    .venv/Scripts/python make_diagrams.py system     # 이름 일부로 골라서

숫자의 출처는 README(2026-12-12 기준)와 project/learning/dock_config.py다.
노드 이름(dock_detector, fuzzy_dock, policy_node, episode_recorder)은 구현 계획 기준이다.
"""
import math
import sys

from matplotlib.patches import Arc, FancyBboxPatch, Polygon, Rectangle

from diagram_style import (FS_HEAD, FS_NAME, FS_SUB, INK, LINE, PAL, SUB, arrow, box, container,
                           label, new_fig, path_arrow, save)

C_AUTO = PAL["pi"][1]
C_HUMAN = PAL["human"][1]
C_DATA = PAL["data"][1]
C_ESP = PAL["esp"][1]
C_DESK = PAL["desk"][1]
C_HW = PAL["hw"][1]


# --------------------------------------------------------------------------- a. 시스템 구성
def fig_system():
    fig, ax = new_fig(12, 8.4)          # 144 x 100.8
    W = 144

    # ---- 데스크탑
    container(ax, 1, 84, W - 2, 15.5, "desk", "데스크탑",
              "WSL2 Ubuntu 24.04 · ROS 2 Jazzy · RTX 4070 SUPER 12GB · 같은 공유기에 연결(데스크탑 유선, Pi Wi-Fi)")
    box(ax, 4, 85.5, 44, 8.5, "desk", "2D 시뮬레이터 · 학습", "선생 시연 → 정책 (PyTorch)")
    box(ax, 62, 85.5, 30, 8.5, "desk", "RViz", "라이다 · 위치 화면")
    box(ax, 104, 85.5, 37, 8.5, "human", "키보드 조종 (사람 개입)", "teleop_twist_keyboard")

    # ---- Raspberry Pi 5
    container(ax, 25, 36, W - 26, 42, "pi", "Raspberry Pi 5 (8GB)", "Ubuntu 24.04 · ROS 2 Jazzy")
    c1, c2, c3, cw = 29, 69, 113, 26
    r1, r2, r3, rh = 63, 51, 39.5, 9
    box(ax, c1, r1, cw, rh, "pi", "dock_detector", "V자 인식 → d, α")
    box(ax, c2, r1, cw, rh, "pi", "fuzzy_dock", "퍼지 규칙 15개 (고전)")
    box(ax, c1, r2, cw, rh, "pi", "rplidar_ros", "라이다 드라이버")
    box(ax, c2, r2, cw, rh, "pi", "policy_node", "180빔 → MLP (학습)")
    box(ax, c3, r2, 27, r1 + rh - r2, "pi", "twist_mux", "우선순위\n사람 > 자동")
    box(ax, c1, r3, cw, rh, "data", "episode_recorder", "npz·CSV → 학습 데이터")
    box(ax, c3, r3, 27, rh, "pi", "micro-ROS agent", "USB 시리얼 중계")

    # ---- 라이다 (Pi 왼쪽, USB)
    box(ax, 1, r2 + rh / 2 - 6.5, 21, 13, "hw", "RPLIDAR C1", "360° 2D 라이다\nUSB 연결 · 약 10 Hz")
    arrow(ax, (22, r2 + rh / 2), (c1, r2 + rh / 2), color=C_HW)

    # Pi 안 화살표
    arrow(ax, (c1 + cw / 2, r2 + rh), (c1 + cw / 2, r1), color=LINE)
    label(ax, c1 + cw / 2 + 6.5, r2 + rh + 1.5, "/scan", color=LINE, bg=None)
    arrow(ax, (c1 + cw, r2 + rh / 2), (c2, r2 + rh / 2), color=LINE)
    label(ax, (c1 + cw + c2) / 2, r2 + rh / 2 + 2.2, "/scan", color=LINE, bg=None)
    arrow(ax, (c1 + cw, r1 + rh / 2), (c2, r1 + rh / 2), color=LINE)
    label(ax, (c1 + cw + c2) / 2, r1 + rh / 2 + 2.2, "d, α", color=LINE, bg=None)
    arrow(ax, (c2 + cw, r1 + rh / 2), (c3, r1 + rh / 2), color=C_AUTO)
    label(ax, (c2 + cw + c3) / 2, r1 + rh / 2 + 2.2, "/cmd_vel_auto", color=C_AUTO, bg=None)
    arrow(ax, (c2 + cw, r2 + rh / 2), (c3, r2 + rh / 2), color=C_AUTO)
    label(ax, (c2 + cw + c3) / 2, r2 + rh / 2 + 2.2, "/cmd_vel_auto", color=C_AUTO, bg=None)
    arrow(ax, (c3 + 13.5, r2), (c3 + 13.5, r3 + rh), color=LINE)
    label(ax, c3 + 13.5 + 7, r3 + rh + 1.25, "/cmd_vel", color=LINE, bg=None)
    arrow(ax, (c1 + cw / 2, r2), (c1 + cw / 2, r3 + rh), color=C_DATA, ls="--")
    arrow(ax, (c3, r3 + rh / 2), (c1 + cw, r3 + rh / 2), color=C_DATA, ls="--")
    label(ax, (c1 + cw + c3) / 2, r3 + rh / 2 + 2.2, "기록: /scan · /cmd_vel · /odom · /dock_contact",
          color=C_DATA, bg=None, fs=12.5)

    # 데스크탑 ↔ Pi (Wi-Fi)
    arrow(ax, (c3 + 13.5, 85.5), (c3 + 13.5, r1 + rh), color=C_HUMAN, lw=2.4)
    label(ax, c3 + 13.5, 81, "/cmd_vel_teleop", color=C_HUMAN)
    arrow(ax, (77, 78), (77, 85.5), color=C_DESK)
    label(ax, 77, 81, "/scan · /odom", color=C_DESK)
    arrow(ax, (38, 78), (38, 85.5), color=C_DATA, ls="--", both=True)
    label(ax, 38, 81, "데이터 ↑  모델 ↓", color=C_DATA)

    # ---- ESP32
    # 12/12 안전 수정판 main.cpp 기준: 태스크 3개(motor 10 ms, imu 10 ms, comm 20 ms). 따로 있던 감시 태스크는 없앰
    container(ax, 1, 13, W - 2, 18, "esp", "ESP32 DevKitC",
              "FreeRTOS 태스크 3개 · micro-ROS · 12/12 수정판, 실물 미시험")
    ey, eh = 14, 12.8
    box(ax, 4, ey, 43, eh, "esp", "motor 10 ms (100 Hz)",
        "엔코더(PCNT) → 바퀴 PI → PWM\n명령 0.2 s 끊김 → 정지\n폭주 감지 → STBY LOW", sub_fs=12)
    box(ax, 50, ey, 21, eh, "esp", "imu 10 ms", "MPU-6050\n자이로 · 가속도")
    box(ax, 74, ey, 67, eh, "esp", "comm 20 ms · micro-ROS 클라이언트",
        "받음 /cmd_vel · /motor_test(시험용)\n보냄 /odom · /imu · /dock_contact (50 Hz)\n"
        "/esp32_status (10 Hz) · /battery_voltage (1 Hz)", sub_fs=12)
    arrow(ax, (c3 + 13.5, r3), (c3 + 13.5, ey + eh), color=C_ESP, lw=2.6, both=True)
    label(ax, c3 + 13.5, 33.2, "USB 921600 bps", color=C_ESP)

    # ---- 센서·구동부
    container(ax, 1, 1, 105, 10, "hw")
    hy, hh = 2, 8
    box(ax, 4, hy, 26, hh, "hw", "TB6612 · 모터 ×2", "PWM ↓ · 엔코더 A/B ↑", fs=13.5, sub_fs=12)
    box(ax, 52, hy, 15.5, hh, "hw", "MPU-6050", "I2C 21/22", fs=13.5, sub_fs=12)
    box(ax, 69.5, hy, 16, hh, "hw", "동테이프 접점", "GPIO23", fs=13.5, sub_fs=12)
    box(ax, 87, hy, 18, hh, "hw", "배터리 분압", "GPIO34(연결 전)", fs=13.5, sub_fs=12)
    arrow(ax, (17, hy + hh), (17, ey), color=C_HW, both=True)
    for xc in (59.75, 77.5, 96):
        arrow(ax, (xc, hy + hh), (xc, ey), color=C_HW)

    # ---- 범례 (2 x 2)
    items = [(108, 8.0, LINE, "-", "ROS 2 토픽"), (108, 4.4, C_DATA, "--", "기록 · 파일"),
             (127, 8.0, C_HUMAN, "-", "사람 명령"), (127, 4.4, C_AUTO, "-", "자동 명령")]
    for lx, ly, col, ls, txt in items:
        ax.plot([lx, lx + 5], [ly, ly], color=col, lw=2.4, ls=ls)
        label(ax, lx + 6.2, ly, txt, color=INK, fs=12, bold=False, ha="left", bg=None)
    return save(fig, "system_architecture")


# --------------------------------------------------------------------------- b. 도킹 한 번의 흐름도
def diamond(ax, cx, cy, w, h, text, kind="plain", fs=FS_NAME):
    f, e = PAL[kind]
    ax.add_patch(Polygon([(cx - w / 2, cy), (cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2)],
                         closed=True, fc="white" if kind == "plain" else f, ec=e, lw=1.8, zorder=3))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs, fontweight="bold", color=INK, zorder=4,
            linespacing=1.1)


def terminal(ax, x, y, w, h, kind, name, sub=None, fs=FS_NAME):
    f, e = PAL[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={h / 2}",
                                fc=f, ec=e, lw=2.0, zorder=3))
    if sub:
        ax.text(x + w / 2, y + h * 0.68, name, ha="center", va="center", fontsize=fs, fontweight="bold",
                color=e, zorder=4)
        ax.text(x + w / 2, y + h * 0.3, sub, ha="center", va="center", fontsize=FS_SUB - 0.5, color=SUB,
                zorder=4, linespacing=1.1)
    else:
        ax.text(x + w / 2, y + h / 2, name, ha="center", va="center", fontsize=fs, fontweight="bold",
                color=e, zorder=4)


def fig_flow():
    fig, ax = new_fig(8.5, 10)          # 102 x 120
    cx = 51
    terminal(ax, 33, 113, 36, 6, "plain", "도킹 에피소드 시작")
    box(ax, 14, 101, 74, 8.5, "plain", "충전대 앞 0.5~1.2 m에 로봇을 놓음",
        "실물: 손으로 · 시뮬레이션: 무작위 (옆 ±0.3 m, 방향 ±30°)")
    box(ax, 26, 89.5, 50, 8, "hw", "라이다 스캔  /scan", "360°, 약 10 Hz (0.1 s마다 한 번)")
    arrow(ax, (cx, 113), (cx, 109.5))
    arrow(ax, (cx, 101), (cx, 97.5))
    arrow(ax, (cx, 89.5), (cx, 86.5))
    diamond(ax, cx, 82, 30, 9, "어느 방식?")

    lx, rx, bw = 9, 57, 37
    box(ax, lx, 63, bw, 10.5, "pi", "V자 인식", "등록 위치 근처 점 → 두 직선\n→ 거리 d, 방향 α")
    box(ax, lx, 49.5, bw, 9.5, "pi", "퍼지 규칙 15개", "d 3단계 × α 5단계 → v, ω")
    box(ax, rx, 63, bw, 10.5, "data", "스캔을 180칸으로", "2° 간격, 0.05~3.0 m\n→ 0~1로 맞춤")
    box(ax, rx, 49.5, bw, 9.5, "data", "MLP 정책", "180 → 256 → 256 → 2 (v, ω)")
    path_arrow(ax, [(cx - 15, 82), (lx + bw / 2, 82), (lx + bw / 2, 73.5)], color=C_AUTO)
    path_arrow(ax, [(cx + 15, 82), (rx + bw / 2, 82), (rx + bw / 2, 73.5)], color=C_DATA)
    label(ax, lx + bw / 2 + 1, 84.3, "고전 방식", color=C_AUTO, bg=None)
    label(ax, rx + bw / 2 - 1, 84.3, "학습 방식", color=C_DATA, bg=None)
    arrow(ax, (lx + bw / 2, 63), (lx + bw / 2, 59), color=C_AUTO)
    arrow(ax, (rx + bw / 2, 63), (rx + bw / 2, 59), color=C_DATA)
    ax.plot([lx + bw / 2, lx + bw / 2, rx + bw / 2, rx + bw / 2], [49.5, 46, 46, 49.5], color=LINE, lw=2,
            zorder=4)
    arrow(ax, (cx, 46), (cx, 43.5))
    label(ax, cx, 47.6, "/cmd_vel_auto", color=C_AUTO, bg=None)

    diamond(ax, cx, 39, 30, 9, "키보드 개입?", kind="plain")
    box(ax, 71, 34.5, 28.5, 9, "human", "사람 명령 우선", "/cmd_vel_teleop\n개입 구간 기록", name_color=C_HUMAN)
    arrow(ax, (cx + 15, 39), (71, 39), color=C_HUMAN)
    label(ax, cx + 18.5, 41.2, "예", color=C_HUMAN, bg=None)
    label(ax, cx + 3.5, 32.6, "아니오", color=LINE, bg=None, ha="left")
    arrow(ax, (cx, 34.5), (cx, 31))
    box(ax, 22, 23, 58, 8, "esp", "twist_mux → /cmd_vel → ESP32", "바퀴 속도 PI 100 Hz → TB6612 → 모터")
    path_arrow(ax, [(85.25, 34.5), (85.25, 27), (80, 27)], color=C_HUMAN)

    arrow(ax, (cx, 23), (cx, 20.5))
    diamond(ax, cx, 16, 36, 10, "접점 닿음?\n/dock_contact", fs=13.5)
    terminal(ax, 72, 11.5, 28, 9, "ok", "성공", "옆 ±2 cm·각도 ±10° 안\n실물은 기록지로 확인")
    arrow(ax, (cx + 18, 16), (72, 16), color=C_AUTO)
    label(ax, cx + 19.8, 18.2, "예", color=C_AUTO, bg=None)
    arrow(ax, (cx, 11.5), (cx, 9.0))
    label(ax, cx + 2, 10.3, "아니오", color=LINE, bg=None, ha="left")
    diamond(ax, cx, 4.6, 32, 8.4, "시간 초과·충돌?", fs=14)
    terminal(ax, 72, 0.6, 28, 8, "bad", "실패", "원인 분류해서 기록")
    arrow(ax, (cx + 16, 4.6), (72, 4.6), color=C_HUMAN)
    label(ax, cx + 18.5, 6.8, "예", color=C_HUMAN, bg=None)
    path_arrow(ax, [(cx - 16, 4.6), (3, 4.6), (3, 93.5), (26, 93.5)], color=LINE)
    label(ax, cx - 20, 6.8, "아니오", color=LINE, bg=None)
    label(ax, 5.2, 40, "다음 제어 주기 (0.1 s)", color=SUB, bg="white", rot=90, fs=12.5, bold=False)
    return save(fig, "docking_flowchart", dpi=300)


# --------------------------------------------------------------------------- c. 모방학습 데이터 루프
def curved(ax, p1, p2, rad, color, lw=2.6, ls="-"):
    from matplotlib.patches import FancyArrowPatch
    ax.add_patch(FancyArrowPatch(p1, p2, connectionstyle=f"arc3,rad={rad}", arrowstyle="-|>",
                                 mutation_scale=22, color=color, lw=lw, ls=ls, zorder=4))


def fig_loop():
    fig, ax = new_fig(12, 7)            # 144 x 84
    # 한 번만 하는 앞부분
    box(ax, 2, 65, 36, 16, "desk", "① 선생 시연 (시뮬레이션)",
        "정답 위치를 아는 자동 시연자\n무작위 출발점 · 장애물 0~4개\n→ (라이다 180칸, v, ω) 쌍")
    box(ax, 44, 65, 30, 16, "data", "② 정책 A 학습",
        "행동 복제 (BC)\nMLP 180→256→256→2\n데스크탑 GPU")
    box(ax, 80, 65, 38, 16, "pi", "③ 로봇에 배포",
        "가중치 .npz → Pi 5\nnumpy로 실행 (목표 10 Hz 이상)\n→ 성공률 측정")
    arrow(ax, (38, 73), (44, 73), lw=2.6, ms=22)
    arrow(ax, (74, 73), (80, 73), lw=2.6, ms=22)

    # 루프
    box(ax, 112, 30, 30, 21, "human", "④ 사람 개입",
        "실패하려는 순간\n키보드로 넘겨받아\n바로잡음", name_color=C_HUMAN)
    box(ax, 80, 2, 38, 19, "data", "⑤ 개입 데이터",
        "틀어진 장면 +\n되돌아오는 사람 명령\n기록 노드 → 같은 형식 .npz")
    box(ax, 50, 30, 32, 21, "data", "⑥ 미세조정",
        "시뮬 데이터 + 개입 데이터\n→ 정책 C_real")
    curved(ax, (118, 68), (127, 51), -0.35, C_HUMAN)
    curved(ax, (127, 30), (118, 11), -0.35, C_DATA)
    curved(ax, (80, 11), (66, 30), -0.35, C_DATA)
    curved(ax, (66, 51), (84, 65), -0.35, C_AUTO)
    label(ax, 97, 47, "실물 데이터 루프", color=C_DATA, fs=19, bg=None)
    label(ax, 97, 41.5, "HG-DAgger 방식", color=C_DATA, fs=14, bg=None)
    label(ax, 97, 36.5, "이번 학기: 1회차 목표", color=SUB, fs=12.5, bold=False, bg=None)
    label(ax, 135, 61, "실패할 때", color=C_HUMAN, fs=12.5, bg=None)
    label(ax, 136.5, 21, "기록", color=C_DATA, fs=12.5, bg=None)
    label(ax, 62, 17.5, "데이터 합치기", color=C_DATA, fs=12.5, bg=None)
    label(ax, 56, 59.5, "C_real 다시 배포", color=C_AUTO, fs=12.5, bg=None)

    # 왜 개입 데이터인가
    ax.add_patch(FancyBboxPatch((2, 2), 42, 55, boxstyle="round,pad=0,rounding_size=1.2", fc="#FAFAFA",
                                ec="#DADCE0", lw=1.5, zorder=1))
    ax.text(4.5, 54, "왜 사람 개입 데이터인가", ha="left", va="top", fontsize=15, fontweight="bold",
            color=INK, zorder=2)
    # C_sim(2D 시뮬레이터, 자동 선생 교정)과 C_real(실물, 사람 키보드 개입)을 구분 (12/12 리뷰 1-1)
    lines = ["시연만 본 정책은 경로를", "벗어나면 돌아오는 법을 모름",
             "", "틀어진 순간에 사람이 고친", "'회복' 장면을 모아 다시 학습",
             "", "비교 대상", "퍼지 = 사람이 쓴 규칙", "A = 시뮬레이션 시연만 (BC)",
             "C_sim = 시뮬 자동 선생 교정 3회차", "    (사람 개입 아님)", "C_real = A + 실물 키보드 개입"]
    y = 47.5
    for ln in lines:
        if ln == "":
            y -= 2.2
            continue
        bold = ln == "비교 대상"
        ax.text(4.5, y, ln, ha="left", va="center", fontsize=13.5, color=INK if bold else SUB,
                fontweight="bold" if bold else "normal", zorder=2)
        y -= 4.2
    return save(fig, "data_loop")


# --------------------------------------------------------------------------- d. 시퀀스 다이어그램
def fig_sequence():
    fig, ax = new_fig(12, 7.5)          # 144 x 90
    parts = [("RPLIDAR C1", "hw"), ("rplidar_ros", "pi"), ("policy_node", "pi"), ("키보드\n(사람)", "human"),
             ("twist_mux", "pi"), ("episode_\nrecorder", "data"), ("micro-ROS\nagent", "pi"), ("ESP32", "esp"),
             ("TB6612\n+ 모터", "hw")]
    x0, dx, top = 8.5, 15.9, 89
    X = [x0 + i * dx for i in range(len(parts))]
    for x, (n, k) in zip(X, parts):
        box(ax, x - 7.3, top - 8, 14.6, 7.5, k, n, fs=13, name_color=PAL[k][1], lw=2.0)
        ax.plot([x, x], [top - 8, 2], color="#9AA0A6", lw=1.3, ls=(0, (4, 3)), zorder=1)

    def msg(i, j, y, text, color=LINE, ls="-", fs=12.5):
        arrow(ax, (X[i], y), (X[j], y), color=color, ls=ls, lw=2.0, ms=15)
        label(ax, (X[i] + X[j]) / 2, y + 1.6, text, color=color, fs=fs, bg="white", pad=0.05)

    def note(i, y, text, kind="plain", w=None, cx=None):
        w = w or (len(text) * 1.25 + 3)
        cx = X[i] if cx is None else cx
        f, e = PAL[kind]
        ax.add_patch(FancyBboxPatch((cx - w / 2, y - 1.9), w, 3.8, boxstyle="round,pad=0,rounding_size=0.6",
                                    fc="#FFFDE7", ec="#C9B458", lw=1.2, zorder=5))
        ax.text(cx, y, text, ha="center", va="center", fontsize=12, color=INK, zorder=6)

    def frame(y0, y1, tag, color):
        ax.add_patch(FancyBboxPatch((1, y0), 142, y1 - y0, boxstyle="round,pad=0,rounding_size=0.8",
                                    fc="none", ec=color, lw=1.6, zorder=0.5))
        ax.text(2.2, y1 - 0.4, tag, ha="left", va="top", fontsize=12.5, fontweight="bold", color=color,
                bbox=dict(boxstyle="square,pad=0.25", fc="white", ec=color, lw=1.2), zorder=6)

    # 한 제어 주기
    frame(26.6, 80.6, "loop  한 제어 주기 (약 0.1 s, 라이다 10 Hz)", C_AUTO)
    msg(0, 1, 72.6, "거리값 (USB)", color=C_HW)
    msg(1, 2, 68.6, "/scan")
    msg(1, 5, 64.6, "/scan (기록)", color=C_DATA, ls="--")
    note(2, 61.2, "180칸 → MLP → v, ω", w=21)
    msg(2, 4, 55.9, "/cmd_vel_auto", color=C_AUTO)
    msg(4, 6, 52.4, "/cmd_vel")
    msg(6, 7, 48.4, "/cmd_vel", color=C_ESP)
    note(7, 44.8, "바퀴 PI 100 Hz", w=16)
    msg(7, 8, 39.7, "PWM", color=C_ESP)
    msg(8, 7, 36.2, "엔코더", color=C_HW, ls="--")
    msg(7, 6, 32.2, "/odom · /dock_contact", color=C_ESP, ls="--")
    msg(6, 5, 28.3, "/odom · /dock_contact (기록)", color=C_DATA, ls="--")

    # 사람 개입
    frame(7.6, 25.4, "alt  키보드를 누르는 동안 (사람 개입)", C_HUMAN)
    msg(3, 4, 19.2, "/cmd_vel_teleop", color=C_HUMAN)
    msg(3, 5, 14.8, "개입 구간 기록", color=C_HUMAN, ls="--")
    msg(4, 6, 10.4, "/cmd_vel = 사람 명령", color=C_HUMAN)
    note(7, 3.6, "명령이 0.2 s 끊기면 motor 태스크가 정지 (실물 미시험)", w=56, cx=114)
    return save(fig, "sequence_diagram")


# --------------------------------------------------------------------------- e. 전원 배선 + 핀맵
def fig_power():
    fig, ax = new_fig(12, 7.5)          # 144 x 90
    RED = "#C5221F"

    def wire(pts, lw=3.2, color=RED):
        ax.plot([q[0] for q in pts], [q[1] for q in pts], color=color, lw=lw, zorder=2,
                solid_joinstyle="miter", solid_capstyle="butt")

    def dot(x, y, tag):
        ax.add_patch(plt_circle((x, y), 1.0, RED))
        ax.text(x - 2, y, tag, ha="right", va="center", fontsize=11.5, color=SUB, zorder=6)

    mx = 13
    box(ax, 1, 79, 24, 10, "hw", "배터리 3S", "10.8 V · 2500 mAh")
    box(ax, 1, 67.5, 24, 7, "bad", "퓨즈 5 A", fill="white", name_color=RED)
    box(ax, 1, 50, 24, 7, "hw", "로커 스위치")
    wire([(mx, 79), (mx, 74.5)])
    wire([(mx, 67.5), (mx, 57)])
    wire([(mx, 50), (mx, 45)])
    ax.text(mx + 1.5, 76.8, "L0", fontsize=11.5, color=SUB, va="center")
    dot(mx, 62, "L1")
    dot(mx, 45, "L2")
    wire([(mx, 62), (31, 62)])
    box(ax, 31, 58, 29, 8, "hw", "충전구 DC 잭", "충전기 12.6 V · 가운데 +")
    # 세 갈래
    cA, cB, cC = 13, 42, 71
    wire([(mx, 45), (cC, 45)])
    wire([(cA, 45), (cA, 39)])
    wire([(cB, 45), (cB, 39)])
    wire([(cC, 45), (cC, 39)], color=C_ESP, lw=2.2)
    box(ax, 1, 31, 24, 8, "pi", "DFR0884 강압", "5.1 V (실측 5.09 V)")
    box(ax, 30, 31, 24, 8, "esp", "XL4016 강압", "6.0 V (실측 5.97 V)")
    box(ax, 59, 31, 24, 8, "plain", "분압 1/8.5", "10kΩ×3 + 1kΩ×4")
    wire([(cA, 31), (cA, 27)], color=C_AUTO, lw=2.6)
    wire([(cB, 31), (cB, 27)], color=C_ESP, lw=2.6)
    wire([(cC, 31), (cC, 27)], color=C_ESP, lw=2.0)
    box(ax, 1, 18, 24, 9, "pi", "Raspberry Pi 5", "USB-C · 라이다와\nESP32에 USB 전원", sub_fs=12)
    box(ax, 30, 18, 24, 9, "esp", "TB6612 VM", "모터 ×2 (납땜 후)", sub_fs=12)
    box(ax, 59, 18, 24, 9, "esp", "ESP32 GPIO34", "12.6 V → 1.48 V", sub_fs=12)

    # GND 메모
    ax.add_patch(FancyBboxPatch((1, 1), 84, 14.5, boxstyle="round,pad=0,rounding_size=1.0", fc="#FAFAFA",
                                ec="#9AA0A6", lw=1.4, zorder=1))
    ax.text(3, 13.3, "GND (-) 연결", fontsize=13.5, fontweight="bold", color=INK, va="center")
    g = ["배터리 - → L3 (DC 잭 -, DFR0884 IN-) → L4 (XL4016 IN-, 분압 아래 끝)",
         "모터 전류 귀환: XL4016 OUT- ─ 굵고 짧은 선 ─ TB6612 GND",
         "신호 기준: TB6612 GND ─ 점퍼 1가닥 ─ ESP32 GND (끊지 않고 길만 나눔)"]
    for k, t in enumerate(g):
        ax.text(3, 9.7 - k * 3.4, t, fontsize=12.2, color=SUB, va="center")

    # 설계 요점
    ax.add_patch(FancyBboxPatch((31, 68), 54, 21, boxstyle="round,pad=0,rounding_size=1.0", fc="#FAFAFA",
                                ec="#9AA0A6", lw=1.4, zorder=1))
    ax.text(33, 86.6, "전원 설계 요점 (12/9 확정)", fontsize=13.5, fontweight="bold", color=INK, va="center")
    pts = ["퓨즈를 배터리 바로 뒤에: 충전구 합선도 막음",
           "10.2 V 아래면 Pi 종료하도록 설계 (실물 미시험)",
           "모터 귀환선과 신호 기준선을 나눔",
           "실측 0~7단계 통과 (12/10~11, 멀티미터)"]
    for k, t in enumerate(pts):
        ax.text(33, 82.6 - k * 3.9, "· " + t, fontsize=12.2, color=SUB, va="center")

    # 핀맵 표
    tx, tw = 89, 54
    ax.text(tx, 87.5, "ESP32 신호 핀맵", fontsize=FS_HEAD, fontweight="bold", color=C_ESP, va="center")
    rows = [("TB6612 왼쪽 PWMA/AIN1/AIN2", "27 / 26 / 25"),
            ("TB6612 오른쪽 PWMB/BIN1/BIN2", "14 / 13 / 33"),
            ("TB6612 STBY", "32"),
            ("엔코더 왼쪽 A / B", "16 / 17"),
            ("엔코더 오른쪽 A / B", "18 / 19"),
            ("MPU-6050 SDA / SCL", "21 / 22"),
            ("도킹 접점 (추천안)", "23"),
            ("배터리 전압 (ADC1)", "34"),
            ("Pi 5 ↔ ESP32", "USB, 921600 bps"),
            ("3.3 V 공급", "TB6612 VCC · 엔코더 · IMU")]
    rh, y = 6.2, 84
    for k, (a, b) in enumerate(rows):
        fc = "#FFFFFF" if k % 2 else "#FEF7EE"
        ax.add_patch(Rectangle((tx, y - rh), tw, rh, fc=fc, ec="#E8D5BE", lw=0.8, zorder=1))
        ax.text(tx + 1.2, y - rh / 2, a, fontsize=12.2, color=INK, va="center")
        ax.text(tx + tw - 1.2, y - rh / 2, b, fontsize=12.5, color=C_ESP, fontweight="bold", va="center",
                ha="right")
        y -= rh
    ax.text(tx, y - 3.2, "· PWM 20 kHz, 10비트 · 엔코더는 PCNT 4체배", fontsize=12, color=SUB, va="center")
    ax.text(tx, y - 6.8, "· 쓰지 않는 핀: 6~11, 1·3(USB), 0·2·5·12·15", fontsize=12, color=SUB, va="center")
    ax.text(tx, y - 10.4, "· 터미널 쉴드 V 점퍼는 반드시 3.3 V", fontsize=12, color=RED, va="center",
            fontweight="bold")
    return save(fig, "power_wiring")


def plt_circle(xy, r, color):
    from matplotlib.patches import Circle
    return Circle(xy, r, fc=color, ec=color, zorder=5)


# --------------------------------------------------------------------------- f. 충전대 치수 (위에서 본 모습)
def fig_dock():
    import matplotlib.pyplot as plt
    # 값: README I단계 2번, project/learning/dock_config.py (2026-12-12)
    PLATE_W, ARM_LEN, ARM_DEG = 0.08, 0.20, 60.0
    ca, sa = math.cos(math.radians(ARM_DEG)), math.sin(math.radians(ARM_DEG))
    tipx, tipy = PLATE_W / 2 + ARM_LEN * sa, ARM_LEN * ca          # (0.2132, 0.100)
    DOCK_C = "#3C4043"

    fig = plt.figure(figsize=(12, 7.0), facecolor="white")
    a1 = fig.add_axes([0.01, 0.215, 0.63, 0.72])
    a2 = fig.add_axes([0.67, 0.215, 0.32, 0.72])
    for a in (a1, a2):
        a.set_aspect("equal")
        a.axis("off")
    fig.text(0.02, 0.965, "충전대(잘린 V자)와 로봇 앞부분 — 위에서 본 모습", fontsize=17, fontweight="bold",
             color=INK, va="center")
    fig.text(0.675, 0.965, "출발 범위와 성공 기준", fontsize=17, fontweight="bold", color=INK, va="center")

    def dock(a, lw=6):
        a.plot([-PLATE_W / 2, PLATE_W / 2], [0, 0], color="#B45309", lw=lw + 2, solid_capstyle="butt", zorder=3)
        a.plot([PLATE_W / 2, tipx], [0, tipy], color=DOCK_C, lw=lw, solid_capstyle="round", zorder=3)
        a.plot([-PLATE_W / 2, -tipx], [0, tipy], color=DOCK_C, lw=lw, solid_capstyle="round", zorder=3)

    def dim(a, p1, p2, text, off=(0, 0), fs=14, color=SUB, tpos=None, ha="center", va="center", rot=0):
        a.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="<->", color=color, lw=1.6,
                                                          shrinkA=0, shrinkB=0), zorder=5)
        tx, ty = tpos if tpos else ((p1[0] + p2[0]) / 2 + off[0], (p1[1] + p2[1]) / 2 + off[1])
        a.text(tx, ty, text, fontsize=fs, color=color, ha=ha, va=va, rotation=rot, fontweight="bold", zorder=6,
               bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"))

    # ---------------- 왼쪽: 도킹한 순간 (접점 끝이 판에 닿음)
    a = a1
    a.set_xlim(-0.30, 0.30)
    a.set_ylim(-0.06, 0.29)
    a.plot([0, 0], [0, 0.27], color="#9AA0A6", lw=1, ls=":", zorder=1)
    a.add_patch(Rectangle((-0.095, 0.07), 0.19, 0.16, fc="#FFFFFF", ec=C_HW, lw=1.6, ls="--", zorder=1))
    a.add_patch(FancyBboxPatch((-0.075, 0.04), 0.15, 0.03, boxstyle="round,pad=0,rounding_size=0.008",
                               fc=PAL["pi"][0], ec=C_AUTO, lw=2, zorder=2))
    a.add_patch(Rectangle((-0.02, 0.0), 0.04, 0.04, fc="#F4B400", ec="#B45309", lw=1.6, zorder=4))
    for sx in (-1, 1):
        a.add_patch(Rectangle((sx * 0.0625 - 0.013, 0.12 - 0.0325), 0.026, 0.065, fc="#3C4043", ec="none",
                              zorder=2))
    a.plot([-0.115, 0.115], [0.12, 0.12], color=C_HW, lw=1.3, ls="-.", zorder=2)
    a.text(0.0, 0.195, "바퀴 지름 65 mm · 간격 125 mm\n차체 약 0.21 × 0.19 m (근삿값)", fontsize=12.5,
           color=SUB, ha="center", va="center", zorder=6, bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none"))
    dock(a)

    # 충전대 치수
    dim(a, (-PLATE_W / 2, -0.02), (PLATE_W / 2, -0.02), "접점판 0.08 m", tpos=(0, -0.043))
    o = 0.024
    dim(a, (PLATE_W / 2 + o * ca, -o * sa), (tipx + o * ca, tipy - o * sa), "날개 0.20 m", tpos=(0.19, 0.022),
        rot=30)
    dim(a, (-tipx, tipy + 0.015), (tipx, tipy + 0.015), "", fs=1)
    a.text(0.152, tipy + 0.015, "입구 약 0.43 m", fontsize=13.5, color=SUB, ha="center", va="center",
           fontweight="bold", bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none"), zorder=6)
    dim(a, (tipx + 0.03, 0), (tipx + 0.03, tipy), "", fs=1)
    a.text(tipx + 0.045, tipy / 2, "깊이\n0.10 m", fontsize=13.5, color=SUB, ha="left", va="center",
           fontweight="bold")
    a.text(-0.20, 0.215, "날개 벌림: 축에서 60°씩\n(전체 120°)", fontsize=13, color=DOCK_C, ha="center",
           va="center", fontweight="bold")

    # 로봇 치수
    dim(a, (-0.075, 0.25), (0.075, 0.25), "범퍼 폭 0.15 m", tpos=(0, 0.272), color=C_AUTO)
    for sx in (-1, 1):
        a.plot([sx * 0.075, sx * 0.075], [0.06, 0.258], color=C_AUTO, lw=0.9, ls=":", zorder=1)
    dim(a, (-0.262, 0.0), (-0.262, 0.12), "", fs=1, color=C_HW)
    a.plot([-0.27, -0.04], [0.0, 0.0], color=C_HW, lw=0.9, ls=":", zorder=1)
    a.plot([-0.27, -0.115], [0.12, 0.12], color=C_HW, lw=0.9, ls=":", zorder=1)
    a.text(-0.285, 0.06, "접점~바퀴축 약 0.12 m", fontsize=12, color=C_HW, ha="center", va="center", rotation=90,
           fontweight="bold")

    need0 = (0.075 - PLATE_W / 2) / math.tan(math.radians(ARM_DEG))
    need2 = (0.075 + 0.02 - PLATE_W / 2) / math.tan(math.radians(ARM_DEG))
    fig.text(0.012, 0.19,
             "노란 칸 = 로봇 접점(동테이프 2줄, 범퍼보다 약 4 cm 앞으로 튀어나온 폼 조각) · 주황 판 = 충전대 접점판 · 충전대 높이 0.20 m\n"
             "판에서 z만큼 앞의 충전대 폭 = 0.08 + 2·z·tan60°. 범퍼(폭 0.15 m) 모서리가 날개에 안 닿으려면 접점 돌출 ≥ (옆 어긋남 + 0.075 - 0.04) / tan60°\n"
             f"→ 정면이면 {need0 * 100:.1f} cm, 옆으로 2 cm 어긋나면 {need2 * 100:.1f} cm → 여유를 두고 약 4 cm (계산, 평평한 범퍼 가정)\n"
             "→ 접점 끝 ~ 바퀴축 약 0.12 m. 실물 범퍼 모양·치수는 조립 후 실측해서 시뮬레이터·인식 노드 값을 고침",
             fontsize=12.5, color=INK, ha="left", va="top", linespacing=1.4,
             bbox=dict(boxstyle="round,pad=0.4", fc="#FFFDE7", ec="#C9B458"))

    # ---------------- 오른쪽: 출발 범위
    a = a2
    a.set_xlim(-0.42, 0.42)
    a.set_ylim(-0.17, 1.32)
    a.add_patch(Rectangle((-0.3, 0.5), 0.6, 0.7, fc=PAL["desk"][0], ec=C_DESK, lw=1.6, ls="--", zorder=1))
    a.text(0, 1.255, "출발 범위 (시뮬레이션)", fontsize=13.5, color=C_DESK, ha="center", fontweight="bold")
    dock(a, lw=3.5)
    a.plot([0, 0], [0, 1.2], color="#9AA0A6", lw=1, ls=":")
    a.text(-0.02, 0.24, "충전대 축", fontsize=12, color=SUB, ha="right", rotation=90, va="center")
    # 로봇 하나
    rx, ry, hd = 0.17, 0.92, math.radians(-90 - 22)
    a.add_patch(plt.Circle((rx, ry), 0.055, fc="white", ec=C_AUTO, lw=2, zorder=4))
    a.annotate("", xy=(rx + 0.16 * math.cos(hd), ry + 0.16 * math.sin(hd)), xytext=(rx, ry),
               arrowprops=dict(arrowstyle="-|>", color=C_AUTO, lw=2.2, mutation_scale=18), zorder=5)
    a.plot([rx, 0], [ry, 0], color=C_HUMAN, lw=1.4, ls="--", zorder=3)
    a.text(0.13, 0.5, "d", fontsize=16, color=C_HUMAN, fontweight="bold", style="italic")
    ang_to = math.degrees(math.atan2(-ry, -rx))
    a.add_patch(Arc((rx, ry), 0.22, 0.22, theta1=min(ang_to, math.degrees(hd)),
                    theta2=max(ang_to, math.degrees(hd)), color=C_HUMAN, lw=1.6, zorder=5))
    a.text(rx - 0.015, ry - 0.19, "α", fontsize=16, color=C_HUMAN, fontweight="bold")
    dim(a, (-0.36, 0.5), (-0.36, 1.2), "0.5~1.2 m", tpos=(-0.36, 0.85), rot=90, fs=12.5, color=C_DESK)
    dim(a, (-0.3, 0.45), (0.3, 0.45), "옆 ±0.3 m", tpos=(0.0, 0.45), fs=12.5, color=C_DESK)
    a.text(0.13, 1.13, "방향 ±30°", fontsize=12.5, color=C_DESK, ha="center", fontweight="bold")
    a.text(0, -0.075, "성공: 접점이 판 가운데에서\n옆 ±2 cm, 각도 ±10° 안", fontsize=13, color=C_AUTO,
           ha="center", va="center", fontweight="bold")
    return save(fig, "dock_geometry")


FIGS = {"system": fig_system, "flow": fig_flow, "loop": fig_loop, "sequence": fig_sequence, "power": fig_power, "dock": fig_dock}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGS)
    for key, fn in FIGS.items():
        if any(n in key for n in names):
            print(fn())

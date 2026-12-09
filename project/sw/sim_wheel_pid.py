"""바퀴 속도 PID 시뮬레이션 (ESP32 펌웨어 설계 검증용, 부품 도착 전)
모터·드라이버 모델은 project/sim/wiring_sim.py의 상수(SFB-049 사양에서 계산한 값)를 그대로 쓴다.
- 전기: L di/dt = V - R i - Ke w,  기계: J dw/dt = Kt i - B w - 구름저항
- PID는 100Hz(10ms), 엔코더는 모터축 7펄스 가정(바퀴 1바퀴 2,520카운트, 4체배). 실제 분해능은 미확인.
- 비교: 출력 변화율 제한(0.2초에 0→100%) 있음/없음
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "sim"))
import wiring_sim as W  # 상수만 가져온다 (import 시 시뮬레이션은 실행되지 않음)

R = W.R_MOTOR + W.TB_RON
KE, KT, B, J, L, TR = W.KE, W.KT, W.B_VISC, W.J_WHEEL, W.L_MOTOR, W.T_ROLL
VM, RW = W.XL_VOUT, W.WHEEL_D / 2
PPR = 7; CPR = PPR * W.M_GEAR * 4
DT, CT = 1e-5, 0.01
KP, KI = 1.2, 12.0                 # 시뮬레이션으로 정한 초안 게인 (실물에서 다시 조정)
V_FULL = 0.58                      # 100% 출력 정속 [m/s] (wiring_sim 결과)
DU_MAX = CT / 0.2                  # 출력 변화율 제한: 10ms마다 최대 5%


def simulate(target, t_end, rate_limit, record=True):
    i = w = th = 0.0
    u = integ = 0.0
    last_cnt = 0
    t, nxt = 0.0, 0.0
    log = dict(t=[], v=[], tgt=[], i=[], u=[])
    peak = over = 0.0
    while t < t_end:
        if t >= nxt:  # 100Hz PID
            cnt = int(th / (2 * math.pi) * CPR)          # 엔코더 카운트 (양자화)
            v_meas = (cnt - last_cnt) / CPR * 2 * math.pi * RW / CT
            last_cnt = cnt
            vt = target(t)
            e = vt - v_meas
            integ_try = max(-0.5, min(0.5, integ + e * CT))
            u_raw = vt / V_FULL + KP * e + KI * integ_try   # 피드포워드 + PI
            u_new = max(-1.0, min(1.0, u_raw))
            if rate_limit:
                u_new = max(u - DU_MAX, min(u + DU_MAX, u_new))
            # 와인드업 방지: 출력이 제한(포화·변화율)에 걸려 있으면 적분을 더 쌓지 않는다
            if abs(u_new - u_raw) < 1e-9:
                integ = integ_try
            u = u_new
            nxt += CT
            if record:
                log["t"].append(t); log["v"].append(w * RW); log["tgt"].append(vt); log["u"].append(u)
        v = VM * u
        di = (v - R * i - KE * w) / L
        tl = TR if w > 0 else (-TR if w < 0 else 0.0)
        dw = (KT * i - B * w - tl) / J
        i += di * DT; w += dw * DT; th += w * DT
        peak = max(peak, abs(i)); over += DT if abs(i) > W.TB_I_CONT else 0.0
        if record and log["i"].__len__() < len(log["t"]):
            log["i"].append(i)
        t += DT
    return log, peak, over


def metrics(log, t0, target_v, band=0.1):
    ts, vs = log["t"], log["v"]
    idx = [k for k, tt in enumerate(ts) if tt >= t0]
    vmax = max(vs[k] for k in idx) if target_v > 0 else min(vs[k] for k in idx)
    over = (vmax - target_v) / abs(target_v) * 100 if target_v > 0 else (target_v - vmax) / abs(target_v) * 100
    settle = None
    for k in idx:
        if all(abs(vs[m] - target_v) <= band * abs(target_v) for m in idx if ts[m] >= ts[k]):
            settle = ts[k] - t0; break
    tail = [vs[k] for k in idx if ts[k] >= ts[idx[-1]] - 0.2]
    ripple = (max(tail) - min(tail)) * 1000
    return dict(overshoot_pct=over, settle_s=settle, ripple_mm_s=ripple)


if __name__ == "__main__":
    res = {}
    # 1) 정지 → 0.12 m/s (도킹 '보통' 속도)
    lg1, pk1, ov1 = simulate(lambda t: 0.12 if t >= 0.05 else 0.0, 1.0, True)
    res["step_0.12"] = dict(peak_A=pk1, over_ms=ov1 * 1000, **metrics(lg1, 0.05, 0.12))
    # 1-b) 0.05 m/s (도킹 '느림')
    lg1b, pk1b, _ = simulate(lambda t: 0.05 if t >= 0.05 else 0.0, 1.0, True)
    res["step_0.05"] = dict(peak_A=pk1b, **metrics(lg1b, 0.05, 0.05))
    # 2) +0.3 → -0.3 m/s 급역전, 변화율 제한 없음/있음
    tg = lambda t: 0.3 if t < 0.6 else -0.3
    lg_n, pk_n, ov_n = simulate(tg, 1.4, False)
    lg_r, pk_r, ov_r = simulate(tg, 1.4, True)
    res["reverse_no_limit"] = dict(peak_A=pk_n, over_ms=ov_n * 1000, **metrics(lg_n, 0.6, -0.3))
    res["reverse_ramp_0.2s"] = dict(peak_A=pk_r, over_ms=ov_r * 1000, **metrics(lg_r, 0.6, -0.3))
    res["gains"] = dict(Kp=KP, Ki=KI, ppr=PPR, cpr=CPR, du_max=DU_MAX)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    json.dump(res, open(os.path.join(HERE, "결과_바퀴PID시뮬레이션.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "Malgun Gothic"; plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.2))
    ax[0].plot(lg1["t"], lg1["tgt"], "k--", lw=1, label="목표 0.12 m/s")
    ax[0].plot(lg1["t"], lg1["v"], color="#2563eb", label="바퀴 속도")
    ax[0].plot(lg1b["t"], lg1b["tgt"], "k:", lw=1, label="목표 0.05 m/s")
    ax[0].plot(lg1b["t"], lg1b["v"], color="#16a34a", label="바퀴 속도 (느림)")
    ax[0].set_title("① 출발 응답 (100Hz PI + 변화율 제한)"); ax[0].set_xlabel("시간 [s]"); ax[0].set_ylabel("속도 [m/s]")
    ax[0].legend(fontsize=7); ax[0].grid(alpha=0.3)
    ax[1].plot(lg_n["t"], lg_n["i"], color="#dc2626", label=f"제한 없음 (최대 {pk_n:.2f}A)")
    ax[1].plot(lg_r["t"], lg_r["i"], color="#2563eb", label=f"0.2초 제한 (최대 {pk_r:.2f}A)")
    ax[1].axhline(1.2, color="#555", ls="--", lw=1); ax[1].axhline(-1.2, color="#555", ls="--", lw=1)
    ax[1].text(0.02, 1.25, "TB6612 연속 1.2A", fontsize=7, color="#555")
    ax[1].set_title("② +0.3 → -0.3 m/s 급역전 시 모터 전류"); ax[1].set_xlabel("시간 [s]"); ax[1].set_ylabel("전류 [A]")
    ax[1].legend(fontsize=7, loc="lower left"); ax[1].grid(alpha=0.3)
    fig.tight_layout(); os.makedirs(os.path.join(HERE, "figs"), exist_ok=True)
    fig.savefig(os.path.join(HERE, "figs", "wheel_pid.png"), dpi=170)

"""퍼지 도킹 2D 시뮬레이션 (부품 도착 전, 차동 구동 로봇을 단순 운동학으로 근사)

좌표: 충전대 중심 = 원점, 충전대 축 = +x 방향(로봇은 +x 쪽에서 -x 방향으로 들어옴).
로봇 접점(앞)은 중심에서 앞으로 8cm. 라이다는 중심에 있다고 보고 V자 인식 결과(d, a)에 잡음을 넣는다.
성공 기준(초안): 접점이 충전대에 닿았을 때(d <= 1cm) 옆 어긋남 |y| <= 2cm 이고 각도 오차 <= 10도.
결과는 시뮬레이션이며 실제 로봇 성능이 아니다.
"""
import json, math, os, random
from fuzzy_docking import fuzzy_dock, D_SETS, A_SETS

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figs"); os.makedirs(FIG, exist_ok=True)

L_FRONT = 0.12          # 바퀴축 가운데~접점 끝 [m] (12/12: 범퍼 앞 0.08 + 접점 블록 약 0.04, 실측 전 가정)
DT = 0.01               # 적분 간격
CTRL_DT = 0.1           # 라이다·제어 주기 10Hz
TAU = 0.10              # 바퀴 속도 응답 지연(1차, ESP32 PID 결과를 근사) [가정]
SIG_D, SIG_A = 0.01, 2.0  # 인식 잡음 표준편차 [m], [도] (가정)
T_MAX = 40.0


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def run(r, beta_deg, alpha_deg, rng, keep=False, lead=False):
    b = math.radians(beta_deg)
    x, y = (r + L_FRONT) * math.cos(b), (r + L_FRONT) * math.sin(b)
    th = math.atan2(-y, -x) - math.radians(alpha_deg)
    v = w = vc = wc = 0.0
    t, nxt, path, backs = 0.0, 0.0, [], 0
    while t < T_MAX:
        fx, fy = x + L_FRONT * math.cos(th), y + L_FRONT * math.sin(th)
        d = math.hypot(fx, fy)
        if d <= 0.01 or fx <= 0.0:
            ang = math.degrees(wrap(th - math.pi))
            ok = abs(fy) <= 0.02 and abs(ang) <= 10.0
            return dict(ok=ok, lat=fy, ang=ang, t=t, path=path, backs=backs, reason="contact")
        if d > 1.6:
            break
        if t >= nxt:  # 10Hz 인식 + 퍼지 제어
            dm = d + rng.gauss(0, SIG_D)
            # lead=True: V자 인식으로 얻은 충전대 축을 써서, 멀 때는 축 위 앞쪽 점(최대 0.25m)을 겨눈다.
            # 퍼지 규칙은 그대로이고 '겨누는 점'만 바꾼다. 가까워지면(d<0.15) 충전대 중심을 겨눈다.
            gx = min(0.25, 0.6 * d) if (lead and d > 0.15) else 0.0
            am = math.degrees(wrap(math.atan2(0.0 - y, gx - x) - th)) + rng.gauss(0, SIG_A)
            vc, wc = fuzzy_dock(max(dm, 0.0), am)
            backs += vc < 0
            nxt += CTRL_DT
        v += (vc - v) * DT / TAU
        w += (wc - w) * DT / TAU
        x += v * math.cos(th) * DT; y += v * math.sin(th) * DT; th += w * DT
        if keep:
            path.append((x + L_FRONT * math.cos(th), y + L_FRONT * math.sin(th)))
        t += DT
    return dict(ok=False, lat=None, ang=None, t=t, path=path, backs=backs, reason="timeout/out")


def scenario(name, beta_max, n=300, seed=1, lead=False):
    rng = random.Random(seed)
    res = []
    for _ in range(n):
        r = rng.uniform(0.4, 1.0); be = rng.uniform(-beta_max, beta_max); al = rng.uniform(-30, 30)
        o = run(r, be, al, rng, lead=lead); o.update(r=r, beta=be, alpha=al); res.append(o)
    ok = [o for o in res if o["ok"]]
    cont = [o for o in res if o["reason"] == "contact"]
    s = dict(name=name, n=n, beta_max=beta_max, success=len(ok), contact=len(cont),
             lat_mean_cm=100 * sum(abs(o["lat"]) for o in cont) / max(len(cont), 1),
             lat_max_cm=100 * max((abs(o["lat"]) for o in cont), default=0),
             ang_mean=sum(abs(o["ang"]) for o in cont) / max(len(cont), 1),
             ang_max=max((abs(o["ang"]) for o in cont), default=0),
             t_mean=sum(o["t"] for o in cont) / max(len(cont), 1),
             fail_ang=sum(1 for o in cont if abs(o["ang"]) > 10),
             fail_lat=sum(1 for o in cont if abs(o["lat"]) > 0.02),
             no_contact=n - len(cont),
             back_runs=sum(1 for o in res if o["backs"] > 0))
    # 실패 원인과 출발 위치 각도 관계
    s["fail_beta_abs_mean"] = sum(abs(o["beta"]) for o in res if not o["ok"]) / max(n - len(ok), 1)
    s["ok_beta_abs_mean"] = sum(abs(o["beta"]) for o in ok) / max(len(ok), 1)
    return s, res


def plots(rng_seed=7):
    _plot_membership()
    _plot_traj(rng_seed, False, "dock_traj.png", "2입력 그대로")
    _plot_traj(rng_seed, True, "dock_traj_lead.png", "충전대 축 앞쪽 점 겨누기")


def _plot_traj(rng_seed, lead, fname, label):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "Malgun Gothic"; plt.rcParams["axes.unicode_minus"] = False
    rng = random.Random(rng_seed)
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    for _ in range(14):
        r = rng.uniform(0.4, 1.0); be = rng.uniform(-15, 15); al = rng.uniform(-30, 30)
        o = run(r, be, al, rng, keep=True, lead=lead)
        xs_, ys_ = zip(*o["path"]) if o["path"] else ([], [])
        ax.plot(xs_, ys_, color="#16a34a" if o["ok"] else "#dc2626", lw=1.2)
        if o["path"]:
            ax.plot(xs_[0], ys_[0], "o", color="#555", ms=3)
    ax.plot([0, 0.10], [0.03, 0.10], "k-", lw=2); ax.plot([0, 0.10], [-0.03, -0.10], "k-", lw=2)
    ax.plot([0, 0], [-0.03, 0.03], color="#b45309", lw=4)
    ax.set_aspect("equal"); ax.set_xlabel("x [m] (충전대 축)"); ax.set_ylabel("y [m]")
    ax.set_title(f"{label} (초록 성공 / 빨강 실패)", fontsize=10)
    ax.grid(alpha=0.3); fig.tight_layout(); fig.savefig(os.path.join(FIG, fname), dpi=170); plt.close(fig)


def _plot_membership():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "Malgun Gothic"; plt.rcParams["axes.unicode_minus"] = False
    # 소속 함수
    fig, ax = plt.subplots(1, 2, figsize=(9, 2.8))
    xs = [i / 1000 for i in range(0, 1001)]
    ST = [dict(color="#111111", ls="-"), dict(color="#777777", ls="-"), dict(color="#111111", ls="--"), dict(color="#777777", ls="--"), dict(color="#111111", ls=":")]   # 단색
    for k, f, st in zip(D_SETS, D_SETS.values(), ST):
        ax[0].plot(xs, [f(x) for x in xs], label=k, lw=1.8, **st)
    ax[0].set_title("거리 d 소속 함수"); ax[0].set_xlabel("d [m]"); ax[0].legend(fontsize=8)
    as_ = [i / 10 for i in range(-350, 351)]
    for k, f, st in zip(A_SETS, A_SETS.values(), ST):
        ax[1].plot(as_, [f(a) for a in as_], label=k, lw=1.8, **st)
    ax[1].set_title("방향 오차 α 소속 함수 (+는 왼쪽)"); ax[1].set_xlabel("α [도]"); ax[1].legend(fontsize=7, ncol=2)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "membership.png"), dpi=170); plt.close(fig)


def _unused():  # 이전 궤적 코드 (보관)
    rng = random.Random(rng_seed)
    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    for _ in range(14):
        r = rng.uniform(0.4, 1.0); be = rng.uniform(-15, 15); al = rng.uniform(-30, 30)
        o = run(r, be, al, rng, keep=True)
        xs_, ys_ = zip(*o["path"]) if o["path"] else ([], [])
        ax.plot(xs_, ys_, color="#16a34a" if o["ok"] else "#dc2626", lw=1.2)
        if o["path"]:
            ax.plot(xs_[0], ys_[0], "o", color="#555", ms=3)
    ax.plot([0, 0.10], [0.03, 0.10], "k-", lw=2); ax.plot([0, 0.10], [-0.03, -0.10], "k-", lw=2)
    ax.plot([0, 0], [-0.03, 0.03], color="#b45309", lw=4)
    ax.set_aspect("equal"); ax.set_xlabel("x [m] (충전대 축)"); ax.set_ylabel("y [m]")
    ax.set_title("퍼지 도킹 궤적 (초록 성공 / 빨강 실패, 출발 위치 각도 ±15°)")
    ax.grid(alpha=0.3); fig.tight_layout(); fig.savefig(os.path.join(FIG, "dock_traj.png"), dpi=170); plt.close(fig)


if __name__ == "__main__":
    out = {}
    for name, bmax, lead in [("A_정렬잘됨_±5도", 5, False), ("B_정렬오차_±15도", 15, False),
                             ("C_±15도_축앞점겨누기", 15, True), ("D_±5도_축앞점겨누기", 5, True)]:
        s, _ = scenario(name, bmax, lead=lead)
        out[name] = s
        print(json.dumps(s, ensure_ascii=False))
    json.dump(out, open(os.path.join(HERE, "결과_도킹시뮬레이션.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    plots()

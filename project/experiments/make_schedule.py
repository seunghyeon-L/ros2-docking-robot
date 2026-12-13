"""실물 도킹 실험 순서표 만들기 (README 10장, project/experiments/실험_절차.md).

왜: 방식(퍼지·A·C)을 한꺼번에 몰아서 하면 배터리 전압, 바닥 상태, 손에 익는 정도가
한쪽에만 유리하게 작용함(README 10-2 공정성). 그래서 '라운드' 단위로 모든 방식 × 모든 출발점을
한 번씩 섞어서 돌리고, 언제 멈춰도 방식마다 횟수가 거의 같게 함.

사용:
  python make_schedule.py                      # 기본: 깨끗함·어지러움 각 5라운드(라운드당 3방식 × 6출발점 = 18회)
  python make_schedule.py --methods fuzzy,policy_A,policy_C,policy_C_real   # C_sim까지 4방식(라운드당 24회)
  python make_schedule.py --rounds 2 --seed 1
결과: schedule_<조건>.csv  (trial, round, condition, controller, start_id, ...) — trials 기록지의 왼쪽 칸
"""
import argparse
import csv
import os
import random

# 이름은 ROS 기록기(episodes.csv의 controller 칸 = 정책 파일 이름)와 똑같이 씀.
#   policy_A      = 시뮬레이션 선생 시연만 (models/policy_A.npz)
#   policy_C_real = A + 실물에서 사람이 키보드로 바로잡은 데이터 (finetune_real.py) ← README 9-4의 C
#   policy_C      = C_sim: A + 2D 시뮬레이터 자동 선생 교정(사람 개입 아님). 시간이 되면 --methods로 추가
CONTROLLERS = ["fuzzy", "policy_A", "policy_C_real"]
KNOWN = ["fuzzy", "policy_A", "policy_C", "policy_C_real"]

# 시험용 출발점(바닥에 마스킹테이프로 표시). 기준: 충전대 접점판 가운데에서 충전대 축을 따라 앞으로 x,
# 축의 왼쪽(+)으로 y(충전대를 등지고 볼 때 왼쪽 = 로봇이 충전대를 볼 때 오른쪽). heading은 로봇 정면이 '충전대 축과 나란히 충전대 쪽을 보는 방향'(0°)에서 왼쪽(+)으로 돌아간 각도(12/12 확정: 판 가운데를 겨누는 방향이 아님).
# 로봇 위치 = 바퀴축 가운데(두 바퀴 접지점의 가운데)를 테이프 십자 표시에 맞춤.
TEST_STARTS = {
    "S1": dict(x=0.80, y=0.00, heading_deg=0),
    "S2": dict(x=0.80, y=0.15, heading_deg=0),
    "S3": dict(x=0.80, y=-0.15, heading_deg=0),
    "S4": dict(x=0.60, y=0.00, heading_deg=20),
    "S5": dict(x=0.60, y=0.00, heading_deg=-20),
    "S6": dict(x=1.00, y=0.20, heading_deg=-15),
}
# 학습(개입 데이터 모으기)용 출발점 — 시험용과 겹치지 않게(README 10-2)
TRAIN_STARTS = {
    "T1": dict(x=0.70, y=0.10, heading_deg=10),
    "T2": dict(x=0.70, y=-0.10, heading_deg=-10),
    "T3": dict(x=0.90, y=0.00, heading_deg=25),
    "T4": dict(x=0.90, y=0.00, heading_deg=-25),
    "T5": dict(x=1.10, y=-0.20, heading_deg=15),
}


def make(condition, rounds, seed, methods=CONTROLLERS):
    rng = random.Random(f"{seed}-{condition}")
    rows = []
    n = 0
    for r in range(1, rounds + 1):
        block = [(c, s) for c in methods for s in TEST_STARTS]
        rng.shuffle(block)
        for c, s in block:
            n += 1
            st = TEST_STARTS[s]
            rows.append(dict(trial=n, round=r, condition=condition, controller=c, start_id=s,
                             start_x_m=st["x"], start_y_m=st["y"], start_heading_deg=st["heading_deg"],
                             success="", time_s="", collision="", interventions="", failure_cause="", notes=""))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=5, help="조건마다 라운드 수 (5라운드 = 방식·출발점당 5회, 방식당 30회)")
    ap.add_argument("--seed", type=int, default=12)
    ap.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--methods", default=",".join(CONTROLLERS),
                    help=f"쉼표로 구분. 쓸 수 있는 이름: {', '.join(KNOWN)}")
    ap.add_argument("--force", action="store_true", help="결과를 적은 순서표가 있어도 덮어씀")
    a = ap.parse_args()
    methods = [m.strip() for m in a.methods.split(",") if m.strip()]
    bad = [m for m in methods if m not in KNOWN]
    if bad or len(set(methods)) != len(methods) or a.rounds < 1:
        ap.error(f"방식 이름이나 라운드 수가 잘못됨: {bad or methods}, rounds={a.rounds}")
    paths = {c: os.path.join(a.out, f"schedule_{c}.csv") for c in ("clean", "clutter")}
    if not a.force:
        for path in paths.values():  # 이미 결과를 적은 기록지를 실수로 지우지 않게
            if os.path.exists(path):
                with open(path, encoding="utf-8-sig") as f:
                    if any((r.get("success") or "").strip() for r in csv.DictReader(f)):
                        ap.error(f"{path}에 이미 적은 결과가 있음. 다른 폴더(--out)를 쓰거나 --force")
    for cond, path in paths.items():
        rows = make(cond, a.rounds, a.seed, methods)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        per = {c: sum(1 for r in rows if r["controller"] == c) for c in methods}
        print(f"{path}: {len(rows)}회, 방식별 {per}")
    print("출발점(시험용):", TEST_STARTS)
    print("출발점(개입 데이터용):", TRAIN_STARTS)


if __name__ == "__main__":
    main()

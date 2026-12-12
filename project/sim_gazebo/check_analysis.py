"""기록기가 쓴 episodes.csv가 실험 분석 스크립트(project/experiments/analyze_trials.py)에 그대로 들어가는지 확인 (시뮬레이션 데이터).

python check_analysis.py [--run results/run2]
1) run2의 기록기 CSV(recorder/*.csv)를 임시 폴더로 복사
2) 사람이 자·각도기로 채우는 칸(success_manual, lateral_cm, heading_deg, failure_cause)을 정답 자세 판정(results.csv)으로 채움
3) analyze_trials.py를 돌려 나온 표(summary.csv)가 정답 판정의 횟수·성공 수와 같은지 비교
4) 빈칸을 안 채운 원본을 그대로 넣었을 때 빠진 시도를 알려 주는지 확인
analyze_trials.py의 출력에는 '실물'이라고 적히므로, 시뮬레이션 결과가 실물로 오해되지 않게 저장소가 아닌 임시 폴더에만 둔다.
"""
import argparse
import csv
import glob
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ANALYZE = os.path.join(HERE, "..", "experiments", "analyze_trials.py")
CAUSE = {"fail_misaligned": "어긋남", "fail_wing_then_contact": "날개에 먼저 닿음", "fail_wing": "날개에 닿음",
         "fail_object": "물건에 닿음", "fail_stuck": "멈춤", "fail_timeout": "시간 초과"}


def read(path):
    with open(path, encoding="utf-8", newline="") as fh:
        r = csv.DictReader(fh)
        return list(r), r.fieldnames


def analyze(files, out):
    p = subprocess.run([sys.executable, "-B", ANALYZE, *files, "--out", out], capture_output=True, text=True,
                       encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    if p.returncode:
        raise SystemExit(f"analyze_trials.py 오류:\n{p.stdout}\n{p.stderr}")
    return p.stdout


def main():
    sys.stdout.reconfigure(encoding="utf-8")               # Windows에서 파일·파이프로 보낼 때 cp949로 죽지 않게
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=os.path.join(HERE, "results", "run2"))
    a = ap.parse_args()
    truth = {}                                             # 기록기 파일 이름 -> 정답 판정 줄
    for p in glob.glob(os.path.join(a.run, "*", "results.csv")):
        for r in read(p)[0]:
            truth[(r["label"], r["rec_file"])] = r
    raw = sorted(glob.glob(os.path.join(a.run, "recorder", "*.csv")))
    tmp = tempfile.mkdtemp(prefix="gz_analyze_")
    filled, n_blank = [], 0
    for p in raw:
        rows, fields = read(p)
        for r in rows:
            t = truth[(r["controller"], r["file"])]
            ok = t["verdict"] == "success"
            if r["result"] == "contact":
                assert r["success_manual"] == "", "접점인데 success_manual이 빈칸이 아님"
                n_blank += 1
                r["success_manual"], r["lateral_cm"], r["heading_deg"] = int(ok), t["lat_cm"], t["head_deg"]
            r["failure_cause"] = "" if ok else CAUSE[t["verdict"]]
        out = os.path.join(tmp, os.path.basename(p))
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        filled.append(out)
    print(f"기록기 CSV {len(raw)}개, 정답 판정으로 채운 접점 줄 {n_blank}개 -> {tmp}\n")
    print(analyze(filled, os.path.join(tmp, "out")))
    with open(os.path.join(tmp, "out", "summary.csv"), encoding="utf-8-sig") as fh:
        got = {(r["condition"], r["controller"]): (int(r["n"]), int(r["success"])) for r in csv.DictReader(fh)}
    want = {}
    for (lab, _), t in truth.items():
        n, k = want.get((t["condition"], lab), (0, 0))
        want[(t["condition"], lab)] = (n + 1, k + (t["verdict"] == "success"))
    print("정답 판정과 비교:", "같음" if got == want else f"다름! 분석={got} 정답={want}")
    print("\n--- success_manual을 안 채우고 그대로 넣으면 ---")
    print("\n".join(x for x in analyze(raw, os.path.join(tmp, "out_raw")).splitlines() if "빈칸" in x or "쓸 시도" in x or "모르는" in x))
    if got != want:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

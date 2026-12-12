"""실제 로봇 개입 데이터로 C_real 만들기 (DAgger 방식: 사람이 넘겨받아 운전한 장면 = 정답 명령).

입력: Pi의 ROS episode_recorder가 저장한 에피소드 .npz 폴더. 파일마다
  scan (N,180 float32, datafmt 형식으로 이미 정규화), cmd (N,2, 실제로 로봇에 보낸 [v, w]),
  개입 표시: meta['intervention'] (구조체 필드) 또는 따로 'intervention' (N,) bool. 없으면 없다고 출력.
  성공 표시(선택): 'success' 키(스칼라 또는 (N,)), meta['success'], 또는 'dock_contact' (N,) 중 하나라도 참.
    기록기는 접점으로 끝난 에피소드에 success를 넣지 않는다(접점 != 성공). 사람이 자·각도기로 잰 판정은
    ~/dock_data/episodes.csv 의 success_manual 칸(1/0/빈칸)에 있으므로 --csv 로 주면 그 값을 쓴다(파일 이름으로 맞춤).
  출발점(start_pose): npz의 info(JSON)와 CSV에서 읽음. 이름이 'S'로 시작하면 평가용 출발점이라 학습에서 뺀다(기본).
    --start-poses T1,T2,T3,T4,T5 를 주면 그 출발점만 쓴다.
방법:
  policy_A 가중치에서 시작 -> 학습 데이터 = 시뮬레이션 선생 시연(data/teacher_*.npz, A가 배운 것과 같은 데이터, 일부 추림)
  + 실제 개입 장면(가중치 --w-int, 기본 5) + (--use-success) 성공 에피소드의 자율 주행 장면(가중치 --w-success)
  -> 몇 에포크 미세조정 -> 떼어 둔 실제 개입 장면으로 검증 -> policy_C_real.npz (같은 npz 형식) + 보고서.
개입하지 않은 장면은 로봇 자신의 명령이라 정답이 아니므로, 성공 에피소드가 아니면 쓰지 않는다.
시뮬레이션 DAgger 데이터(data/dagger_*.npz)는 기본으로 넣지 않는다: 자동 선생의 교정이 섞이면 A보다 나아진 이유를
'사람 개입 덕분'이라고 말할 수 없다. 넣으려면 --sim-data 에 직접 적는다(보고서에 남음).

    .venv\\Scripts\\python.exe finetune_real.py --real-dir D:\\dock_data\\episodes --csv D:\\dock_data\\episodes.csv
    .venv\\Scripts\\python.exe finetune_real.py --dry-run      # 임시 폴더에 가짜 데이터를 만들어 끝까지 점검
"""
import argparse
import csv
import glob
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from datafmt import N_BEAMS, RANGE_MAX, RANGE_MIN, concat, load_dataset  # noqa: E402


# ------------------------------------------------------------------ 읽기
def _field(meta, name):
    """meta 에서 name 값을 꺼낸다 (구조체 배열 필드, 0차원 dict, 없으면 None)."""
    if meta is None:
        return None
    if meta.dtype.names and name in meta.dtype.names:
        return np.asarray(meta[name])
    if meta.dtype == object and meta.shape == ():
        obj = meta.item()
        if isinstance(obj, dict) and name in obj:
            return np.asarray(obj[name])
    return None


def load_real_episode(path, allow_pickle=False):
    notes = []
    z = np.load(path, allow_pickle=allow_pickle)
    keys = list(z.files)
    if "scan" not in keys or "cmd" not in keys:
        return None, [f"건너뜀: scan/cmd 키가 없음 (키 {keys})"]
    scan = np.asarray(z["scan"], np.float32)
    cmd = np.asarray(z["cmd"], np.float32).reshape(-1, 2)
    if scan.ndim != 2 or scan.shape[1] != N_BEAMS or len(scan) != len(cmd):
        return None, [f"건너뜀: 모양이 맞지 않음 scan {scan.shape}, cmd {cmd.shape}"]
    if scan.max() > 1.0 + 1e-3:
        notes.append(f"scan 최대 {scan.max():.2f} > 1: 미터 단위로 보고 [{RANGE_MIN}, {RANGE_MAX}]로 자르고 나눔")
        scan = (np.clip(scan, RANGE_MIN, RANGE_MAX) / RANGE_MAX).astype(np.float32)
    meta = None
    if "meta" in keys:
        try:
            meta = z["meta"]
        except ValueError:
            notes.append("meta가 pickle 객체라 읽지 않음 (--allow-pickle 로 읽을 수 있음)")
    n = len(scan)
    info = {}
    if "info" in keys:
        try:
            info = json.loads(str(z["info"]))
        except ValueError:
            notes.append("info가 JSON이 아니라 읽지 않음")
    if not isinstance(info, dict):
        info = {}
    inter, src = None, None
    if "intervention" in keys:
        inter, src = np.asarray(z["intervention"]).astype(bool).reshape(-1), "key 'intervention'"
    else:
        f = _field(meta, "intervention")
        if f is not None:
            inter, src = f.astype(bool).reshape(-1), "meta['intervention']"
    if inter is None or len(inter) != n:
        notes.append("개입 표시 없음 -> 모든 장면을 개입 아님으로 처리" if inter is None
                     else f"개입 표시 길이 {len(inter)} != {n} -> 무시")
        inter, src = np.zeros(n, bool), "없음"
    succ, ssrc = None, None
    for name in ("success", "dock_contact"):
        if name in keys:
            succ, ssrc = bool(np.any(np.asarray(z[name]).astype(bool))), f"key '{name}'"
            break
        f = _field(meta, name)
        if f is not None:
            succ, ssrc = bool(np.any(f.astype(bool))), f"meta['{name}']"
            break
    notes.append(f"키 {keys}, 개입 출처 {src}, 성공 출처 {ssrc or '없음'}")
    return dict(scan=scan, cmd=cmd, inter=inter, success=succ, n=n,
                start_pose=str(info.get("start_pose") or "").strip(),
                controller=str(info.get("controller") or "").strip()), notes


def _parse_judgement(text):
    """success_manual 칸 -> True/False/None(빈칸 = 아직 판정 안 함). 알 수 없는 글자는 ValueError."""
    t = str(text or "").strip().lower()
    if t == "":
        return None
    if t in ("1", "1.0", "true"):
        return True
    if t in ("0", "0.0", "false"):
        return False
    raise ValueError(t)


def read_episode_csv(path, log=print):
    """episodes.csv -> {npz 파일 이름: dict(success, start_pose)}. file 칸이 빈 줄(abort)은 건너뜀."""
    text = None
    for enc in ("utf-8-sig", "cp949"):   # 엑셀로 저장하면 BOM이 붙거나 cp949가 될 수 있음
        try:
            with open(path, newline="", encoding=enc) as fh:
                text = fh.read()
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise SystemExit(f"CSV 글자 형식을 읽을 수 없음: {path}")
    reader = csv.DictReader(text.splitlines())
    missing = {"file", "success_manual"} - set(reader.fieldnames or [])
    if missing:
        raise SystemExit(f"CSV에 필요한 칸이 없음 {sorted(missing)}: {path} (있는 칸 {reader.fieldnames})")
    out = {}
    for k, row in enumerate(reader, start=2):
        name = os.path.basename(str(row["file"] or "").strip().replace("\\", "/"))
        if not name:
            continue
        try:
            succ = _parse_judgement(row["success_manual"])
        except ValueError as e:
            log(f"  경고: CSV {k}번째 줄 success_manual='{e}' 를 알 수 없음 -> 판정 없음으로 처리 (1/0/빈칸만)")
            succ = None
        if name in out:
            log(f"  경고: CSV에 같은 파일이 두 번 나옴: {name} -> 나중 줄을 씀")
        out[name] = dict(success=succ, start_pose=str(row.get("start_pose") or "").strip())
    return out


def pose_allowed(poses, allowed=None):
    """poses: info·CSV에서 읽은 출발점 이름들(빈 것 제외). allowed=None이면 'S'로 시작하는 것(평가용)만 뺌."""
    if allowed is not None:
        return bool(poses) and all(p.upper() in allowed for p in poses)
    return not any(p.upper().startswith("S") for p in poses)


def select_episodes(real_dir, csv_path=None, start_poses=None, allow_pickle=False, log=print):
    """폴더의 에피소드를 읽고 출발점으로 거름. 돌려줌: (쓸 에피소드 목록, 기록용 dict)."""
    files = sorted(glob.glob(os.path.join(real_dir, "*.npz")))
    log(f"실제 에피소드 파일 {len(files)}개: {real_dir}")
    rows = read_episode_csv(csv_path, log) if csv_path else {}
    if csv_path:
        log(f"CSV {csv_path}: 파일 이름이 있는 줄 {len(rows)}개")
    allowed = None if start_poses is None else {p.upper() for p in start_poses}
    if allowed is not None and any(p.startswith("S") for p in allowed):
        log("경고: --start-poses 에 평가용 출발점(S...)이 있습니다. 이 데이터로 배운 정책을 같은 출발점에서 평가하면 안 됩니다.")
    eps, excluded, not_in_csv = [], [], []
    for f in files:
        name = os.path.basename(f)
        ep, notes = load_real_episode(f, allow_pickle)
        if ep is None:
            log(f"  {name}: " + " | ".join(notes))
            continue
        ep["name"] = name
        row = rows.get(name)
        poses = [ep["start_pose"]] if ep["start_pose"] else []
        if csv_path and row is None:
            not_in_csv.append(name)
            notes.append("CSV에 없음(npz의 성공 표시를 씀)")
        if row is not None:
            ep["success"] = row["success"]           # 사람 판정. 빈칸이면 모름(None) = 성공으로 쓰지 않음
            notes.append("CSV success_manual=" + {True: "1", False: "0", None: "빈칸"}[row["success"]])
            if row["start_pose"]:
                if poses and poses[0].upper() != row["start_pose"].upper():
                    notes.append(f"출발점이 다름: info {poses[0]} / CSV {row['start_pose']}")
                poses.append(row["start_pose"])
                ep["start_pose"] = row["start_pose"]  # 사람이 고칠 수 있는 CSV 쪽을 씀
        ok = pose_allowed(poses, allowed)
        log(f"  {name}: 출발점 {ep['start_pose'] or '모름'}{'' if ok else ' -> 뺌'} | " + " | ".join(notes))
        if ok:
            eps.append(ep)
        else:
            excluded.append(dict(file=name, start_pose="/".join(dict.fromkeys(poses)) or "모름"))
    rule = "S로 시작하는 평가용 출발점 제외(기본)" if allowed is None else "이 출발점만: " + ",".join(sorted(allowed))
    log(f"출발점 거르기 [{rule}]: {len(excluded)}개 뺌, {len(eps)}개 남음"
        + (" (" + ", ".join(f"{e['file']}={e['start_pose']}" for e in excluded) + ")" if excluded else ""))
    odd = [e["name"] for e in eps if allowed is None and not e["start_pose"].upper().startswith("T")]
    if odd:
        log(f"경고: 출발점이 학습용 이름(T...)이 아니거나 모르는 에피소드 {len(odd)}개를 씁니다. 평가 출발점이 아닌지 확인: {odd}")
    stat = dict(n_files=len(files), csv=os.path.basename(csv_path) if csv_path else None, start_pose_rule=rule,
                n_excluded_start_pose=len(excluded), excluded_start_pose=excluded,
                n_not_in_csv=len(not_in_csv), unknown_or_not_T_start=odd)
    return eps, stat


# ------------------------------------------------------------------ 미세조정
def finetune(real_dir, init_path, sim_globs, out_path, sim_max=100_000, w_int=5.0, use_success=False,
             w_success=1.0, epochs=8, lr=3e-4, val_frac=0.2, seed=0, allow_pickle=False, log=print,
             csv_path=None, start_poses=None):
    import torch
    from train import eval_mse, export_npz, fit, model_from_npz

    eps, sel_stat = select_episodes(real_dir, csv_path, start_poses, allow_pickle, log)
    if not eps:
        raise SystemExit("쓸 수 있는 에피소드가 없습니다 (폴더, 출발점 거르기 확인).")
    n_int = int(sum(e["inter"].sum() for e in eps))
    log(f"읽은 에피소드 {len(eps)}개, 장면 {sum(e['n'] for e in eps)}개, 개입 장면 {n_int}개, "
        f"성공 표시된 에피소드 {sum(1 for e in eps if e['success'])}개")
    if n_int == 0:
        raise SystemExit("개입 장면이 하나도 없어 미세조정할 정답 데이터가 없습니다.")

    # 검증: 개입이 있는 에피소드 일부를 통째로 떼어 냄 (하나뿐이면 그 에피소드의 마지막 20% 개입 장면)
    n_resc = sum(1 for e in eps if e["success"] and e["inter"].any())
    if use_success and n_resc:
        log(f"주의: 성공 에피소드 중 {n_resc}개는 사람이 도와서 성공한 것입니다. --use-success 는 그 에피소드에서 로봇이 "
            "혼자 몬 장면(틀어지던 순간 포함)도 정답으로 씁니다.")
    rng = np.random.default_rng(seed)
    with_int = [i for i, e in enumerate(eps) if e["inter"].any()]
    hold = set()
    tail_only = None
    if len(with_int) >= 2:
        k = max(1, int(round(len(with_int) * val_frac)))
        hold = set(rng.choice(with_int, size=k, replace=False).tolist())
    else:
        tail_only = with_int[0]
    tr_parts, va_s, va_c = [], [], []
    for i, e in enumerate(eps):
        idx_int = np.where(e["inter"])[0]
        if i in hold:
            va_s.append(e["scan"][idx_int]); va_c.append(e["cmd"][idx_int])
            continue
        if i == tail_only:
            cut = idx_int[int(len(idx_int) * (1 - val_frac)):]
            va_s.append(e["scan"][cut]); va_c.append(e["cmd"][cut])
            idx_int = np.setdiff1d(idx_int, cut)
        w = np.zeros(e["n"], np.float32)
        w[idx_int] = w_int
        if use_success and e["success"]:
            auto = np.setdiff1d(np.where(~e["inter"])[0], cut if i == tail_only else [])
            w[auto] = w_success
        use = w > 0
        if use.any():
            tr_parts.append((e["scan"][use], e["cmd"][use], w[use], f"real:{i}"))
    vx, vy = np.concatenate(va_s), np.concatenate(va_c)

    # 시뮬레이션 선생 데이터 (추림)
    sim_files = sorted({f for g in sim_globs for f in glob.glob(os.path.join(HERE, g))})
    sim = concat([load_dataset(f) for f in sim_files]) if sim_files else None
    if sim is not None and len(sim[0]):
        sel = rng.permutation(len(sim[0]))
        sim_val = sel[:5000]
        sel = sel[5000:5000 + sim_max]
        sx, sy = sim[0][sel], sim[1][sel]
        svx, svy = sim[0][sim_val], sim[1][sim_val]
    else:
        log("경고: 시뮬레이션 데이터가 없습니다 (run_all.py 먼저). 실제 데이터만으로 미세조정합니다.")
        sx = np.zeros((0, N_BEAMS), np.float32); sy = np.zeros((0, 2), np.float32)
        svx, svy = sx, sy
    # 어떤 시뮬레이션 데이터를 썼는지 (파일 이름이 아니라 meta의 source로도 확인)
    sim_names = [os.path.relpath(f, HERE).replace("\\", "/") if f.startswith(HERE) else os.path.basename(f)
                 for f in sim_files]
    sim_sources = {}
    if len(sx):
        src, cnt = np.unique(sim[2]["source"][sel], return_counts=True)
        sim_sources = {str(a): int(b) for a, b in zip(src, cnt)}
    log(f"시뮬레이션 데이터 파일 {len(sim_files)}개에서 {len(sx)}장면 사용: {sim_names}, 출처별 {sim_sources}")
    has_dagger = "sim_dagger" in sim_sources
    if has_dagger:
        log("경고: 시뮬레이션 DAgger 데이터(자동 선생의 교정)가 섞였습니다. A보다 나아져도 '사람 개입 덕분'이라고 말할 수 없습니다.")

    X = np.concatenate([sx] + [p[0] for p in tr_parts])
    Y = np.concatenate([sy] + [p[1] for p in tr_parts])
    W = np.concatenate([np.ones(len(sx), np.float32)] + [p[2] for p in tr_parts])
    keys = np.array(["sim"] * len(sx) + sum([[p[3]] * len(p[0]) for p in tr_parts], []))
    n_real_tr = int(sum(len(p[0]) for p in tr_parts))

    torch.manual_seed(seed)
    model0 = model_from_npz(init_path)
    before = dict(real_val=eval_mse(model0, vx, vy), sim_val=eval_mse(model0, svx, svy))
    model, hist = fit(X, Y, keys, init=model0, epochs=epochs, lr=lr, weights=W, val_override=(vx, vy),
                      log=log, tag="C_real", seed=seed)
    after = dict(real_val=eval_mse(model, vx, vy), sim_val=eval_mse(model, svx, svy))
    export_npz(model, out_path)
    report = dict(
        init=os.path.relpath(init_path, HERE) if init_path.startswith(HERE) else init_path,
        out=os.path.basename(out_path), real_dir=os.path.basename(os.path.normpath(real_dir)), n_episodes=len(eps),
        **sel_stat, used_files=[e["name"] for e in eps], held_out_files=[eps[i]["name"] for i in sorted(hold)],
        sim_files=sim_names, sim_source_counts=sim_sources, sim_has_dagger=has_dagger,
        n_steps=int(sum(e["n"] for e in eps)), n_intervention_steps=n_int,
        n_success_episodes=int(sum(1 for e in eps if e["success"])),
        n_success_unknown=int(sum(1 for e in eps if e["success"] is None)),
        n_success_with_intervention=int(sum(1 for e in eps if e["success"] and e["inter"].any())),
        n_val_intervention_steps=int(len(vx)), n_real_train_steps=n_real_tr, n_sim_train_steps=int(len(sx)),
        w_int=w_int, use_success=use_success, w_success=w_success, epochs=epochs, lr=lr,
        val_mse_before=before["real_val"], val_mse_after=after["real_val"],
        sim_val_mse_before=before["sim_val"], sim_val_mse_after=after["sim_val"],
        note="MSE는 v/v_max, w/w_max 단위. val = 떼어 둔 실제 개입 장면(사람 명령). sim_val = 시뮬레이션 선생 장면(잊어버림 확인).",
    )
    rp = os.path.splitext(out_path)[0] + "_report.json"
    with open(rp, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    log(f"실제 개입 검증 MSE: 미세조정 전 {before['real_val']:.5f} -> 후 {after['real_val']:.5f}")
    log(f"시뮬레이션 검증 MSE: 전 {before['sim_val']:.5f} -> 후 {after['sim_val']:.5f}")
    log(f"저장: {out_path}, 보고서: {rp}")
    return report


# ------------------------------------------------------------------ 점검용 가짜 데이터
def _synthetic_drive(student, teacher, seed, condition, rng):
    """학생(policy_A)이 운전하고, 선생 명령과 많이 다르면 '사람'(=선생)이 1초 넘겨받는 식으로 한 에피소드."""
    from sim2d import Episode
    ep = Episode(seed, condition)
    S, Cm, I, T = [], [], [], []
    hold = 0
    while ep.status == "running":
        s = ep.scan()
        vs, ws = student(ep, s)
        vt, wt = teacher(ep, s)
        if hold == 0 and (abs(ws - wt) > 0.25 or abs(vs - vt) > 0.05):
            hold = 10
        if hold > 0:
            v, w, flag = vt + rng.normal(0, 0.005), wt + rng.normal(0, 0.03), True
            hold -= 1
        else:
            v, w, flag = vs, ws, False
        S.append(s); Cm.append((v, w)); I.append(flag); T.append(ep.t)
        ep.step(v, w)
    return np.array(S, np.float32), np.array(Cm, np.float32), np.array(I), np.array(T), ep.status == "success"


# 기록기 형식 가짜 파일: (npz info의 출발점, CSV의 출발점, CSV success_manual, npz success). CSV 출발점 None = CSV에 줄 없음
DRY_CASES = [
    ("T1", "T1", "1", None),     # 접점으로 끝남, 사람이 성공 판정
    ("T2", "T2", "0", None),     # 접점이지만 비뚤어서 실패 판정
    ("T3", "T3", "", None),      # 아직 판정 안 함 -> 성공으로 쓰면 안 됨
    ("S1", "S1", "1", None),     # 평가용 출발점 -> 빠져야 함
    ("T4", "S3", "1", None),     # 사람이 CSV에서 출발점을 고침 -> 빠져야 함
    ("T5", None, None, True),    # CSV에 없는 파일 -> npz의 success를 씀
]


def make_synthetic(folder, csv_path, init_path, seed=0):
    """점검용 폴더와 episodes.csv. 기록기(episode_recorder_node.py)와 같은 키로 DRY_CASES를 쓰고,
    다른 형식 3개(meta 안 intervention / 따로 intervention 키 / 개입 표시 없음)도 섞는다. 돌려줌: {파일: (개입, 장면 수)}"""
    from datafmt import make_meta
    from policies import Student, Teacher
    student, teacher = Student(init_path), Teacher(lead=True)
    rng = np.random.default_rng(seed)
    truth, rows = {}, []
    for k, (p_info, p_csv, judge, npz_succ) in enumerate(DRY_CASES):
        cnd = "clean" if k % 2 == 0 else "clutter"
        S, Cm, I, T, _ = _synthetic_drive(student, teacher, 9_000_000 + k, cnd, rng)
        name = f"ep_{k + 1:04d}_policy_A_{cnd}_20261213_1200{k:02d}.npz"
        meta = make_meta(len(S), k + 1, "real_policy_A", cnd, -1, T)
        meta["source"][I] = "real_interv"
        arr = dict(scan=S, cmd=Cm, cmd_sent=Cm, meta=meta, intervention=I, contact=np.array(True), t=T,
                   contact_flags=np.arange(len(S)) == len(S) - 1, odom=np.zeros((len(S), 3), np.float32),
                   info=np.array(json.dumps(dict(start_pose=p_info, controller="policy_A", result="contact"))))
        if npz_succ is not None:
            arr["success"] = np.array(npz_succ)
        np.savez_compressed(os.path.join(folder, name), **arr)
        truth[name] = (I, len(S))
        if p_csv is not None:
            rows.append(dict(episode=k + 1, start_pose=p_csv, result="contact", contact=1, success_manual=judge,
                             failure_cause="비뚤어짐" if judge == "0" else "", file=name))
    rows.append(dict(episode=99, start_pose="T1", result="abort", contact=0, success_manual="", failure_cause="", file=""))
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for k in range(3):
        S, Cm, I, T, succ = _synthetic_drive(student, teacher, 9_000_100 + k, "clean", rng)
        name = f"old_ep{k:03d}.npz"
        p = os.path.join(folder, name)
        if k == 0:
            meta = np.zeros(len(S), dtype=[("t", "<f4"), ("intervention", "?"), ("success", "?")])
            meta["t"] = T; meta["intervention"] = I; meta["success"] = succ
            np.savez(p, scan=S, cmd=Cm, meta=meta)
        elif k == 1:
            np.savez(p, scan=S, cmd=Cm, intervention=I, success=np.array(succ))
        else:
            np.savez(p, scan=S, cmd=Cm)          # 개입 표시 없는 파일 (개입 0으로 처리돼야 함)
            I = np.zeros(len(S), bool)
        truth[name] = (I, len(S))
    return truth


def dry_run(a):
    """임시 폴더의 가짜 데이터로 고르기(CSV·출발점)·학습·보고서를 끝까지 확인. models/ 는 건드리지 않음."""
    import test_policy_numpy
    quiet = lambda *x: None  # noqa: E731
    tmp = tempfile.mkdtemp(prefix="finetune_real_dry_")
    try:
        real, csvp = os.path.join(tmp, "episodes"), os.path.join(tmp, "episodes.csv")
        os.makedirs(real)
        print(f"[dry-run] 가짜 실제 에피소드를 만드는 중: {real}")
        truth = make_synthetic(real, csvp, a.init)
        pose = {n: DRY_CASES[k][0] for k, n in enumerate(sorted(n for n in truth if n.startswith("ep_")))}
        by_pose = {v: k for k, v in pose.items()}
        n_old = len(truth) - len(pose)

        # 1) CSV 있음 + 기본 거르기: S1, (CSV에서 S3로 고친) T4가 빠지고, 성공 판정은 CSV를 따름
        eps, st = select_episodes(real, csvp, log=quiet)
        succ = {e["name"]: e["success"] for e in eps}
        assert {x["file"] for x in st["excluded_start_pose"]} == {by_pose["S1"], by_pose["T4"]}, st
        assert [succ[by_pose[p]] for p in ("T1", "T2", "T3", "T5")] == [True, False, None, True], succ
        assert len(eps) == 4 + n_old and st["n_not_in_csv"] == 1 + n_old
        # 2) --start-poses
        eps2, st2 = select_episodes(real, csvp, ["T1", "T2"], log=quiet)
        assert {e["name"] for e in eps2} == {by_pose["T1"], by_pose["T2"]} and st2["n_excluded_start_pose"] == len(truth) - 2
        # 3) CSV 없음: 예전처럼 npz의 성공 표시만. 접점만으로는 성공이 아님
        eps3, st3 = select_episodes(real, None, log=quiet)
        succ3 = {e["name"]: e["success"] for e in eps3}
        assert {x["file"] for x in st3["excluded_start_pose"]} == {by_pose["S1"]}
        assert [succ3[by_pose[p]] for p in ("T1", "T2", "T3", "T5")] == [None, None, None, True]
        # 4) 엑셀(cp949)로 저장한 CSV, 윈도우 경로가 적힌 file 칸
        csv2 = os.path.join(tmp, "excel.csv")
        with open(csvp, encoding="utf-8") as fh:
            txt = fh.read().replace(by_pose["T1"], "C:\\dock\\" + by_pose["T1"])
        with open(csv2, "w", encoding="cp949") as fh:
            fh.write(txt)
        assert read_episode_csv(csv2, quiet) == read_episode_csv(csvp, quiet)
        print("[dry-run] 고르기 점검 통과: CSV 판정(1/0/빈칸/줄 없음), 평가 출발점 제외, --start-poses, CSV 없음, cp949")

        # 5) 끝까지 학습 (CSV + --use-success, 시뮬레이션 데이터는 기본값 = 선생 시연만)
        out = os.path.join(tmp, "policy_C_real.npz")
        rep = finetune(real, a.init, a.sim_data, out, sim_max=min(a.sim_max, 20_000), w_int=a.w_int,
                       use_success=True, w_success=a.w_success, epochs=3, lr=a.lr, val_frac=a.val_frac, csv_path=csvp)
        want = sum(truth[n][1] if succ[n] else int(truth[n][0].sum())
                   for n in succ if n not in rep["held_out_files"])
        assert rep["n_real_train_steps"] == want, (rep["n_real_train_steps"], want)
        assert set(rep["used_files"]) == set(succ) and rep["n_excluded_start_pose"] == 2
        if rep["n_sim_train_steps"]:
            assert rep["sim_has_dagger"] == any("dagger" in g for g in a.sim_data), rep["sim_source_counts"]
        assert test_policy_numpy.check(out)
        # 6) DAgger 데이터를 일부러 넣으면 경고하고 보고서에 남는지
        if glob.glob(os.path.join(HERE, "data", "dagger_*.npz")):
            out2 = os.path.join(tmp, "with_dagger.npz")
            rep2 = finetune(real, a.init, ["data/teacher_*.npz", "data/dagger_*.npz"], out2, sim_max=5_000, epochs=1,
                            csv_path=csvp, start_poses=["T1", "T2", "T3"], log=quiet)
            assert rep2["sim_has_dagger"] and any("dagger" in f for f in rep2["sim_files"])
            print(f"[dry-run] DAgger를 직접 넣은 경우도 보고서에 남음: {rep2['sim_source_counts']}")
        print("[dry-run] 모두 통과. 임시 폴더는 지웁니다.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--real-dir", help="실제 에피소드 .npz 폴더")
    ap.add_argument("--init", default=os.path.join(HERE, "models", "policy_A.npz"))
    ap.add_argument("--csv", help="기록기의 episodes.csv. success_manual(1/0/빈칸)을 성공 판정으로 씀(파일 이름으로 맞춤)")
    ap.add_argument("--start-poses", help="쓸 출발점만 쉼표로 (예: T1,T2,T3,T4,T5). 없으면 S로 시작하는 평가용 출발점만 뺌")
    ap.add_argument("--sim-data", nargs="*", default=["data/teacher_*.npz"],
                    help="시뮬레이션 데이터 (learning 폴더 기준 glob). 기본은 선생 시연만. data/dagger_*.npz 를 더 적으면 "
                         "사람 개입의 효과와 자동 교정의 효과를 구분할 수 없음")
    ap.add_argument("--sim-max", type=int, default=100_000, help="시뮬레이션 장면 최대 개수(무작위 추림)")
    ap.add_argument("--w-int", type=float, default=5.0, help="실제 개입 장면 가중치")
    ap.add_argument("--use-success", action="store_true", help="성공 에피소드의 자율 주행 장면도 씀")
    ap.add_argument("--w-success", type=float, default=1.0)
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--val-frac", type=float, default=0.2)
    ap.add_argument("--allow-pickle", action="store_true", help="meta가 pickle 객체일 때만 (우리 recorder 파일일 때)")
    ap.add_argument("--out", default=os.path.join(HERE, "models", "policy_C_real.npz"))
    ap.add_argument("--dry-run", action="store_true", help="임시 폴더에 가짜 실제 데이터를 만들어 끝까지 점검 (models/ 안 건드림)")
    a = ap.parse_args()
    import torch
    torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
    if not os.path.exists(a.init):
        raise SystemExit(f"시작 가중치가 없습니다: {a.init} (run_all.py 먼저)")
    if a.dry_run:
        dry_run(a)
        return
    if not a.real_dir:
        ap.error("--real-dir 또는 --dry-run 이 필요합니다")
    finetune(a.real_dir, a.init, a.sim_data, a.out, sim_max=a.sim_max, w_int=a.w_int, use_success=a.use_success,
             w_success=a.w_success, epochs=a.epochs, lr=a.lr, val_frac=a.val_frac, allow_pickle=a.allow_pickle,
             csv_path=a.csv, start_poses=[p.strip() for p in a.start_poses.split(",") if p.strip()]
             if a.start_poses else None)


if __name__ == "__main__":
    main()

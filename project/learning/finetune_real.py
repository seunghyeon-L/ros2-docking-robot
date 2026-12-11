"""실제 로봇 개입 데이터로 C_real 만들기 (DAgger 방식: 사람이 넘겨받아 운전한 장면 = 정답 명령).

입력: Pi의 ROS episode_recorder가 저장한 에피소드 .npz 폴더. 파일마다
  scan (N,180 float32, datafmt 형식으로 이미 정규화), cmd (N,2, 실제로 로봇에 보낸 [v, w]),
  개입 표시: meta['intervention'] (구조체 필드) 또는 따로 'intervention' (N,) bool. 없으면 없다고 출력.
  성공 표시(선택): 'success' 키(스칼라 또는 (N,)), meta['success'], 또는 'dock_contact' (N,) 중 하나라도 참.
방법:
  policy_A 가중치에서 시작 -> 학습 데이터 = 시뮬레이션 선생 데이터(일부 추림)
  + 실제 개입 장면(가중치 --w-int, 기본 5) + (--use-success) 성공 에피소드의 자율 주행 장면(가중치 --w-success)
  -> 몇 에포크 미세조정 -> 떼어 둔 실제 개입 장면으로 검증 -> policy_C_real.npz (같은 npz 형식) + 보고서.
개입하지 않은 장면은 로봇 자신의 명령이라 정답이 아니므로, 성공 에피소드가 아니면 쓰지 않는다.

    .venv\\Scripts\\python.exe finetune_real.py --real-dir D:\\episodes
    .venv\\Scripts\\python.exe finetune_real.py --dry-run      # 임시 폴더에 가짜 데이터를 만들어 끝까지 점검
"""
import argparse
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
    return dict(scan=scan, cmd=cmd, inter=inter, success=succ, n=n), notes


# ------------------------------------------------------------------ 미세조정
def finetune(real_dir, init_path, sim_globs, out_path, sim_max=100_000, w_int=5.0, use_success=False,
             w_success=1.0, epochs=8, lr=3e-4, val_frac=0.2, seed=0, allow_pickle=False, log=print):
    import torch
    from train import eval_mse, export_npz, fit, model_from_npz

    files = sorted(glob.glob(os.path.join(real_dir, "*.npz")))
    log(f"실제 에피소드 파일 {len(files)}개: {real_dir}")
    eps = []
    for f in files:
        ep, notes = load_real_episode(f, allow_pickle)
        log(f"  {os.path.basename(f)}: " + " | ".join(notes))
        if ep is not None:
            ep["name"] = os.path.basename(f)
            eps.append(ep)
    if not eps:
        raise SystemExit("읽을 수 있는 에피소드가 없습니다.")
    n_int = int(sum(e["inter"].sum() for e in eps))
    log(f"읽은 에피소드 {len(eps)}개, 장면 {sum(e['n'] for e in eps)}개, 개입 장면 {n_int}개, "
        f"성공 표시된 에피소드 {sum(1 for e in eps if e['success'])}개")
    if n_int == 0:
        raise SystemExit("개입 장면이 하나도 없어 미세조정할 정답 데이터가 없습니다.")

    # 검증: 개입이 있는 에피소드 일부를 통째로 떼어 냄 (하나뿐이면 그 에피소드의 마지막 20% 개입 장면)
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
    log(f"시뮬레이션 데이터 파일 {len(sim_files)}개에서 {len(sx)}장면 사용")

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
        out=os.path.basename(out_path), real_dir=real_dir, n_files=len(files), n_episodes=len(eps),
        n_steps=int(sum(e["n"] for e in eps)), n_intervention_steps=n_int,
        n_success_episodes=int(sum(1 for e in eps if e["success"])),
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
def make_synthetic(folder, init_path, n_eps=6, seed=0):
    """시뮬레이터에서 학생(policy_A)이 운전하고, 선생 명령과 많이 다르면 '사람'(=선생)이 1초 넘겨받는 식으로 기록.
    형식을 섞어 저장: 구조체 meta 안 intervention / 따로 intervention 키 / 개입 표시 없음."""
    from policies import Student, Teacher
    from sim2d import Episode
    student, teacher = Student(init_path), Teacher(lead=True)
    rng = np.random.default_rng(seed)
    for k in range(n_eps):
        ep = Episode(9_000_000 + k, "clean" if k % 2 == 0 else "clutter")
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
        S, Cm, I = np.array(S, np.float32), np.array(Cm, np.float32), np.array(I)
        succ = ep.status == "success"
        p = os.path.join(folder, f"real_ep{k:03d}.npz")
        if k % 3 == 0:
            meta = np.zeros(len(S), dtype=[("t", "<f4"), ("intervention", "?"), ("success", "?")])
            meta["t"] = T; meta["intervention"] = I; meta["success"] = succ
            np.savez(p, scan=S, cmd=Cm, meta=meta)
        elif k % 3 == 1:
            meta = np.zeros(len(S), dtype=[("t", "<f4")]); meta["t"] = T
            np.savez(p, scan=S, cmd=Cm, meta=meta, intervention=I, success=np.array(succ))
        else:
            np.savez(p, scan=S, cmd=Cm)  # 개입 표시 없는 파일 (경고가 나와야 함)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--real-dir", help="실제 에피소드 .npz 폴더")
    ap.add_argument("--init", default=os.path.join(HERE, "models", "policy_A.npz"))
    ap.add_argument("--sim-data", nargs="*", default=["data/teacher_*.npz", "data/dagger_*.npz"],
                    help="시뮬레이션 선생 라벨 데이터 (learning 폴더 기준 glob)")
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
        tmp = tempfile.mkdtemp(prefix="finetune_real_dry_")
        try:
            real = os.path.join(tmp, "episodes")
            os.makedirs(real)
            print(f"[dry-run] 가짜 실제 에피소드를 만드는 중: {real}")
            make_synthetic(real, a.init)
            out = os.path.join(tmp, "policy_C_real.npz")
            finetune(real, a.init, a.sim_data, out, sim_max=min(a.sim_max, 20_000), w_int=a.w_int,
                     use_success=True, w_success=a.w_success, epochs=3, lr=a.lr, val_frac=a.val_frac)
            import test_policy_numpy
            ok = test_policy_numpy.check(out)
            print(f"[dry-run] 끝. numpy==torch: {ok}. 임시 폴더는 지웁니다.")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return
    if not a.real_dir:
        ap.error("--real-dir 또는 --dry-run 이 필요합니다")
    finetune(a.real_dir, a.init, a.sim_data, a.out, sim_max=a.sim_max, w_int=a.w_int, use_success=a.use_success,
             w_success=a.w_success, epochs=a.epochs, lr=a.lr, val_frac=a.val_frac, allow_pickle=a.allow_pickle)


if __name__ == "__main__":
    main()

"""학생 MLP 학습 (PyTorch, CPU로 충분). README 9-3.

모델: 180 -> 256 -> 256 -> 2, ReLU, 출력 tanh x [v_max, w_max].
손실: 평균제곱오차(MSE). v와 w의 크기가 달라(0.12 vs 0.6) 각각 v_max, w_max로 나눈 단위에서 잰다.
좌우 거울 증강(스캔을 뒤집고 w 부호를 바꿈): 퍼지 규칙과 충전대가 좌우 대칭이라 맞는 증강.
검증: 에피소드 단위로 10%를 떼어 냄(같은 에피소드의 비슷한 장면이 양쪽에 섞이지 않게).
"""
import numpy as np
import torch
from torch import nn

import dock_config as C
from datafmt import N_BEAMS, RANGE_MAX, RANGE_MIN

SCALE = np.array([C.V_MAX, C.W_MAX], np.float32)


class MLP(nn.Module):
    def __init__(self, n_in=N_BEAMS, hidden=256):
        super().__init__()
        self.l1 = nn.Linear(n_in, hidden)
        self.l2 = nn.Linear(hidden, hidden)
        self.l3 = nn.Linear(hidden, 2)
        self.register_buffer("scale", torch.tensor(SCALE))
        # 입력 표준화 (칸마다 평균·표준편차). 내보낼 때 W1, b1에 접어 넣어 npz 형식은 그대로다.
        self.register_buffer("mu", torch.zeros(n_in))
        self.register_buffer("sigma", torch.ones(n_in))

    def forward_unit(self, x):  # tanh 출력 (-1..1), 손실 계산용
        x = (x - self.mu) / self.sigma
        h = torch.relu(self.l1(x))
        h = torch.relu(self.l2(h))
        return torch.tanh(self.l3(h))

    def forward(self, x):       # [v, w] (m/s, rad/s)
        return self.forward_unit(x) * self.scale


def mirror(scan, cmd):
    """좌우 거울: 칸 i(각도 θ) <-> 칸 179-i(각도 -θ), w -> -w"""
    return scan[:, ::-1].copy(), cmd * np.array([1.0, -1.0], np.float32)


def group_keys(meta):
    return np.char.add(np.char.add(meta["source"].astype(str), ":"), meta["episode_id"].astype(str))


def split_by_group(keys, val_frac, seed):
    rng = np.random.default_rng(seed)
    uniq = np.unique(keys)
    rng.shuffle(uniq)
    n_val = max(1, int(round(len(uniq) * val_frac))) if val_frac > 0 else 0
    val_set = set(uniq[:n_val].tolist())
    is_val = np.array([k in val_set for k in keys])
    return ~is_val, is_val


def _loss(model, x, y_unit, w=None):
    err = (model.forward_unit(x) - y_unit) ** 2
    per = err.mean(1)
    if w is None:
        return per.mean()
    return (per * w).sum() / w.sum()


@torch.no_grad()
def eval_mse(model, scan, cmd, bs=8192):
    """정규화 단위 MSE (v/v_max, w/w_max)."""
    if len(scan) == 0:
        return float("nan")
    model.eval()
    tot = 0.0
    for i in range(0, len(scan), bs):
        x = torch.from_numpy(scan[i:i + bs])
        y = torch.from_numpy(np.clip(cmd[i:i + bs] / SCALE, -1, 1))
        tot += float(((model.forward_unit(x) - y) ** 2).mean(1).sum())
    return tot / len(scan)


def fit(scan, cmd, keys, init=None, epochs=30, lr=1e-3, bs=512, val_frac=0.1, seed=0,
        mirror_aug=True, weights=None, val_override=None, log=print, tag="", standardize=True):
    """반환: (model, history[list of dict])

    weights: 샘플별 가중치 (None이면 모두 1). val_override: (scan, cmd) 를 주면 그것으로 검증.
    """
    torch.manual_seed(seed)
    tr, va = split_by_group(keys, 0.0 if val_override is not None else val_frac, seed)
    xs, ys = scan[tr], cmd[tr]
    ws = None if weights is None else weights[tr].astype(np.float32)
    if mirror_aug:
        ms, mc = mirror(xs, ys)
        xs, ys = np.concatenate([xs, ms]), np.concatenate([ys, mc])
        if ws is not None:
            ws = np.concatenate([ws, ws])
    if val_override is not None:
        vx, vy = val_override
    else:
        vx, vy = scan[va], cmd[va]
    model = MLP()
    if init is not None:
        model.load_state_dict(init.state_dict())   # 미세조정: 표준화 값도 처음 모델 것을 그대로
    elif standardize:
        model.mu.copy_(torch.from_numpy(xs.mean(0).astype(np.float32)))
        model.sigma.copy_(torch.from_numpy(np.maximum(xs.std(0), 0.02).astype(np.float32)))
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, epochs))
    X = torch.from_numpy(np.ascontiguousarray(xs))
    Y = torch.from_numpy(np.clip(ys / SCALE, -1, 1).astype(np.float32))
    W = None if ws is None else torch.from_numpy(ws)
    g = torch.Generator().manual_seed(seed)
    sub = np.random.default_rng(seed).permutation(len(xs))[:20000]  # 0에포크 학습 손실은 무작위 표본으로
    hist = [dict(tag=tag, epoch=0, train=eval_mse(model, xs[sub], ys[sub]), val=eval_mse(model, vx, vy))]
    for ep in range(1, epochs + 1):
        model.train()
        perm = torch.randperm(len(X), generator=g)
        tot, n = 0.0, 0
        for i in range(0, len(X), bs):
            idx = perm[i:i + bs]
            loss = _loss(model, X[idx], Y[idx], None if W is None else W[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx); n += len(idx)
        sched.step()
        h = dict(tag=tag, epoch=ep, train=tot / n, val=eval_mse(model, vx, vy))
        hist.append(h)
        if ep == 1 or ep % 5 == 0 or ep == epochs:
            log(f"  [{tag}] epoch {ep:3d}  train {h['train']:.5f}  val {h['val']:.5f}  (n_train={len(X)})")
    model.eval()
    return model, hist


def export_npz(model, path):
    sd = {k: v.detach().cpu().double().numpy() for k, v in model.state_dict().items()}
    # 표준화 접어 넣기: W((x-mu)/sigma) + b = (W/sigma) x + (b - W (mu/sigma))
    w1 = sd["l1.weight"] / sd["sigma"][None, :]
    b1 = sd["l1.bias"] - sd["l1.weight"] @ (sd["mu"] / sd["sigma"])
    np.savez(path,
             W1=w1.T.astype(np.float32), b1=b1.astype(np.float32),
             W2=sd["l2.weight"].T.astype(np.float32), b2=sd["l2.bias"].astype(np.float32),
             W3=sd["l3.weight"].T.astype(np.float32), b3=sd["l3.bias"].astype(np.float32),
             v_max=np.float32(C.V_MAX), w_max=np.float32(C.W_MAX), n_beams=np.int32(N_BEAMS),
             range_min=np.float32(RANGE_MIN), range_max=np.float32(RANGE_MAX))


def model_from_npz(path):
    z = np.load(path, allow_pickle=False)
    m = MLP()
    sd = m.state_dict()
    sd["l1.weight"] = torch.from_numpy(z["W1"].T.copy()); sd["l1.bias"] = torch.from_numpy(z["b1"].copy())
    sd["l2.weight"] = torch.from_numpy(z["W2"].T.copy()); sd["l2.bias"] = torch.from_numpy(z["b2"].copy())
    sd["l3.weight"] = torch.from_numpy(z["W3"].T.copy()); sd["l3.bias"] = torch.from_numpy(z["b3"].copy())
    sd["scale"] = torch.tensor([float(z["v_max"]), float(z["w_max"])], dtype=torch.float32)
    m.load_state_dict(sd)
    m.eval()
    return m

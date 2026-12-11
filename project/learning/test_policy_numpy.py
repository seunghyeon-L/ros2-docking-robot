"""numpy 실행(policy_numpy.forward)과 torch 모델 출력이 같은지 확인.

python test_policy_numpy.py [models/policy_A.npz ...]
인자가 없으면 models/ 안의 policy_*.npz 전부. 무작위 입력 + 저장된 데이터의 실제 스캔으로 비교한다.
"""
import glob
import os
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from policy_numpy import forward, load_policy  # noqa: E402
from train import model_from_npz  # noqa: E402

TOL = 1e-5


def check(path, n=2000, seed=0):
    p = load_policy(path)
    assert p["W1"].shape == (180, 256) and p["W2"].shape == (256, 256) and p["W3"].shape == (256, 2)
    assert p["n_beams"] == 180 and abs(p["range_min"] - 0.05) < 1e-6 and abs(p["range_max"] - 3.0) < 1e-6
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.05 / 3.0, 1.0, size=(n, 180)).astype(np.float32)
    data = sorted(glob.glob(os.path.join(HERE, "data", "teacher_*.npz")))
    if data:
        z = np.load(data[0], allow_pickle=False)
        x = np.concatenate([x, z["scan"][:n]])
    y_np = forward(p, x)
    with torch.no_grad():
        y_t = model_from_npz(path)(torch.from_numpy(x)).numpy()
    err = float(np.abs(y_np - y_t).max())
    single = forward(p, x[0])  # (180,) 입력도 되는지
    assert single.shape == (2,)
    ok = err < TOL
    print(f"{os.path.basename(path)}: {len(x)}개 입력, 최대 차이 {err:.2e} -> {'통과' if ok else '실패'}")
    return ok


if __name__ == "__main__":
    paths = sys.argv[1:] or sorted(glob.glob(os.path.join(HERE, "models", "policy_*.npz")))
    if not paths:
        print("models/policy_*.npz 가 없습니다. run_all.py 를 먼저 실행하세요.")
        sys.exit(1)
    sys.exit(0 if all(check(pth) for pth in paths) else 1)

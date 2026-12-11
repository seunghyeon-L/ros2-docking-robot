"""학생 정책 실행 (numpy만 사용, Pi의 ROS 정책 노드에서 그대로 쓰는 용도).

policy_*.npz 키: W1 (180,256), b1, W2 (256,256), b2, W3 (256,2), b3  (float32, y = x @ W + b),
                v_max, w_max, n_beams=180, range_min=0.05, range_max=3.0
입력 x: datafmt 형식 정규화 스캔 (180,) 또는 (N,180). 출력: [v, w] (m/s, rad/s).
"""
import numpy as np

KEYS = ("W1", "b1", "W2", "b2", "W3", "b3")


def load_policy(path):
    z = np.load(path, allow_pickle=False)
    p = {k: z[k].astype(np.float32) for k in KEYS}
    p["v_max"] = float(z["v_max"]); p["w_max"] = float(z["w_max"])
    p["n_beams"] = int(z["n_beams"])
    p["range_min"] = float(z["range_min"]); p["range_max"] = float(z["range_max"])
    p["scale"] = np.array([p["v_max"], p["w_max"]], np.float32)
    return p


def forward(p, x):
    x = np.asarray(x, np.float32)
    h = np.maximum(x @ p["W1"] + p["b1"], 0.0)
    h = np.maximum(h @ p["W2"] + p["b2"], 0.0)
    return np.tanh(h @ p["W3"] + p["b3"]) * p["scale"]


class NumpyPolicy:
    def __init__(self, path):
        self.p = load_policy(path)

    def __call__(self, scan_norm):
        v, w = forward(self.p, scan_norm)
        return float(v), float(w)

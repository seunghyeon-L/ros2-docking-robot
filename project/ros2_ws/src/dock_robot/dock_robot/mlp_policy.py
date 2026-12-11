"""학습 정책 실행 (numpy만). README 9-3.

정책 파일 .npz 키 (시뮬레이터·학습 쪽과 같음):
  W1 (n_beams, H1), b1 (H1,), W2 (H1, H2), b2 (H2,), W3 (H2, 2), b3 (2,)   float32, y = x @ W + b
  v_max, w_max (스칼라), n_beams (=180), range_min, range_max
계산: h1 = relu(x W1 + b1), h2 = relu(h1 W2 + b2), [v, w] = tanh(h2 W3 + b3) * [v_max, w_max]
"""
import argparse

import numpy as np

KEYS = ('W1', 'b1', 'W2', 'b2', 'W3', 'b3')


class MlpPolicy:
    def __init__(self, path):
        with np.load(path, allow_pickle=False) as z:
            missing = [k for k in KEYS + ('v_max', 'w_max') if k not in z.files]
            if missing:
                raise ValueError(f'정책 파일에 키가 없음: {missing} ({path})')
            self.W = [np.asarray(z[k], dtype=np.float32) for k in KEYS]
            self.v_max = float(z['v_max'])
            self.w_max = float(z['w_max'])
            self.n_beams = int(z['n_beams']) if 'n_beams' in z.files else self.W[0].shape[0]
            self.range_min = float(z['range_min']) if 'range_min' in z.files else 0.05
            self.range_max = float(z['range_max']) if 'range_max' in z.files else 3.0
        W1, b1, W2, b2, W3, b3 = self.W
        ok = (W1.shape == (self.n_beams, b1.shape[0]) and W2.shape == (b1.shape[0], b2.shape[0])
              and W3.shape == (b2.shape[0], 2) and b3.shape == (2,))
        if not ok:
            shapes = {k: w.shape for k, w in zip(KEYS, self.W)}
            raise ValueError(f'정책 가중치 모양이 맞지 않음: {shapes}, n_beams={self.n_beams}')
        self.scale = np.array([self.v_max, self.w_max], dtype=np.float32)

    def __call__(self, x):
        """x: (n_beams,) 또는 (N, n_beams) 정규화 스캔 -> (2,) 또는 (N, 2) [v, w]."""
        W1, b1, W2, b2, W3, b3 = self.W
        x = np.asarray(x, dtype=np.float32)
        h = np.maximum(x @ W1 + b1, 0.0)
        h = np.maximum(h @ W2 + b2, 0.0)
        return np.tanh(h @ W3 + b3) * self.scale

    def describe(self):
        hid = [self.W[0].shape[1], self.W[2].shape[1]]
        return (f'MLP {self.n_beams}->{hid[0]}->{hid[1]}->2, v_max={self.v_max}, w_max={self.w_max}, '
                f'range=[{self.range_min}, {self.range_max}]')


def save_random_policy(path, seed=0, n_beams=180, hidden=(256, 256), v_max=0.12, w_max=0.6,
                       range_min=0.05, range_max=3.0):
    """시험용 무작위 정책 파일 (배선·속도 확인용. 도킹은 못 함)."""
    rng = np.random.default_rng(seed)
    sizes = [n_beams, hidden[0], hidden[1], 2]
    out = {}
    for i in range(3):
        fan_in = sizes[i]
        out[f'W{i + 1}'] = (rng.standard_normal((sizes[i], sizes[i + 1])) / np.sqrt(fan_in)).astype(np.float32)
        out[f'b{i + 1}'] = np.zeros(sizes[i + 1], dtype=np.float32)
    np.savez(path, **out, v_max=np.float32(v_max), w_max=np.float32(w_max), n_beams=np.int32(n_beams),
             range_min=np.float32(range_min), range_max=np.float32(range_max))
    return path


def main():
    ap = argparse.ArgumentParser(description='시험용 무작위 정책 .npz 만들기 (도킹 못 함, 배선·속도 확인용)')
    ap.add_argument('path')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--v-max', type=float, default=0.12)
    ap.add_argument('--w-max', type=float, default=0.6)
    a = ap.parse_args()
    save_random_policy(a.path, a.seed, v_max=a.v_max, w_max=a.w_max)
    print(f'저장: {a.path}  ({MlpPolicy(a.path).describe()})')


if __name__ == '__main__':
    main()

"""간단한 V자 충전대 인식기 (180칸 스캔만 사용, 고전 기준선 'fuzzy_perceived'용).

1) 후보: 거리가 이웃보다 먼 점(오목한 곳) 중 양옆이 더 가까운 곳 = V자 안쪽 끝 후보.
2) 후보마다 충전대 틀(dock_config.DOCK_TEMPLATE: 팔-판-팔 꺾은선)을 ICP로 맞춤.
3) 안쪽 점 수, 잔차, 양 팔에 점이 있는지로 고르고, 직전 결과와 가까운 후보를 우선.
출력: 로봇 좌표계의 접점판 가운데 (cx, cy) 와 충전대 축 방향 phi (입구 쪽).
"""
import math

import numpy as np

import dock_config as C
from datafmt import BEAM_CENTERS_RAD, RANGE_MAX

_T = np.array(C.DOCK_TEMPLATE, float)       # 4점 꺾은선
_TA, _TB = _T[:-1], _T[1:]                  # 선분 3개


_AB = _TB - _TA
_NRM = np.stack([-_AB[:, 1], _AB[:, 0]], 1) / np.linalg.norm(_AB, axis=1)[:, None]  # 선분 법선 (충전대 좌표)


def _closest_on_template(q, with_seg=False):
    """q (N,2) 충전대 좌표 -> 꺾은선 위 가장 가까운 점 (N,2), 거리 (N,) [, 선분 번호 (N,)]"""
    t = ((q[:, None, :] - _TA[None]) * _AB[None]).sum(2) / (_AB ** 2).sum(1)[None]
    t = np.clip(t, 0, 1)
    cp = _TA[None] + t[..., None] * _AB[None]                   # N,3,2
    dist = np.linalg.norm(q[:, None, :] - cp, axis=2)           # N,3
    k = dist.argmin(1)
    i = np.arange(len(q))
    if with_seg:
        return cp[i, k], dist[i, k], k
    return cp[i, k], dist[i, k]


def _to_dock(P, cx, cy, phi):
    cs, sn = math.cos(phi), math.sin(phi)
    return np.stack([(P[:, 0] - cx) * cs + (P[:, 1] - cy) * sn,
                     -(P[:, 0] - cx) * sn + (P[:, 1] - cy) * cs], 1)


def _icp(P, c0, phi0, iters=10):
    """앞 3회: 점-점 정렬(멀리서 끌어오기). 나머지: 점-선 Gauss-Newton(얕은 V에서 미끄러지지 않게)."""
    cx, cy, phi = c0[0], c0[1], phi0
    for g in (0.08, 0.06, 0.04):
        m, dist = _closest_on_template(_to_dock(P, cx, cy, phi))
        inl = dist < g
        if inl.sum() < 4:
            return None
        Pm, Mm = P[inl], m[inl]
        pb, mb = Pm.mean(0), Mm.mean(0)
        A, B = Mm - mb, Pm - pb
        phi = math.atan2((A[:, 0] * B[:, 1] - A[:, 1] * B[:, 0]).sum(), (A * B).sum())
        cs, sn = math.cos(phi), math.sin(phi)
        cx = pb[0] - (cs * mb[0] - sn * mb[1])
        cy = pb[1] - (sn * mb[0] + cs * mb[1])
    for _ in range(max(1, iters - 3)):
        m, dist, k = _closest_on_template(_to_dock(P, cx, cy, phi), with_seg=True)
        inl = dist < 0.03
        if inl.sum() < 4:
            return None
        cs, sn = math.cos(phi), math.sin(phi)
        Rm = np.stack([cs * m[inl, 0] - sn * m[inl, 1], sn * m[inl, 0] + cs * m[inl, 1]], 1)
        nd = _NRM[k[inl]]
        nr = np.stack([cs * nd[:, 0] - sn * nd[:, 1], sn * nd[:, 0] + cs * nd[:, 1]], 1)
        e = ((P[inl] - Rm - [cx, cy]) * nr).sum(1)
        J = -np.stack([nr[:, 0], nr[:, 1], -nr[:, 0] * Rm[:, 1] + nr[:, 1] * Rm[:, 0]], 1)
        H = J.T @ J + 1e-6 * np.eye(3)
        dlt = np.linalg.solve(H, -J.T @ e)
        cx += dlt[0]; cy += dlt[1]; phi += dlt[2]
        if abs(dlt[0]) + abs(dlt[1]) < 1e-4 and abs(dlt[2]) < 1e-4:
            break
    q = _to_dock(P, cx, cy, phi)
    m, dist, k = _closest_on_template(q, with_seg=True)
    inl = dist < 0.02
    rms = float(np.sqrt((dist[inl] ** 2).mean())) if inl.any() else 1.0
    # 팔마다 점이 팔 길이 방향으로 얼마나 퍼졌나 (방 모서리 같은 가짜를 거르려고)
    ext = []
    for seg in (0, 2):
        s = inl & (k == seg)
        if s.sum() < 2:
            ext.append(0.0); continue
        proj = ((m[s] - _TA[seg]) * _AB[seg]).sum(1) / np.linalg.norm(_AB[seg])
        ext.append(float(proj.max() - proj.min()))
    return dict(c=(cx, cy), phi=phi, n_in=int(inl.sum()), n_l=int((inl & (k == 0)).sum()),
                n_r=int((inl & (k == 2)).sum()), n_plate=int((inl & (k == 1)).sum()),
                ext_l=ext[0], ext_r=ext[1], rms=rms)


class VDetector:
    def __init__(self, max_cand=5):
        self.max_cand = max_cand
        self.prev = None

    def reset(self):
        self.prev = None

    def __call__(self, scan_norm):
        r = np.asarray(scan_norm, float) * RANGE_MAX
        valid = r < RANGE_MAX - 0.05
        a = BEAM_CENTERS_RAD
        P_all = np.stack([r * np.cos(a), r * np.sin(a)], 1)
        n = len(r)
        cands = []
        for i in np.where(valid)[0]:
            if not (r[i] >= r[(i - 1) % n] and r[i] >= r[(i + 1) % n]):
                continue
            half = max(2, int(math.ceil(math.degrees(math.atan2(0.25, r[i])) / 2)))
            left = r[[(i + k) % n for k in range(1, half + 1)]]
            right = r[[(i - k) % n for k in range(1, half + 1)]]
            depth = min(r[i] - left.min(), r[i] - right.min())
            if depth < 0.03:
                continue
            score = depth
            if self.prev is not None and math.dist(P_all[i], self.prev["c"]) < 0.25:
                score += 1.0
            cands.append((score, i))
        cands.sort(reverse=True)
        P_valid = P_all[valid]
        best = None
        for _, i in cands[: self.max_cand]:
            p = P_all[i]
            P = P_valid[np.linalg.norm(P_valid - p, axis=1) < 0.35]
            if len(P) < 6:
                continue
            near_prev = self.prev is not None and math.dist(p, self.prev["c"]) < 0.25
            phi_to_robot = math.atan2(-p[1], -p[0])
            inits = [phi_to_robot, phi_to_robot + 0.45, phi_to_robot - 0.45]
            if near_prev:
                inits.insert(0, self.prev["phi"])
            for phi0 in inits:
                res = _icp(P, p, phi0, iters=8)
                if (res is None or res["n_in"] < 6 or res["n_l"] < 2 or res["n_r"] < 2 or res["rms"] > 0.015
                        or res["n_plate"] < 1 or min(res["ext_l"], res["ext_r"]) < 0.08):
                    continue
                cx, cy = res["c"]
                if -(cx * math.cos(res["phi"]) + cy * math.sin(res["phi"])) <= 0:  # 입구가 로봇 쪽이어야 함
                    continue
                key = res["n_in"] - 200 * res["rms"]
                tracked = self.prev is not None and math.dist(res["c"], self.prev["c"]) < 0.15
                if tracked:
                    key += 5
                if best is None or key > best[0]:
                    best = (key, res)
                if tracked:  # 직전 결과를 이어 가는 좋은 해를 찾으면 더 찾지 않음 (속도)
                    break
            if best is not None and near_prev:
                break
        if best is None:
            return None
        self.prev = best[1]
        return best[1]


def dock_to_inputs(det, lead):
    """인식 결과 -> 퍼지 입력 d [m], α [도] (sim2d.Episode.gt_inputs 와 같은 정의, 로봇 좌표계)."""
    cx, cy = det["c"]
    ux, uy = math.cos(det["phi"]), math.sin(det["phi"])
    d = math.hypot(cx - C.CONTACT_X, cy)
    gx = min(0.25, 0.6 * d) if (lead and d > 0.15) else 0.0
    gxw, gyw = cx + gx * ux, cy + gx * uy
    a = math.degrees(math.atan2(gyw, gxw))
    return d, a

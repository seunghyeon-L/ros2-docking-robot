"""V자(잘린 V) 충전대 인식: 라이다 점에서 충전대 판 가운데와 충전대 축 방향을 찾는다.

충전대 모양은 synthetic.py 맨 위 설명 (판 0.08 m + 팔 0.20 m 두 개, 축에서 60도씩, 파라미터).

순서
1) 로봇 앞쪽 점을 각도순으로 모아 덩어리로 나눔 (이웃 점 사이가 멀면 끊음)
2) 덩어리마다 split-and-merge로 직선 조각을 만듦 (3점 중앙값으로 잡음을 줄인 점 사용)
3) 조각에서 충전대 자세 후보를 만듦: 팔 두 개 쌍(사이각 120도), 팔 하나(한쪽이 가려질 때), 판 하나
4) 후보마다 빠른 검증으로 추린 뒤, 충전대 전체 모양(판 + 팔 2)을 원래 점에 맞춤 (점-직선 ICP)
5) 검증: 충전대 모양을 라이다 빔으로 그려(raycast) 실제 거리와 비교
   - 맞는 빔 비율이 낮으면 버림
   - 모양보다 멀리 찍힌 빔(충전대가 있으면 가려졌어야 할 빔)이 많으면 버림 (빈 공간 검사)
   - 팔 끝 너머로 같은 직선이 이어지면(벽, 방 모서리) 버림
6) 시간 방향: DockTracker가 오도메트리로 이전 값을 옮기고, 튀는 값은 거르고, 부드럽게 섞음

좌표: 라이다 위치가 원점이고 축은 로봇과 같은 방향(0 = 앞, 반시계 +). 노드가 라이다 위치를 더해 로봇 좌표로 바꿈.
"""
import math
from dataclasses import dataclass

import numpy as np

from dock_robot.synthetic import dock_segments, raycast_each


@dataclass
class DetectorParams:
    plate_width: float = 0.08        # 판 폭 [m]
    arm_length: float = 0.20         # 팔 길이 [m]
    half_opening_deg: float = 60.0   # 충전대 축과 팔 사이 각 [도] (두 팔 사이 = 2배)
    max_range: float = 1.5           # 판 가운데가 이 거리 안에 있어야 함 [m]
    min_range: float = 0.05          # 이보다 가까운 점은 안 씀 [m]
    sector_half_deg: float = 60.0    # 판 가운데 방향이 앞 ±이 각도 안에 있어야 함 [도]
    point_sector_deg: float = 120.0  # 점은 앞 ±이 각도까지 씀 (가까울 때 팔이 옆으로 보임) [도]
    max_view_deg: float = 55.0       # 충전대 축과 (판 가운데 -> 로봇) 방향 사이 최대 각 [도]
    cluster_gap: float = 0.08        # 이웃 점 사이가 이보다 멀면 덩어리를 끊음 [m]
    split_dist: float = 0.02         # split-and-merge 직선 허용 거리 [m]
    min_seg_points: int = 4          # 직선 조각 최소 점 수
    min_len_frac: float = 0.35       # 팔 조각 길이 허용: arm_length × [min, max]
    max_len_frac: float = 1.4
    angle_tol_deg: float = 15.0      # 두 팔 사이 각 허용 오차 [도]
    inlier_dist: float = 0.03        # 모양 맞추기(ICP)에 쓸 점 허용 거리 [m]
    verify_tol: float = 0.02         # 검증에서 빔이 모양에 맞았다고 볼 거리 차 [m] (멀수록 +1 cm/m)
    min_model_beams: int = 12        # 모양이 빔 몇 개 이상 차지해야 함
    min_hits: int = 7                # 맞는 빔 최소 개수
    min_hit_ratio: float = 0.55      # 맞는 빔 / 모양이 차지한 빔
    min_part_hit_ratio: float = 0.5  # 판, 그리고 팔 하나 이상은 각자 이 비율 이상 맞아야 함
    max_violation_ratio: float = 0.15  # 모양보다 멀리 찍힌(또는 반사 없는) 빔 / 모양이 차지한 빔
    max_part_violation_ratio: float = 0.3  # 판·팔 각각의 위반 비율 한도
    viol_margin: float = 0.03        # 모양보다 (verify_tol + 이 값) 넘게 멀리 찍혀야 위반 [m]
    ext_gap: float = 0.03            # 팔 끝 너머 검사 시작 [m]
    ext_length: float = 0.15         # 팔 끝 너머 검사 길이 [m]
    max_ext_hit_ratio: float = 0.5   # 팔 끝 너머 같은 직선 위 빔 비율이 이보다 크면 버림
    icp_iters: int = 8
    max_refine: int = 8              # ICP까지 하는 후보 수


@dataclass
class DockCandidate:
    x: float          # 판 가운데 (라이다 원점 기준) [m]
    y: float
    yaw: float        # 충전대 축 (판에서 로봇 쪽) [rad]
    hits: int
    expected: int
    violations: int
    rms: float
    score: float
    source: str       # 'pair' / 'arm' / 'plate' (후보를 만든 방법)


def _wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _segs(x, y, yaw, P):
    return dock_segments(x, y, yaw, P.plate_width, P.arm_length, P.half_opening_deg)


# ---------------- 1~2) 점, 덩어리, 직선 조각 ----------------

def _front_points(angles, ranges, P):
    a = _wrap(np.asarray(angles, dtype=np.float64))
    r = np.asarray(ranges, dtype=np.float64)
    order = np.argsort(a, kind='stable')
    a, r = a[order], r[order]
    with np.errstate(invalid='ignore'):
        ok = (np.isfinite(r) & (r > P.min_range) & (r < P.max_range + P.arm_length + 0.1)
              & (np.abs(a) <= math.radians(P.point_sector_deg)))
    a, r = a[ok], r[ok]
    # 3점 중앙값 (직선 조각 만들 때만 씀. 모양 맞추기·검증은 원래 점)
    rs = r.copy()
    if r.size >= 3:
        stack = np.vstack([r[:-2], r[1:-1], r[2:]])
        near = (np.abs(stack[0] - stack[1]) < 0.05) & (np.abs(stack[2] - stack[1]) < 0.05)
        rs[1:-1] = np.where(near, np.median(stack, axis=0), r[1:-1])
    raw = np.column_stack([r * np.cos(a), r * np.sin(a)])
    smooth = np.column_stack([rs * np.cos(a), rs * np.sin(a)])
    return a, r, raw, smooth


def _clusters(a, r, pts, P):
    if len(pts) == 0:
        return []
    gaps = np.hypot(*(pts[1:] - pts[:-1]).T)
    da = np.abs(np.diff(a))
    allow = np.maximum(P.cluster_gap, 3.0 * r[1:] * da)
    cut = np.nonzero(gaps > allow)[0]
    starts = np.concatenate([[0], cut + 1])
    ends = np.concatenate([cut, [len(pts) - 1]])
    return [(s, e) for s, e in zip(starts, ends) if e - s + 1 >= P.min_seg_points]


def _fit_line(p):
    c = p.mean(axis=0)
    q = p - c
    _, _, vt = np.linalg.svd(q, full_matrices=False)
    u = vt[0]
    if np.dot(p[-1] - p[0], u) < 0:
        u = -u
    n = np.array([-u[1], u[0]])
    res = q @ n
    t0, t1 = float((p[0] - c) @ u), float((p[-1] - c) @ u)
    return c, u, c + t0 * u, c + t1 * u, float(np.sqrt(np.mean(res ** 2))), float(np.max(np.abs(res)))


def _split_merge(pts, s, e, P):
    """한 덩어리 [s, e]를 직선 조각들의 (시작, 끝) 번호로 나눔."""
    out = []
    stack = [(s, e)]
    while stack:
        i, j = stack.pop()
        if j - i < 2:
            out.append((i, j))
            continue
        p, q = pts[i], pts[j]
        ev = q - p
        L = math.hypot(*ev)
        mid = pts[i + 1:j] - p
        if L < 1e-9:
            dist = np.hypot(*mid.T)
        else:
            dist = np.abs(ev[0] * mid[:, 1] - ev[1] * mid[:, 0]) / L
        k = int(np.argmax(dist))
        if dist[k] > P.split_dist:
            m = i + 1 + k
            stack.append((m, j))
            stack.append((i, m))
        else:
            out.append((i, j))
    out.sort()

    # merge: 잡음으로 잘게 쪼개진 이웃 조각을 되돌림.
    # 판과 팔은 150도로 꺾여(30도 차이) 합치면 오차가 작아 보이므로, 둘 다 길면 방향이 비슷할 때만 합침.
    def piece_dir(i, j):
        v = pts[j] - pts[i]
        return math.atan2(v[1], v[0]), math.hypot(*v)

    merged = True
    while merged and len(out) > 1:
        merged = False
        best, best_k = None, -1
        for k in range(len(out) - 1):
            i, j = out[k][0], out[k + 1][1]
            if j - i + 1 < 3:
                continue
            d1, l1 = piece_dir(*out[k])
            d2, l2 = piece_dir(*out[k + 1])
            short = min(l1, l2) < 0.04 or min(out[k][1] - out[k][0], out[k + 1][1] - out[k + 1][0]) < 3
            if not short and abs(_wrap(d1 - d2)) > math.radians(12.0):
                continue
            _, _, _, _, rms, mx = _fit_line(pts[i:j + 1])
            if mx < 1.5 * P.split_dist and (best is None or rms < best):
                best, best_k = rms, k
        if best_k >= 0:
            out[best_k] = (out[best_k][0], out[best_k + 1][1])
            del out[best_k + 1]
            merged = True
    return out


def extract_segments(angles, ranges, P=None):
    """직선 조각 목록 [(덩어리 번호, 시작점, 끝점, 점 수)] (각도가 커지는 순서 = 오른쪽 -> 왼쪽)."""
    P = P or DetectorParams()
    a, r, raw, smooth = _front_points(angles, ranges, P)
    segs = []
    for ci, (s, e) in enumerate(_clusters(a, r, smooth, P)):
        for i, j in _split_merge(smooth, s, e, P):
            if j - i + 1 < P.min_seg_points:
                continue
            _, _, p0, p1, _, _ = _fit_line(smooth[i:j + 1])
            segs.append((ci, p0, p1, j - i + 1))
    return segs, raw, a, r


# ---------------- 3) 후보 ----------------

def _hypotheses(segs, P):
    h = math.radians(P.half_opening_deg)
    w2 = P.plate_width / 2.0
    back = w2 / math.tan(h)            # 두 팔 직선이 만나는 점(가상 꼭짓점)에서 판 가운데까지
    L = P.arm_length
    out = []

    def lenok(p0, p1):
        d = math.hypot(*(p1 - p0))
        return P.min_len_frac * L <= d <= P.max_len_frac * L

    # 팔 두 개 쌍. 각도순(로봇 오른쪽 -> 왼쪽)으로 먼저 나오는 팔은 바깥끝 -> 안끝, 나중 팔은 안끝 -> 바깥끝
    for k in range(len(segs)):
        ck, a0, a1, _ = segs[k]
        if not lenok(a0, a1):
            continue
        for m in range(k + 1, min(k + 4, len(segs))):
            cm, b0, b1, _ = segs[m]
            if cm != ck or not lenok(b0, b1):
                continue
            ua = a0 - a1
            ub = b1 - b0
            ua = ua / np.linalg.norm(ua)
            ub = ub / np.linalg.norm(ub)
            ang = math.acos(max(-1.0, min(1.0, float(ua @ ub))))
            if abs(ang - 2 * h) > math.radians(P.angle_tol_deg):
                continue
            den = ua[0] * ub[1] - ua[1] * ub[0]
            if abs(den) < 1e-6:
                continue
            w = b0 - a1
            t = (w[0] * ub[1] - w[1] * ub[0]) / den
            apex = a1 + t * ua
            bis = ua + ub
            yaw = math.atan2(bis[1], bis[0])
            out.append((apex[0] + back * math.cos(yaw), apex[1] + back * math.sin(yaw), yaw, 'pair'))

    for _, p0, p1, _ in segs:
        seg_len = math.hypot(*(p1 - p0))
        if lenok(p0, p1):
            # 로봇 오른쪽에 보이는 팔 = 충전대 +y 팔(안끝이 판 +w/2). 각도순으로 바깥끝 p0 -> 안끝 p1.
            # 팔 방향(안->밖) = 축 + h
            u = p0 - p1
            yaw = math.atan2(u[1], u[0]) - h
            n = np.array([-math.sin(yaw), math.cos(yaw)])   # 충전대 +y 방향
            c = p1 - w2 * n
            out.append((c[0], c[1], yaw, 'arm'))
            # 로봇 왼쪽에 보이는 팔 = 충전대 -y 팔. 안끝 p0 -> 바깥끝 p1, 팔 방향 = 축 - h
            u = p1 - p0
            yaw = math.atan2(u[1], u[0]) + h
            n = np.array([-math.sin(yaw), math.cos(yaw)])
            c = p0 + w2 * n
            out.append((c[0], c[1], yaw, 'arm'))
        if 0.5 * P.plate_width <= seg_len <= 1.8 * P.plate_width:
            c = (p0 + p1) / 2.0
            u = p1 - p0
            n = np.array([-u[1], u[0]])
            if n @ (-c) < 0:
                n = -n
            out.append((c[0], c[1], math.atan2(n[1], n[0]), 'plate'))
    return out


def _plausible(x, y, yaw, P):
    rng = math.hypot(x, y)
    if rng > P.max_range or rng < 0.02:
        return False
    if abs(math.atan2(y, x)) > math.radians(P.sector_half_deg):
        return False
    to_robot = math.atan2(-y, -x)
    return abs(_wrap(to_robot - yaw)) <= math.radians(P.max_view_deg)


# ---------------- 4) 모양 맞추기 (ICP) ----------------

def _closest(pts, segs):
    a = segs[:, :2]
    e = segs[:, 2:] - a
    L2 = (e ** 2).sum(axis=1)
    rel = pts[:, None, :] - a[None]
    t = (rel * e[None]).sum(axis=2) / L2[None]
    tc = np.clip(t, 0.0, 1.0)
    q = a[None] + tc[..., None] * e[None]
    d = np.hypot(*(pts[:, None, :] - q).transpose(2, 0, 1))
    j = np.argmin(d, axis=1)
    idx = np.arange(len(pts))
    en = e[j] / np.sqrt(L2[j])[:, None]
    normal = np.column_stack([-en[:, 1], en[:, 0]])
    interior = (t[idx, j] > 0.0) & (t[idx, j] < 1.0)
    return d[idx, j], q[idx, j], normal, interior


def refine(x, y, yaw, pts, P):
    """충전대 모양을 점에 맞춤. 돌려줌 (x, y, yaw, rms, 맞은 점 수) 또는 None."""
    reach = P.arm_length + P.plate_width + 0.1
    local = pts[np.hypot(pts[:, 0] - x, pts[:, 1] - y) < reach]
    if len(local) < 5:
        return None
    for k in range(P.icp_iters):
        d, q, n, interior = _closest(local, _segs(x, y, yaw, P))
        thr = P.inlier_dist * (2.0 if k < 2 else 1.0)
        sel = (d < thr) & interior
        if sel.sum() < 5:
            return None
        p, q, n = local[sel], q[sel], n[sel]
        r = ((p - q) * n).sum(axis=1)
        rel = q - np.array([x, y])
        J = np.column_stack([n[:, 0], n[:, 1], -n[:, 0] * rel[:, 1] + n[:, 1] * rel[:, 0]])
        delta = np.linalg.lstsq(J, r, rcond=None)[0]
        dxy = math.hypot(delta[0], delta[1])
        if dxy > 0.05:                       # 한 번에 너무 크게 움직이지 않게
            delta[:2] *= 0.05 / dxy
        delta[2] = max(-0.2, min(0.2, delta[2]))
        x, y, yaw = x + delta[0], y + delta[1], _wrap(yaw + delta[2])
        if dxy < 1e-4 and abs(delta[2]) < 1e-4:
            break
    d, _, _, interior = _closest(local, _segs(x, y, yaw, P))
    sel = d < P.inlier_dist
    if sel.sum() < 5:
        return None
    return x, y, yaw, float(np.sqrt(np.mean(d[sel] ** 2))), int(sel.sum())


# ---------------- 5) 검증 (빔 그리기) ----------------

def verify(x, y, yaw, angles, ranges, P, loose=False):
    """충전대 모양을 빔으로 그려 실제 거리와 비교. 통과하면 (hits, expected, violations), 아니면 None."""
    segs = _segs(x, y, yaw, P)
    h = math.radians(P.half_opening_deg)
    ends = []
    for k, sgn in ((1, 1.0), (2, -1.0)):     # 팔 끝 너머 검사 선분
        ux, uy = math.cos(yaw + sgn * h), math.sin(yaw + sgn * h)
        mx, my = segs[k, 2], segs[k, 3]
        g0, g1 = P.ext_gap, P.ext_gap + P.ext_length
        ends.append([mx + g0 * ux, my + g0 * uy, mx + g1 * ux, my + g1 * uy])
    allsegs = np.vstack([segs, np.array(ends)])
    # 빔 전체를 그림 (가까우면 팔 끝 너머 검사 선분이 라이다 옆·뒤로 가므로 각도로 자르지 않음)
    a, r = angles, ranges
    each = raycast_each((0.0, 0.0), a, allsegs)
    rm = each[:, :3].min(axis=1)
    exp = np.isfinite(rm)
    n_exp = int(exp.sum())
    if n_exp < P.min_model_beams:
        return None
    tol_k = 2.0 if loose else 1.0
    valid = np.isfinite(r) & (r > 0)
    rr = np.where(valid, r, np.inf)
    tol = tol_k * (P.verify_tol + 0.01 * np.where(exp, rm, 0.0))
    with np.errstate(invalid='ignore'):
        hit = exp & valid & (np.abs(rr - rm) <= tol)
        # 위반: 충전대가 있으면 가려졌어야 할 분명히 먼 반사(잡음과 구분: +viol_margin), 또는 반사 없음(빈 공간)
        viol = exp & (~valid | (rr > rm + tol + P.viol_margin))
    n_hit, n_viol = int(hit.sum()), int(viol.sum())
    min_ratio = 0.5 * P.min_hit_ratio if loose else P.min_hit_ratio
    if n_hit < (P.min_hits // 2 if loose else P.min_hits) or n_hit < min_ratio * n_exp:
        return None
    if loose:
        return n_hit, n_exp, n_viol
    if n_viol > P.max_violation_ratio * n_exp:
        return None
    # 부분별 검사: 판은 맞아야 하고, 팔은 하나 이상 맞아야 함. 어느 부분도 위반이 많으면 안 됨
    part = np.argmin(each[:, :3], axis=1)
    if int((hit & (part == 0)).sum()) < 2:   # 판(접점판)은 빔 2개 이상 맞아야 함
        return None
    good_arms = 0
    for k in range(3):
        sel_k = exp & (part == k)
        n_k = int(sel_k.sum())
        if n_k < 3:
            continue
        h_k, v_k = int((hit & sel_k).sum()), int((viol & sel_k).sum())
        if v_k > P.max_part_violation_ratio * n_k:
            return None
        if k == 0 and h_k < P.min_part_hit_ratio * n_k:
            return None
        if k > 0 and h_k >= max(3, P.min_part_hit_ratio * n_k):
            good_arms += 1
    if good_arms == 0:
        return None
    for k in (3, 4):                         # 팔 끝 너머로 직선이 이어지는가 (벽·방 모서리)
        re = each[:, k]
        ext = np.isfinite(re) & (re < rm - P.inlier_dist)
        n_ext = int(ext.sum())
        if n_ext >= 3:
            with np.errstate(invalid='ignore'):
                eh = ext & valid & (np.abs(rr - re) <= P.inlier_dist + 0.01 * np.where(ext, re, 0.0))
            if eh.sum() > P.max_ext_hit_ratio * n_ext:
                return None
    return n_hit, n_exp, n_viol


def detect(angles, ranges, P=None):
    """라이다 빔 (로봇 방향 각도 [rad], 거리 [m]) -> 충전대 후보 목록 (점수 높은 순)."""
    P = P or DetectorParams()
    angles = _wrap(np.asarray(angles, dtype=np.float64))
    ranges = np.asarray(ranges, dtype=np.float64)
    segs, raw, _, _ = extract_segments(angles, ranges, P)
    if not segs:
        return []
    # 후보 정리: 그럴듯한 것만, 비슷한 것은 하나로
    hyps, seen = [], set()
    for x, y, yaw, src in _hypotheses(segs, P):
        if not _plausible(x, y, yaw, P):
            continue
        key = (round(x / 0.02), round(y / 0.02), round(math.degrees(yaw) / 6.0))
        if key in seen:
            continue
        seen.add(key)
        q = verify(x, y, yaw, angles, ranges, P, loose=True)
        if q is not None:
            hyps.append((q[0] / q[1] * q[0], x, y, yaw, src))
    hyps.sort(key=lambda t: -t[0])
    cands = []
    for _, x, y, yaw, src in hyps[:P.max_refine]:
        ref = refine(x, y, yaw, raw, P)
        if ref is None:
            continue
        x, y, yaw, rms, _ = ref
        if not _plausible(x, y, yaw, P):
            continue
        v = verify(x, y, yaw, angles, ranges, P)
        if v is None:
            continue
        hits, exp, viol = v
        score = hits * (hits / exp) - 2.0 * viol
        dup = False
        for c in cands:
            if math.hypot(c.x - x, c.y - y) < 0.04 and abs(_wrap(c.yaw - yaw)) < math.radians(8):
                dup = True
                if score > c.score:
                    c.x, c.y, c.yaw, c.hits, c.expected = x, y, yaw, hits, exp
                    c.violations, c.rms, c.score, c.source = viol, rms, score, src
                break
        if not dup:
            cands.append(DockCandidate(x, y, yaw, hits, exp, viol, rms, score, src))
    cands.sort(key=lambda c: -c.score)
    return cands


# ---------------- 6) 시간 방향 거르기 ----------------

class DockTracker:
    """충전대 자세를 프레임마다 이어 붙임 (2D 시뮬레이터 fuzzy_perceived 의 '오도메트리 누적 평균'과 같은 생각).

    - predict(dx, dy, dth): 지난 스캔 이후 로봇이 움직인 양(지난 로봇 좌표 기준, 오도메트리)으로 값을 옮김
    - update(t, cands): 예측과 가까운(gate 안) 후보를 골라 지수 평균(alpha = 새 값 비중)
      처음에는 confirm번 연속, 이미 잡은 뒤 멀리 튄 후보로 갈아타려면 switch번 연속 나와야 함
    - found(t, hold): 마지막 갱신이 hold 초 안 (그동안은 오도메트리로 옮긴 값을 씀)
    기본값은 시뮬레이터(policies.Perceived: k=0.3, 0.15m, 5번, 3초)에 맞춤. 처음 잡을 때만 2번(실물 안전).
    """

    def __init__(self, alpha=0.3, gate_dist=0.15, gate_yaw_deg=25.0, confirm=2, switch=5, hold_sec=3.0,
                 drop_sec=None):
        self.alpha = alpha
        self.gate_dist = gate_dist
        self.gate_yaw = math.radians(gate_yaw_deg)
        self.confirm = confirm
        self.switch = switch
        self.hold_sec = hold_sec
        self.drop_sec = hold_sec + 0.5 if drop_sec is None else drop_sec
        self.track = None          # [x, y, yaw]
        self.t_update = None
        self.cand = None           # [x, y, yaw]
        self.cand_hits = 0

    @staticmethod
    def _move(p, dx, dy, dth):
        c, s = math.cos(-dth), math.sin(-dth)
        x, y = p[0] - dx, p[1] - dy
        return [c * x - s * y, s * x + c * y, _wrap(p[2] - dth)]

    def predict(self, dx, dy, dth):
        if self.track is not None:
            self.track = self._move(self.track, dx, dy, dth)
        if self.cand is not None:
            self.cand = self._move(self.cand, dx, dy, dth)

    def _close(self, a, b):
        return (math.hypot(a[0] - b[0], a[1] - b[1]) < self.gate_dist
                and abs(_wrap(a[2] - b[2])) < self.gate_yaw)

    def update(self, t, cands):
        """cands: DockCandidate 목록 (점수 높은 순). 돌려줌: 이번에 쓴 후보 또는 None."""
        if self.track is not None and self.t_update is not None and t - self.t_update > self.drop_sec:
            self.track = None
        used = None
        if cands:
            pick = cands[0]
            if self.track is not None:
                near = [c for c in cands if self._close([c.x, c.y, c.yaw], self.track)]
                if near:
                    pick = near[0]
            z = [pick.x, pick.y, pick.yaw]
            if self.track is not None and self._close(z, self.track):
                a = self.alpha
                tr = self.track
                tr[0] += a * (z[0] - tr[0])
                tr[1] += a * (z[1] - tr[1])
                tr[2] = _wrap(tr[2] + a * _wrap(z[2] - tr[2]))
                self.t_update = t
                self.cand, self.cand_hits = None, 0
                used = pick
            else:
                if self.cand is not None and self._close(z, self.cand):
                    self.cand_hits += 1
                else:
                    self.cand_hits = 1
                self.cand = z
                need = self.confirm if self.track is None else self.switch
                if self.cand_hits >= need:
                    self.track = list(z)
                    self.t_update = t
                    self.cand, self.cand_hits = None, 0
                    used = pick
        return used

    def found(self, t, hold=None):
        hold = self.hold_sec if hold is None else hold
        return self.track is not None and self.t_update is not None and t - self.t_update <= hold

    def reset(self):
        self.track = self.t_update = self.cand = None
        self.cand_hits = 0

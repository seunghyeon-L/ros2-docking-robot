"""실험 진행기(trial_runner)의 기록표 로직 (ROS 없이 시험할 수 있게 따로 둠).

- 순서표: project/experiments/make_schedule.py 가 만든 schedule_<조건>.csv (utf-8-sig)
    trial, round, condition, controller, start_id, start_x_m, start_y_m, start_heading_deg,
    success, time_s, collision, interventions, failure_cause, notes
  success가 빈칸이면 아직 안 한 시도. project/experiments/analyze_trials.py 가 그대로 읽음.
- 에피소드 기록: episode_recorder 의 ~/dock_data/episodes.csv (utf-8)
- 저장은 원자적으로: 임시 파일에 쓰고 바꿔치기 + 직전 판은 <파일>.bak (중간에 꺼져도 반쪽 파일이 안 남음)
"""
import csv
import os
import re
import shutil

LAT_OK_CM = 2.0       # 성공 기준 (README 8-4, 실험_절차.md): 옆 어긋남 ±2cm
HEAD_OK_DEG = 10.0    # 각도 ±10도

CAUSES = {            # 실패 원인 메뉴
    '1': '날개에 먼저 닿음',
    '2': '물건 충돌',
    '3': '오인식',
    '4': '시간 초과',
    '5': '어긋나게 닿음',
    '6': '기타',
}
COLLISION_CAUSES = {'날개에 먼저 닿음', '물건 충돌'}

# project/experiments/make_schedule.py 의 TRAIN_STARTS와 같아야 함 (시험이 비교). x = 앞으로 [m], y = 충전대를 등지고 볼 때 왼쪽 + [m]
# (사람이 충전대를 마주 보면 오른쪽. Gazebo·2D 시뮬레이터와 같은 좌표). 사람에게는 describe_start()로 말해 줌.
# heading = 충전대 축과 나란히 충전대를 보는 방향에서 왼쪽(+)으로 돌린 각도
TRAIN_STARTS = {
    'T1': dict(x=0.70, y=0.10, heading_deg=10),
    'T2': dict(x=0.70, y=-0.10, heading_deg=-10),
    'T3': dict(x=0.90, y=0.00, heading_deg=25),
    'T4': dict(x=0.90, y=0.00, heading_deg=-25),
    'T5': dict(x=1.10, y=-0.20, heading_deg=15),
}


def describe_start(x, y, heading_deg):
    """출발점을 '충전대를 마주 보고 선 사람' 기준의 말로. 좌표의 +y는 마주 본 사람의 오른쪽이다."""
    x, y, h = float(x), float(y), float(heading_deg)
    side = '가운데' if abs(y) < 1e-6 else f"{'오른쪽' if y > 0 else '왼쪽'}으로 {abs(y) * 100:.0f} cm"
    turn = '충전대 축과 나란히' if abs(h) < 1e-6 else f"나란히 놓은 뒤 {'왼쪽' if h > 0 else '오른쪽'}으로 {abs(h):.0f}도 돌리기"
    return f'충전대를 마주 보고, 판에서 {x * 100:.0f} cm 앞, {side}, {turn}'


# ---------------- 파일 ----------------

def detect_encoding(path):
    """utf-8-sig(BOM) / utf-8 / cp949(엑셀 'CSV(쉼표로 분리)'로 저장한 경우)."""
    with open(path, 'rb') as f:
        data = f.read()
    if data.startswith(b'\xef\xbb\xbf'):
        return 'utf-8-sig'
    try:
        data.decode('utf-8')
        return 'utf-8'
    except UnicodeDecodeError:
        return 'cp949'


def read_csv(path):
    """돌려줌: (칸 이름 목록, 줄 목록[dict], 인코딩)."""
    enc = detect_encoding(path)
    with open(path, encoding=enc, newline='') as f:
        r = csv.DictReader(f)
        rows = [dict(x) for x in r]
        return list(r.fieldnames or []), rows, enc


def write_csv_atomic(path, fields, rows, encoding):
    """임시 파일에 다 쓰고 fsync한 뒤 바꿔치기. 직전 내용은 path + '.bak'."""
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding=encoding, newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        for row in rows:
            w.writerow({k: ('' if row.get(k) is None else row.get(k)) for k in fields})
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(path):
        shutil.copy2(path, path + '.bak')
    os.replace(tmp, path)


# ---------------- 판정 ----------------

def parse_number(text):
    """'1.5', '-2', '+0,8' -> float. 빈칸·글자는 None (빈칸을 0으로 치지 않음)."""
    t = (text or '').strip().replace(',', '.')
    if not re.fullmatch(r'[+-]?(\d+(\.\d*)?|\.\d+)', t):
        return None
    return float(t)


def judge(lat_cm, head_deg, wing_first):
    """성공 = 옆 어긋남 ±2cm 안, 각도 ±10도 안, 날개(팔)에 먼저 닿지 않음."""
    return abs(lat_cm) <= LAT_OK_CM and abs(head_deg) <= HEAD_OK_DEG and not wing_first


def suggest_cause(result, lat_cm=None, head_deg=None, wing_first=False):
    """측정값으로 원인 메뉴의 추천 번호."""
    if result == 'timeout':
        return '4'
    if wing_first:
        return '1'
    if lat_cm is not None and head_deg is not None and not judge(lat_cm, head_deg, False):
        return '5'
    return '6'


# ---------------- 순서표 ----------------

def is_pending(row):
    return not (row.get('success') or '').strip()


def pending_indices(rows):
    return [i for i, r in enumerate(rows) if is_pending(r)]


def episode_in_notes(row):
    """시작할 때 notes에 적어 둔 'ep 12' -> 12 (없으면 None). 중간에 꺼졌을 때 이어 붙이려고 씀."""
    m = re.search(r'\bep (\d+)\b', row.get('notes') or '')
    return int(m.group(1)) if m else None


def fill_schedule_row(row, success, time_s, collision, interventions, cause, notes):
    row['success'] = '1' if success else '0'
    row['time_s'] = '' if time_s is None else f'{float(time_s):.2f}'
    row['collision'] = '1' if collision else '0'
    row['interventions'] = str(int(interventions or 0))
    row['failure_cause'] = '' if success else (cause or '기타')
    row['notes'] = notes


def clear_schedule_row(row, notes=''):
    for k in ('success', 'time_s', 'collision', 'interventions', 'failure_cause'):
        row[k] = ''
    row['notes'] = notes


# ---------------- 에피소드 기록 (episodes.csv) ----------------

def find_episode(rows, ep_id):
    for r in rows:
        try:
            if int(r.get('episode', '')) == int(ep_id):
                return r
        except (TypeError, ValueError):
            continue
    return None


def fill_episode_row(row, success, lat_cm, head_deg, cause):
    row['success_manual'] = '' if success is None else ('1' if success else '0')
    row['lateral_cm'] = '' if lat_cm is None else f'{lat_cm:.2f}'
    row['heading_deg'] = '' if head_deg is None else f'{head_deg:.1f}'
    if cause is not None:
        row['failure_cause'] = cause


def episode_judged(row):
    """진행기가 이미 판정을 적은 에피소드인가 (기록기가 미리 채운 값과 구분).

    기록기는 contact 줄은 비워 두고, fail·timeout 줄은 success_manual=0(timeout은 failure_cause='timeout'도)로 미리 채움.
    """
    result = (row.get('result') or '').strip()
    cause = (row.get('failure_cause') or '').strip()
    if result == 'contact':
        return bool((row.get('success_manual') or '').strip())
    if result == 'timeout':
        return bool(cause) and cause != 'timeout'
    return bool(cause)


def mark_episode_redo(row, why):
    """다시 할 시도: 분석에서 빠지도록 result=abort로 바꾸고 이유를 적음."""
    row['result'] = 'abort'
    row['success_manual'] = ''
    row['failure_cause'] = why


def collect_stats(rows, controller, rate_hz):
    """개입 데이터 모으기 통계: T* 출발점, 이 정책, abort 아닌 에피소드."""
    n = n_int = 0
    steps = 0
    for r in rows:
        if not (r.get('start_pose') or '').upper().startswith('T'):
            continue
        if r.get('controller') != controller or (r.get('result') or '') == 'abort':
            continue
        n += 1
        k = int(float(r.get('intervention_steps') or 0))
        steps += k
        n_int += 1 if k > 0 else 0
    return dict(episodes=n, with_intervention=n_int, intervention_sec=steps / rate_hz if rate_hz else 0.0)

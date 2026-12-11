"""충전대·로봇 치수 한곳 모음 (시뮬레이터, V자 인식, ROS 패키지가 같은 값을 쓰도록).

좌표: 충전대 좌표계 = 접점판 가운데가 원점, 충전대 축 = +x (입구 쪽, 로봇이 오는 쪽).
값의 출처: 2026-12-12 코디네이터 결정(충전대 모양, 로봇 외곽), README 12/12 실측(바퀴).
README 955줄의 예전 제안(입구 20cm, 70도, 판 6cm)은 이 값으로 바뀌었다.
"""
import math

# ---- 충전대: 앞이 잘린 V자 (truncated V) ----
PLATE_W = 0.08            # 뒤 접점판 폭 [m] (평판, 도킹 목표)
ARM_LEN = 0.20            # 팔 하나 길이 [m]
ARM_ANGLE_DEG = 60.0      # 충전대 축에서 팔까지 각도 [도] (양쪽 합 120도)
BOARD_H = 0.20            # 판 높이 [m] (라이다 스캔 높이 0.12~0.15m가 지나감)
BOARD_T = 0.005           # 판 두께 [m] (시뮬레이터는 선분으로 근사)

_ca, _sa = math.cos(math.radians(ARM_ANGLE_DEG)), math.sin(math.radians(ARM_ANGLE_DEG))
PLATE_L = (0.0, PLATE_W / 2)                                   # 접점판 왼쪽 끝 (+y)
PLATE_R = (0.0, -PLATE_W / 2)
ARM_L_TIP = (ARM_LEN * _ca, PLATE_W / 2 + ARM_LEN * _sa)       # (0.100, +0.2132)
ARM_R_TIP = (ARM_LEN * _ca, -(PLATE_W / 2 + ARM_LEN * _sa))
DOCK_DEPTH = ARM_LEN * _ca                                     # 0.100 m
DOCK_MOUTH_W = 2 * ARM_L_TIP[1]                                # 0.426 m

# 충전대 앞면 꺾은선 (왼팔 끝 -> 왼쪽 판 끝 -> 오른쪽 판 끝 -> 오른팔 끝): V자 인식 틀
DOCK_TEMPLATE = [ARM_L_TIP, PLATE_L, PLATE_R, ARM_R_TIP]

# ---- 성공 기준 (README 8-4) ----
SUCCESS_LAT = 0.02        # 접점의 옆 어긋남 [m] (접점판 가운데 기준)
SUCCESS_HEAD_DEG = 10.0   # 로봇 방향과 충전대 축(반대 방향)의 차이 [도]

# ---- 로봇 ----
WHEEL_R = 0.0325          # 바퀴 반지름 [m] (12/12 실측 지름 65mm)
TRACK = 0.125             # 바퀴 간격 [m] (12/12 실측)
CONTACT_X = 0.12          # 바퀴축 가운데 -> 앞 접점 블록 끝 [m] (가운데선 위, 12/12 07:45 결정)
                          # 범퍼 앞면(0.08)보다 4cm 앞으로 나온 접점 블록. **실제 로봇에서 재서 바꿀 값(미확인)**
LIDAR_X = 0.0             # 라이다는 바퀴축 가운데 (가정)

# 충돌 외곽 (로봇 좌표, 바퀴축 가운데 원점, +x 앞). 직사각형 3개의 합:
BODY_REAR = -0.13         # 차체 뒤끝 [m] (전체 길이 0.21 = 0.13 + 0.08)
BODY_HALF_W = 0.095       # 차체 폭 0.19의 절반 [m] (바퀴 포함)
BODY_WIDE_FRONT = 0.04    # 폭 0.19 부분의 앞끝 [m] (가정: 바퀴 반지름 0.0325 + 여유, 미확인)
BODY_FRONT = 0.08         # 범퍼 앞면 [m] (바퀴축 앞 0.08)
BUMPER_HALF_W = 0.075     # 범퍼 폭 0.15의 절반 [m]
BLOCK_HALF_W = 0.02       # 접점 블록 폭 약 0.04의 절반 [m]
# 직사각형 (xmin, xmax, ymin, ymax): 차체 / 범퍼 / 접점 블록
FOOTPRINT_RECTS = (
    (BODY_REAR, BODY_WIDE_FRONT, -BODY_HALF_W, BODY_HALF_W),
    (BODY_WIDE_FRONT, BODY_FRONT, -BUMPER_HALF_W, BUMPER_HALF_W),
    (BODY_FRONT, CONTACT_X, -BLOCK_HALF_W, BLOCK_HALF_W),
)
# 확인 계산(방향 오차 0): 블록 끝이 판 가운데에 닿을 때 범퍼 모서리(0.08, ±0.075)는 판에서 4cm.
# 그 높이의 팔은 판에서 (0.075-0.04)/tan60 = 2.0cm -> 여유 약 2cm, 옆 어긋남 약 3.4cm까지 범퍼가 팔에 안 닿음.
# 블록 모서리(±0.02)는 옆 어긋남 2cm부터 판 끝(±0.04)을 넘어 팔에 닿음 = 성공 기준 2cm와 같음.

# ---- 정책 출력 범위 (학생 모델 tanh 크기) ----
V_MAX = 0.15              # m/s
W_MAX = 0.8               # rad/s

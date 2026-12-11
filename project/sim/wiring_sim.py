# -*- coding: utf-8 -*-
"""
자율 도킹 로봇 배선 시뮬레이션 (부품 도착 전, 계산으로 하는 검사)

실행:  python project/sim/wiring_sim.py
결과:  화면 출력 + project/sim/결과_배선시뮬레이션.txt

설계 기준: project/자율도킹로봇_프로젝트_정리.md 5장(하드웨어 설계)
- 값마다 출처를 붙였다.
    [설계]  설계 상세본 / 판매처 사양
    [DS]    부품 데이터시트 값 (기억 기준이라 실물 데이터시트로 재확인 필요)
    [가정]  확인하지 못한 값. 결과가 이 값에 따라 달라지면 그렇다고 적는다.
- 이것은 SPICE 같은 회로 시뮬레이터가 아니라 옴의 법칙, 전력 계산,
  DC 모터 방정식을 수치로 푼 것이다. 실물 측정을 대신하지 않는다.
"""
import io
import sys

OUT = io.StringIO()


def say(s=""):
    print(s)
    OUT.write(s + "\n")


RESULTS = []  # (구역, 항목, 상태, 설명)


def check(group, name, status, detail):
    RESULTS.append((group, name, status, detail))
    mark = {"PASS": "통과", "WARN": "주의", "FAIL": "문제"}[status]
    say(f"  [{mark}] {name}")
    for line in detail.split("\n"):
        say(f"         {line}")


ASSUMPTIONS = []


def assume(text):
    ASSUMPTIONS.append(text)


# ---------------------------------------------------------------------------
# 1. 부품 값
# ---------------------------------------------------------------------------
# 배터리 [설계]
BAT_CELLS = 3
BAT_AH = 2.5
BAT_BMS_CONT_A = 8.0
BAT_BMS_SHORT_A = 15.0
BAT_V_MIN, BAT_V_MAX = 9.0, 12.6
BAT_RINT = 0.15  # [가정] 셀 3개 + BMS + 배선 내부저항
assume("배터리팩 내부저항 0.15Ω (셀 3개 + BMS + 배선)")
# 리튬이온 셀 개방전압 곡선 [가정: 일반 NMC 18650 곡선]
OCV = [(1.00, 4.20), (0.90, 4.08), (0.80, 3.98), (0.70, 3.90), (0.60, 3.83),
       (0.50, 3.77), (0.40, 3.72), (0.30, 3.68), (0.20, 3.62), (0.10, 3.50),
       (0.05, 3.35), (0.00, 3.00)]
assume("셀 전압-잔량 곡선은 일반 NMC 18650 곡선")

FUSE_A = 5.0  # [설계] 5x20 유리관. 속단/지연형은 미확인
SWITCH_NOTE = "KCD1-101A 로커 스위치의 DC 정격은 미확인 (AC 6A/250V 표기가 흔함)"

# 강압 모듈 [설계]
DFR_VIN = (8.0, 32.0)
DFR_VOUT = 5.1
DFR_IMAX = 3.0
XL_VOUT = 6.0
XL_VIN = (4.0, 40.0)  # [DS]
BUCK_EFF = 0.88  # [가정]
assume("강압 모듈 효율 88%")

# Pi 5와 USB 장치 [설계 + 가정]
PI_LOADS = {  # Pi 본체 전류(5V 기준, A)
    "유휴": 0.6,
    "SLAM+Nav2 주행": 1.4,
    "풀로드": 2.0,
}
assume("Pi 5 본체 전류: 유휴 0.6A, SLAM+Nav2 1.4A, 풀로드 2.0A (설계 상세본 3W/9~10W에서 환산, SLAM 중간값은 가정)")
LIDAR_A = 0.23  # [설계]
ESP32_A = 0.10  # [설계] Wi-Fi 끈 상태
ESP32_RADIO_PEAK_A = 0.24  # [DS] Wi-Fi 송신 순간
PI_USB_DEFAULT_A = 0.6  # [설계] PD 없는 전원일 때 USB 합계 기본값
PI_USB_FORCED_A = 1.6  # [설계] usb_max_current_enable=1
PI_V_OK = 4.9  # [설계] 13장 안전 순서 6번 기준
PI_V_LOW = 4.75  # [가정] USB 전원 하한. Pi 5 저전압 경고 임계값은 미확인
assume("Pi 5 입력 4.75V 미만을 '문제'로 봄 (USB 하한 기준, Pi 5 저전압 경고의 정확한 값은 미확인)")

# USB-A to C 케이블 0.5m 3A [설계], 선 굵기는 미확인
CABLE_LEN_M = 0.5
CABLE_CASES = {"굵은 선(20AWG)": 0.0333, "가는 선(24AWG)": 0.0842}  # Ω/m
CONNECTOR_R = 0.03  # [가정] USB-A, USB-C 접점 합계
assume("USB-A to C 케이블 전원선 굵기 20~24AWG, 커넥터 접촉저항 합계 0.03Ω")

# 모터 SFB-049 [설계] → 모델 상수 계산
M_V = 6.0
M_NOLOAD_A = 0.08
M_RATED_A = 0.39
M_STALL_A = 1.2
M_RPM = 175.0
M_GEAR = 90
R_MOTOR = M_V / M_STALL_A  # 5.0Ω (실속 = 역기전력 0)
W_NOLOAD = M_RPM * 2 * 3.14159265 / 60  # 출력축 rad/s
KE = (M_V - M_NOLOAD_A * R_MOTOR) / W_NOLOAD  # V/(rad/s), 출력축 기준
KT = KE
B_VISC = KT * M_NOLOAD_A / W_NOLOAD  # 무부하 손실을 점성 마찰로 근사
L_MOTOR = 2e-3  # [가정]
WHEEL_D = 0.065  # [가정] TT 바퀴 흔한 지름. 프레임 동봉 바퀴는 미확인
ROBOT_KG = 1.5  # [가정] 배터리, Pi, 라이다, 프레임 2층
J_WHEEL = (ROBOT_KG / 2) * (WHEEL_D / 2) ** 2 + 1e-4  # 바퀴 하나가 느끼는 관성
T_ROLL = 0.005  # [가정] 평지 구름 저항 토크 (바퀴 하나, N·m)
assume("모터 인덕턴스 2mH, 바퀴 지름 65mm, 로봇 무게 1.5kg, 구름 저항 0.005N·m")

# TB6612FNG [설계 + DS]
TB_VM_MAX = 13.5
TB_VM_ABS = 15.0
TB_I_CONT = 1.2
TB_I_PEAK = 3.2  # 피크 허용 시간(펄스 폭) 조건은 데이터시트에서 재확인 필요
TB_RON = 0.5  # [DS] 위+아래 FET 합, VM 5V 이상
TB_VIH_RATIO = 0.7  # [DS] 입력 HIGH 최소 = 0.7 × VCC
TB_PULLDOWN = True  # [DS] IN1, IN2, PWM, STBY 내부 풀다운 약 200kΩ

# ESP32 WROOM-32D [DS]
ESP_VDD = 3.3
ESP_VIH = 0.75 * ESP_VDD
ESP_VIL = 0.25 * ESP_VDD
ESP_VMAX = ESP_VDD + 0.3
ESP_PD_RANGE = (30e3, 80e3)  # [DS] 내부 풀다운 대략 범위 (보통 45kΩ)
ESP_PD_TYP = 45e3

# 엔코더 [설계], 분해능은 미확인
ENC_VCC_RANGE = (3.3, 5.0)
ENC_PPR_CASES = [3, 7, 11, 13]  # [가정] 모터축 한 바퀴 펄스 수 후보
assume("엔코더 분해능은 모터축 3/7/11/13 펄스 후보로 계산 (실제 값은 받아서 측정)")

# ---------------------------------------------------------------------------
# 2. 배선 정의 (설계 상세본 5-2, 5-3, 5-6)
# ---------------------------------------------------------------------------
PINMAP = {
    "PWMA": 27, "AIN1": 26, "AIN2": 25,
    "PWMB": 14, "BIN1": 13, "BIN2": 33,
    "STBY": 32,
    "ENC_L_A": 16, "ENC_L_B": 17,
    "ENC_R_A": 18, "ENC_R_B": 19,
    "SDA": 21, "SCL": 22,
    "DOCK": None,  # 미정
}
OUTPUT_SIGNALS = {"PWMA", "AIN1", "AIN2", "PWMB", "BIN1", "BIN2", "STBY"}
PULLUP_INPUTS = {"ENC_L_A", "ENC_L_B", "ENC_R_A", "ENC_R_B"}
SHIELD_V = 3.3  # 터미널 쉴드 V 점퍼

# DevKitC 38핀에 나와 있는 GPIO
ESP_EXPOSED = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18,
               19, 21, 22, 23, 25, 26, 27, 32, 33, 34, 35, 36, 39}
ESP_FLASH = {6, 7, 8, 9, 10, 11}
ESP_INPUT_ONLY = {34, 35, 36, 39}
ESP_STRAPPING = {0, 2, 5, 12, 15}
ESP_UART0 = {1, 3}  # USB 시리얼(CP2102) = micro-ROS 통로
ESP_BOOT_PWM = {5, 14, 15}  # 부팅 중 신호가 흔들리는 핀 [DS]


def ocv_cell(soc):
    for (s1, v1), (s2, v2) in zip(OCV, OCV[1:]):
        if s2 <= soc <= s1:
            return v2 + (v1 - v2) * (soc - s2) / (s1 - s2)
    return OCV[-1][1] if soc < 0 else OCV[0][1]


# ---------------------------------------------------------------------------
# 시험 1. ESP32 핀 규칙
# ---------------------------------------------------------------------------
def test_pins():
    say("\n[1] ESP32 핀맵 규칙 검사 (설계 상세본 5-6)")
    used = {k: v for k, v in PINMAP.items() if v is not None}
    dup = {}
    for k, v in used.items():
        dup.setdefault(v, []).append(k)
    dups = {v: ks for v, ks in dup.items() if len(ks) > 1}
    check("핀", "같은 핀 중복 사용", "FAIL" if dups else "PASS",
          f"중복: {dups}" if dups else f"{len(used)}개 신호가 모두 다른 핀")

    bad = []
    for sig, gpio in used.items():
        if gpio not in ESP_EXPOSED:
            bad.append(f"{sig}=GPIO{gpio}: 보드에 없는 핀")
        if gpio in ESP_FLASH:
            bad.append(f"{sig}=GPIO{gpio}: 플래시 전용 핀")
        if gpio in ESP_UART0:
            bad.append(f"{sig}=GPIO{gpio}: USB 시리얼(micro-ROS) 핀")
        if gpio in ESP_INPUT_ONLY and (sig in OUTPUT_SIGNALS or sig in PULLUP_INPUTS):
            bad.append(f"{sig}=GPIO{gpio}: 입력 전용 핀이라 출력/내부 풀업 불가")
    check("핀", "쓸 수 없는 핀 (플래시, UART0, 입력 전용)", "FAIL" if bad else "PASS",
          "\n".join(bad) if bad else "해당 없음. GPIO16/17은 WROOM-32D라 사용 가능 (WROVER였다면 PSRAM 핀)")

    strap = [f"{s}=GPIO{g}" for s, g in used.items() if g in ESP_STRAPPING]
    check("핀", "부팅 모드 결정 핀(스트래핑) 사용", "WARN" if strap else "PASS",
          ", ".join(strap) if strap else "0, 2, 5, 12, 15번을 쓰지 않음")

    glitch = [f"{s}=GPIO{g}" for s, g in used.items() if g in ESP_BOOT_PWM]
    stby_safe = PINMAP["STBY"] not in ESP_BOOT_PWM and TB_PULLDOWN
    if glitch:
        check("핀", "부팅 중 흔들리는 핀이 모터 신호에 연결됨",
              "PASS" if stby_safe else "FAIL",
              f"{', '.join(glitch)}가 부팅 중 잠깐 PWM을 낼 수 있음 [DS]\n"
              f"STBY(GPIO{PINMAP['STBY']})는 흔들리지 않는 핀이고, TB6612 STBY 내부 풀다운(약 200kΩ)이\n"
              "부팅 중 STBY를 LOW로 잡아 모터가 꺼진 상태 유지 → 바퀴가 튀지 않음\n"
              "(내부 풀다운은 데이터시트 기억 기준. 실물에서 ESP32 리셋 중 바퀴가 안 도는지 확인)")

    if PINMAP["DOCK"] is None:
        free = sorted(ESP_EXPOSED - ESP_FLASH - ESP_UART0 - ESP_STRAPPING
                      - ESP_BOOT_PWM - set(used.values()))
        out_ok = [g for g in free if g not in ESP_INPUT_ONLY]
        check("핀", "도킹 접점 입력 핀 미정", "WARN",
              f"남은 안전한 핀: {free}\n"
              f"추천: GPIO23 (풀다운 가능, 부팅 영향 없음). 배터리 전압 측정을 넣는다면 GPIO34 또는 35 (ADC1, Wi-Fi와 충돌 없음)\n"
              f"출력까지 가능한 여유 핀: {out_ok}")


# ---------------------------------------------------------------------------
# 시험 2. 신호 전압 호환
# ---------------------------------------------------------------------------
def test_levels(shield_v=SHIELD_V, tb_vcc=None, label=""):
    tb_vcc = shield_v if tb_vcc is None else tb_vcc
    rows = []
    # ESP32 → TB6612
    vih_tb = TB_VIH_RATIO * tb_vcc
    rows.append(("ESP32 출력 3.3V → TB6612 입력", ESP_VDD >= vih_tb,
                 f"TB6612 VCC {tb_vcc}V일 때 HIGH 인식 최소 {vih_tb:.2f}V, ESP32 출력 {ESP_VDD}V"))
    # 엔코더 → ESP32 (엔코더 출력 최대 = 엔코더 VCC로 가정)
    rows.append(("엔코더 출력 → ESP32 입력", shield_v <= ESP_VMAX,
                 f"엔코더 VCC {shield_v}V → 신호 최대 약 {shield_v}V, ESP32 허용 최대 {ESP_VMAX:.1f}V"))
    # GY-521: 보드 위 LDO와 풀업이 있어 I2C 선은 3.3V 이하 [DS]
    rows.append(("GY-521 I2C → ESP32", True,
                 "GY-521은 보드 위 3.3V 레귤레이터와 그 출력에 걸린 풀업이 있어 I2C 선이 3.3V를 넘지 않음 [DS]"))
    return rows


def run_levels():
    say("\n[2] 신호 전압 호환 (쉴드 V 점퍼 3.3V, 설계 그대로)")
    for name, ok, why in test_levels():
        check("전압", name, "PASS" if ok else "FAIL", why)
    lo = ENC_VCC_RANGE[0]
    check("전압", "엔코더 전원 3.3V가 허용 범위 안인지",
          "WARN" if SHIELD_V <= lo + 0.05 else "PASS",
          f"엔코더 허용 {ENC_VCC_RANGE[0]}~{ENC_VCC_RANGE[1]}V인데 3.3V는 최저값과 같음.\n"
          "ESP32 3.3V 핀은 실제로 3.2~3.35V라 홀 센서가 경계에서 동작함.\n"
          "받으면 바퀴를 손으로 돌리며 A/B 신호가 0V↔3.3V로 깨끗하게 바뀌는지 멀티미터/시리얼로 확인.\n"
          "안 되면: 엔코더 VCC만 5V로 주고 신호는 분압(예: 10k/20k)해서 ESP32에 넣음")
    check("전압", "엔코더 출력 방식 (풀업 필요 여부)", "WARN",
          "오픈 컬렉터인지 풀업 내장인지 미확인. 펌웨어에서 INPUT_PULLUP을 켜 두면 둘 다 동작함\n"
          f"(엔코더 핀 {[PINMAP[k] for k in sorted(PULLUP_INPUTS)]}은 모두 내부 풀업 가능 핀)")


# ---------------------------------------------------------------------------
# 시험 3. 3.3V 레일 (ESP32 보드 레귤레이터)
# ---------------------------------------------------------------------------
def test_3v3():
    say("\n[3] ESP32 3.3V 레일 전류 예산")
    loads = {"ESP32 칩(Wi-Fi 송신 순간)": ESP32_RADIO_PEAK_A, "TB6612 VCC": 0.0022,
             "엔코더 2개": 0.03, "GY-521(MPU6050 + LED)": 0.006, "도킹 접점(1kΩ 닿았을 때)": 0.0033}
    assume("엔코더 홀 센서 2개 합계 30mA, GY-521 6mA")
    total = sum(loads.values())
    p_ldo = (5.0 - 3.3) * total
    check("3.3V", "ESP32 보드 3.3V 레귤레이터 부하", "PASS" if total < 0.5 else "WARN",
          f"합계 최대 {total * 1000:.0f}mA (Wi-Fi 끄면 약 {(total - ESP32_RADIO_PEAK_A + ESP32_A) * 1000:.0f}mA),"
          f" 레귤레이터 발열 약 {p_ldo:.2f}W.\n"
          "DevKitC 레귤레이터는 보통 1A급 LDO지만 이 보드의 부품명은 미확인. 0.5A 아래라 여유 있음")


# ---------------------------------------------------------------------------
# 시험 4. 5V 쪽 (DFR0884 → 케이블 → Pi 5 → USB 장치)
# ---------------------------------------------------------------------------
def test_5v():
    say("\n[4] Pi 5 입력 전압 (DFR0884 5.1V → USB-A to C 0.5m → Pi)")
    usb = LIDAR_A + ESP32_A + 0.04  # ESP32 보드에 달린 3.3V 장치들
    check("5V", "Pi USB 포트 전류 합계", "PASS" if usb < PI_USB_DEFAULT_A else "WARN",
          f"라이다 {LIDAR_A}A + ESP32 {ESP32_A}A + 센서들 0.04A = {usb:.2f}A.\n"
          f"기본 한도 {PI_USB_DEFAULT_A}A 안이라 usb_max_current_enable=1 없이도 됨.\n"
          "(라이다 모터가 돌기 시작하는 순간 전류는 미확인. 켜 둬도 해롭지는 않음)")
    worst = None
    for scen, pi_a in PI_LOADS.items():
        i = pi_a + usb
        lines = []
        st_all = []
        for cname, rpm in CABLE_CASES.items():
            r = rpm * CABLE_LEN_M * 2 + CONNECTOR_R
            for vout in (DFR_VOUT, 5.0):
                v = vout - i * r
                st = "PASS" if v >= PI_V_OK else ("WARN" if v >= PI_V_LOW else "FAIL")
                st_all.append(st)
                lines.append(f"{cname}, 모듈 출력 {vout}V → Pi {v:.2f}V ({ {'PASS': '통과', 'WARN': '주의', 'FAIL': '문제'}[st] })")
        st = "FAIL" if "FAIL" in st_all else ("WARN" if "WARN" in st_all else "PASS")
        if st == "FAIL" and all(s == "FAIL" for s in st_all):
            pass
        check("5V", f"{scen}: 전류 {i:.2f}A (DFR0884 한도 {DFR_IMAX}A, 여유 {(DFR_IMAX - i) / DFR_IMAX * 100:.0f}%)",
              st, "\n".join(lines))
        worst = st
    say("         → 모듈 출력이 5.1V로 정확해도 케이블 저항만으로 0.1~0.3V가 떨어짐.")
    say("           실물에서 Pi 쪽 전압을 확인하는 명령: vcgencmd pmic_read_adc EXT5V_V, vcgencmd get_throttled")
    return worst


# ---------------------------------------------------------------------------
# 시험 5. 배터리 쪽 전류 (퓨즈, BMS, 강압 모듈 입력)
# ---------------------------------------------------------------------------
def battery_current(p5_w, p6_w, ocv):
    """부하 전력과 개방전압으로 배터리 전류와 단자전압을 구함 (내부저항 반영)"""
    p_in = p5_w / BUCK_EFF + p6_w / BUCK_EFF
    # V = ocv - I R,  I = P / V  →  I^2 R - ocv I + P = 0
    disc = ocv * ocv - 4 * BAT_RINT * p_in
    if disc < 0:
        return None, None
    i = (ocv - disc ** 0.5) / (2 * BAT_RINT)
    return i, ocv - i * BAT_RINT


def test_battery():
    say("\n[5] 배터리 쪽 전류 (스위치 → 퓨즈 5A → 강압 모듈 2개)")
    usb = LIDAR_A + ESP32_A + 0.04
    scen = {
        "대기 (Pi 유휴, 모터 정지)": (PI_LOADS["유휴"] + usb, 0.0),
        "주행 (SLAM+Nav2, 모터 정격)": (PI_LOADS["SLAM+Nav2 주행"] + usb, 2 * M_RATED_A),
        "최악 지속 (Pi 풀로드, 모터 2개 실속)": (PI_LOADS["풀로드"] + usb, 2 * M_STALL_A),
        "최악 순간 (Pi 풀로드, 모터 2개 동시 역회전)": (PI_LOADS["풀로드"] + usb, 2 * 2.1),
    }
    for name, (i5, i6) in scen.items():
        lines = []
        stat = "PASS"
        for ocv in (BAT_V_MAX, 10.8, BAT_V_MIN + 0.3):
            i, vt = battery_current(DFR_VOUT * i5, XL_VOUT * i6, ocv)
            s = "PASS"
            if i > FUSE_A:
                s = "FAIL" if "순간" not in name else "WARN"
            elif i > 0.75 * FUSE_A and "순간" not in name:
                s = "WARN"
            if vt < DFR_VIN[0]:
                s = "FAIL"
            if s == "FAIL" or (s == "WARN" and stat == "PASS"):
                stat = s
            lines.append(f"배터리 {ocv:.1f}V → 전류 {i:.2f}A, 단자전압 {vt:.2f}V")
        check("배터리", f"{name}", stat,
              "\n".join(lines) + f"\n기준: 퓨즈 {FUSE_A}A (계속 흐르는 전류는 75% 이하 권장), BMS 연속 {BAT_BMS_CONT_A}A,"
              f" DFR0884 입력 최소 {DFR_VIN[0]}V")
    check("배터리", "로커 스위치 전류 정격", "WARN",
          SWITCH_NOTE + ".\n최악 지속 전류 약 4A가 DC에서 견디는지 상품 정보 확인 필요")
    check("배터리", "강압 모듈 입력 범위", "PASS",
          f"배터리 {BAT_V_MIN}~{BAT_V_MAX}V가 DFR0884 {DFR_VIN[0]}~{DFR_VIN[1]}V, XL4016 {XL_VIN[0]}~{XL_VIN[1]}V 안.\n"
          "단, 방전 끝(9V)에서 큰 부하가 걸리면 DFR0884 입력 여유가 0.5V 남짓 (위 '최악 지속' 참고)")


# ---------------------------------------------------------------------------
# 시험 6. 모터 시동과 역회전 (시간 영역 시뮬레이션)
# ---------------------------------------------------------------------------
def motor_sim(v_cmd, t_end=0.6, dt=1e-5, w0=0.0, i0=0.0, vm=XL_VOUT):
    """v_cmd(t) → -1..1 PWM 비율. TB6612 + DC 모터 + 바퀴 관성."""
    r = R_MOTOR + TB_RON
    i, w = i0, w0
    peak = 0.0
    over = 0.0
    t = 0.0
    while t < t_end:
        v = vm * v_cmd(t)
        di = (v - r * i - KE * w) / L_MOTOR
        tl = T_ROLL if w > 0 else (-T_ROLL if w < 0 else 0.0)
        dw = (KT * i - B_VISC * w - tl) / J_WHEEL
        i += di * dt
        w += dw * dt
        peak = max(peak, abs(i))
        if abs(i) > TB_I_CONT:
            over += dt
        t += dt
    return peak, over, i, w


def test_motor():
    say("\n[6] 모터 전류 시뮬레이션 (DC 모터 방정식, 6.0V, TB6612 한 채널)")
    say(f"     모델 상수: 저항 {R_MOTOR:.1f}Ω + TB6612 {TB_RON}Ω, 역기전력 상수 {KE:.3f}V/(rad/s),"
        f" 바퀴 관성 {J_WHEEL * 1e4:.2f}e-4 kg·m²")
    # 정상 상태 속도 구하기
    _, _, i_ss, w_ss = motor_sim(lambda t: 1.0, t_end=1.0)
    v_ss = w_ss * WHEEL_D / 2
    say(f"     정속(100%): 전류 {i_ss:.2f}A, 바퀴 {w_ss * 60 / 6.2832:.0f}rpm, 로봇 속도 약 {v_ss:.2f}m/s")

    peak, over, _, _ = motor_sim(lambda t: 1.0)
    check("모터", "정지 → 100% 출발", "PASS" if peak <= TB_I_PEAK else "FAIL",
          f"최대 {peak:.2f}A, 연속 한도 {TB_I_CONT}A를 넘은 시간 {over * 1000:.0f}ms (피크 한도 {TB_I_PEAK}A)")

    peak, over, _, _ = motor_sim(lambda t: -1.0, w0=w_ss, i0=i_ss)
    check("모터", "100% 전진 중 바로 -100% 후진 (급역회전)",
          "WARN" if peak <= TB_I_PEAK else "FAIL",
          f"최대 {peak:.2f}A (실속 전류 {M_STALL_A}A의 약 {peak / M_STALL_A:.1f}배), 1.2A 초과 {over * 1000:.0f}ms.\n"
          "역기전력과 전원 전압이 더해져서 생김. 피크 한도 3.2A 안이지만 PID가 방향을 자주 뒤집으면 TB6612가 뜨거워짐.\n"
          "피크를 얼마나 오래 버티는지(펄스 폭 조건)는 데이터시트에서 재확인 필요")

    def ramp(t, T=0.2):
        return 1.0 - 2.0 * min(t / T, 1.0)
    peak_r, over_r, _, _ = motor_sim(ramp, w0=w_ss, i0=i_ss)
    check("모터", "같은 역회전을 0.2초 램프로 (펌웨어에서 출력 변화 제한)",
          "PASS" if peak_r <= TB_I_CONT else "WARN",
          f"최대 {peak_r:.2f}A, 1.2A 초과 {over_r * 1000:.0f}ms → 펌웨어에 '출력 변화율 제한'을 넣으면 해결")

    i_two = 2 * max(peak, M_STALL_A)
    check("모터", "XL4016 출력 (모터 2개 동시 역회전)", "PASS" if i_two < 5.0 else "WARN",
          f"순간 약 {i_two:.1f}A. XL4016 모듈은 보통 5A(방열판 없이)급이지만 이 상품의 정격은 미확인")

    # 저속 해상도: 도킹 0.05~0.1m/s에서 PID 한 주기(10ms)에 몇 카운트?
    lines = []
    worst = "PASS"
    circ = 3.14159265 * WHEEL_D
    for ppr in ENC_PPR_CASES:
        cpr = ppr * M_GEAR * 4
        c_tick = cpr / circ * 0.05 * 0.01
        if c_tick < 10:
            worst = "WARN"  # 분해능이 미확인이라 '문제'로 단정하지 않음
        lines.append(f"모터축 {ppr}펄스 → 바퀴 1바퀴 {cpr}카운트(4체배), 0.05m/s에서 10ms당 {c_tick:.1f}카운트")
    check("모터", "도킹 저속(0.05m/s)에서 엔코더 속도 해상도 (분해능 미확인)", worst,
          "\n".join(lines) + "\n10ms당 10카운트 미만이면 속도 값이 계단처럼 튐 → 20~50ms 이동평균이나 펄스 간격 측정으로 보완.\n"
          "분해능이 3펄스처럼 낮으면 10ms 단위 속도 측정은 사실상 안 됨 (받아서 측정 후 판단)")

    # 인터럽트 부하
    lines = []
    for ppr in ENC_PPR_CASES:
        cps = ppr * M_GEAR * 4 * (M_RPM / 60) * 2
        lines.append(f"모터축 {ppr}펄스 → 최고 속도에서 바퀴 2개 합계 초당 {cps:,.0f}번 인터럽트")
    check("모터", "엔코더 인터럽트 부하", "WARN",
          "\n".join(lines) + "\n초당 2만 번을 넘으면 micro-ROS, PID와 CPU를 다툼 → ESP32 하드웨어 카운터(PCNT) 사용 권장")


# ---------------------------------------------------------------------------
# 시험 7. 도킹 접점 회로 (설계 상세본 5-9)
# ---------------------------------------------------------------------------
def test_dock():
    say("\n[7] 도킹 접점: 3.3V → 직렬 저항 → [접점 A]~충전대 판~[접점 B] → ESP32 입력 + 풀다운")
    say(f"     ESP32가 HIGH로 확실히 읽는 최소 {ESP_VIH:.2f}V, LOW 최대 {ESP_VIL:.2f}V")
    r_contact = 2.0  # [가정] 동테이프 두 번 닿는 저항 + 충전대 전선
    assume("동테이프 접점 + 충전대 전선 저항 2Ω (눌림이 약하면 더 커짐)")
    combos = [("1kΩ", 1e3, "내부 풀다운", ESP_PD_RANGE),
              ("1kΩ", 1e3, "외부 10kΩ", (10e3, 10e3)),
              ("10kΩ", 10e3, "내부 풀다운", ESP_PD_RANGE),
              ("10kΩ", 10e3, "외부 10kΩ", (10e3, 10e3))]
    for rs_name, rs, pd_name, (pd_lo, pd_hi) in combos:
        # 외부 풀다운이면 내부는 끈다고 봄. 최악 = 풀다운이 가장 작을 때
        v_lo = ESP_VDD * pd_lo / (pd_lo + rs + r_contact)
        v_hi = ESP_VDD * pd_hi / (pd_hi + rs + r_contact)
        i_short = ESP_VDD / rs * 1000
        if v_lo >= ESP_VIH + 0.2:
            st = "PASS"
        elif v_lo >= ESP_VIH:
            st = "WARN"
        else:
            st = "FAIL"
        extra = ""
        if pd_name == "내부 풀다운":
            extra = "\n접점선이 길고 모터 PWM 옆을 지나면 약한 내부 풀다운(30~80kΩ)은 잡음에 흔들릴 수 있음"
        check("도킹", f"직렬 {rs_name} + {pd_name}", st,
              f"닿았을 때 입력 {v_lo:.2f}~{v_hi:.2f}V, 합선 시 전류 {i_short:.1f}mA{extra}")
    say("     → 추천: 직렬 1kΩ + 외부 10kΩ 풀다운. 10kΩ끼리 조합은 1.65V라 HIGH로 못 읽음")


# ---------------------------------------------------------------------------
# 시험 8. 고장 주입 (배선 실수를 일부러 넣어 봄)
# ---------------------------------------------------------------------------
def test_faults():
    say("\n[8] 고장 주입: 실수했을 때 무슨 일이 생기는지")
    # F1 쉴드 V 점퍼 5V
    rows = test_levels(shield_v=5.0)
    msgs = [f"{n}: {'정상' if ok else '실패'} ({w})" for n, ok, w in rows[:2]]
    check("고장", "쉴드 V 점퍼를 5V로 둠", "FAIL",
          "\n".join(msgs) + "\n→ 엔코더 신호 5V가 ESP32에 들어가 손상 위험.\n"
          "→ TB6612 VCC도 5V가 되면 ESP32 3.3V 신호를 HIGH로 못 읽어 모터가 안 돎(손상은 아님)")
    # F2 GND 미연결
    check("고장", "TB6612·엔코더 GND와 ESP32 GND를 안 이음", "FAIL",
          "신호 기준점이 없어 입력이 떠다님 → 모터가 제멋대로 돌거나 엔코더 값이 튐.\n"
          "TB6612 GND가 모터 전원(XL4016) 쪽 GND와만 이어져도 같은 증상. 모든 GND를 한 점에서 묶기")
    # F3 XL4016 조절 안 함
    v_unadj = BAT_V_MAX - 0.5
    i_st = v_unadj / (R_MOTOR + TB_RON)
    check("고장", f"XL4016을 6V로 안 맞추고 연결 (출력이 약 {v_unadj:.1f}V라고 가정)",
          "WARN",
          f"TB6612 VM {v_unadj:.1f}V < 한도 {TB_VM_MAX}V, 모터 허용 5~13V라 바로 타지는 않음.\n"
          f"하지만 실속·급역회전 전류가 {i_st:.1f}A~{2 * i_st:.1f}A로 TB6612 연속 한도 {TB_I_CONT}A를 크게 넘음 → 과열 차단.\n"
          "출고 때 XL4016 출력 설정값은 미확인 → 연결 전 멀티미터 확인(안전 순서 2번) 유지")
    # F4 배터리 역접속
    check("고장", "배터리 +/−를 반대로 연결", "FAIL",
          "DFR0884는 역접속 보호가 있음 [설계]. XL4016 모듈은 역접속 보호가 없는 것으로 알려짐(미확인) → 손상.\n"
          "퓨즈는 역전압을 막지 못함. 배터리 선은 빨강/검정 187 전선 색을 끝까지 지키기")
    # F5 USB 뽑기 = 전원 상실
    check("고장", "Pi-ESP32 USB를 주행 중 뽑음", "WARN",
          "ESP32 전원이 이 USB에서 오므로 ESP32가 꺼짐 → TB6612 입력이 내부 풀다운으로 LOW → 모터 정지 (안전).\n"
          "그런데 이건 '전원이 끊긴 것'이라 펌웨어 워치독을 시험한 것이 아님.\n"
          "2주차 완료 기준 'USB를 뽑으면 0.2초 안에 정지'는 워치독 검증이 못 됨 →\n"
          "Pi에서 micro-ROS 에이전트를 끄거나 cmd_vel 발행을 멈춰서 0.2초 안에 서는지로 시험해야 함")
    # F6 DC 암잭이 퓨즈 앞에 있음
    check("고장", "충전용 DC 암잭이 퓨즈·스위치보다 배터리 쪽에 있음 (설계 5-3)", "WARN",
          "암잭 단자는 스위치를 꺼도 항상 배터리 전압이고 퓨즈 보호도 없음.\n"
          f"금속이 닿아 합선되면 BMS 단락 차단(약 {BAT_BMS_SHORT_A:.0f}A)에만 의존.\n"
          "개선: 배터리 + → 퓨즈 → (암잭 | 스위치) 순서로 퓨즈를 맨 앞으로. 충전 1.5A는 5A 퓨즈를 지나도 문제없음")
    # F7 충전기 극성
    check("고장", "충전기 플러그 극성이 반대", "FAIL",
          "배터리에 거꾸로 전압이 걸림. 판매처가 극성을 답하지 않음 → 첫 충전 전 멀티미터 확인(안전 순서 1번) 필수")


# ---------------------------------------------------------------------------
# 시험 9. 배터리 사용 시간 (방전 시뮬레이션)
# ---------------------------------------------------------------------------
def test_runtime():
    say("\n[9] 배터리 사용 시간 (도킹 실험을 계속 반복한다고 가정)")
    trial_s = 90.0  # [가정] 시도 1번: 출발점 복귀 + Nav2 접근 + 마지막 1m
    drive_ratio = 0.6
    motor_a = 0.3  # [가정] 주행 중 모터 하나 평균 전류
    assume("실험 1회 90초, 그중 60% 주행, 주행 중 모터 하나 평균 0.3A, Pi는 SLAM+Nav2 부하")
    usb = LIDAR_A + ESP32_A + 0.04
    i5 = PI_LOADS["SLAM+Nav2 주행"] + usb
    soc = 1.0
    t = 0.0
    dt = 1.0
    t_shutdown = None
    while True:
        driving = (t % trial_s) < trial_s * drive_ratio
        i6 = 2 * motor_a if driving else 0.0
        ocv = BAT_CELLS * ocv_cell(soc)
        i, vt = battery_current(DFR_VOUT * i5, XL_VOUT * i6, ocv)
        if i is None or vt < BAT_V_MIN or soc <= 0:
            break
        if t_shutdown is None and vt < 3.4 * BAT_CELLS:
            t_shutdown = t
        soc -= i * dt / 3600 / BAT_AH
        t += dt
    h = t / 3600
    hs = (t_shutdown or t) / 3600
    check("시간", "한 번 충전으로 쓰는 시간", "PASS" if hs >= 1.0 else "WARN",
          f"BMS가 끊을 때까지 약 {h:.1f}시간 (실험 약 {t / trial_s:.0f}회).\n"
          f"안전하게 끄는 기준(셀당 3.4V, 10.2V)까지 약 {hs:.1f}시간 (약 {hs * 3600 / trial_s:.0f}회).\n"
          f"조건당 30회 × 방식 3개 × 조건 2개 = 180회 → 충전 약 {180 / (hs * 3600 / trial_s):.1f}번 필요.\n"
          f"충전 시간은 2.5Ah ÷ 1.5A ≈ 1.7시간 + 마무리 충전 (약 2시간)")
    check("시간", "배터리가 다 되면 Pi가 갑자기 꺼짐", "WARN",
          "지금 설계에는 배터리 전압을 재는 선이 없음. BMS가 끊으면 빌린 Pi가 종료 절차 없이 꺼져 SD 카드가 깨질 수 있음.\n"
          "제안: 배터리 → 저항 분압 → ESP32 GPIO34(ADC1). 예: 40kΩ(10kΩ 4개 직렬) + 10kΩ → 12.6V가 2.52V. (초기 제안, 최종 저항은 시험 [10])\n"
          "10.2V 아래로 내려가면 Pi에 알려 정상 종료. 키트의 10kΩ 개수는 미확인")


# ---------------------------------------------------------------------------
# 시험 10. 최종 전원 배선안 (2026-12-09 확정안) 검사
# ---------------------------------------------------------------------------
# 확정안 (설계 상세본 5-3):
#   배터리 + ─[L0]─ 퓨즈 5A ─[L1]─┬─ DC 암잭 +  (충전구)
#                                 └─ 로커 스위치 ─[L2]─┬─ DFR0884 IN+  → USB-C → Pi 5 → (라이다, ESP32)
#                                                      ├─ XL4016 IN+   → OUT 6.0V → TB6612 VM
#                                                      └─ 분압 30kΩ/4kΩ → ESP32 GPIO34 (배터리 전압, 12/12 변경)
#   배터리 − ─[L3]─ DC 암잭 −, DFR0884 IN−, XL4016 IN−
#   TB6612 GND ─ 굵고 짧은 선 ─ XL4016 OUT− (모터 전류 귀환)
#   TB6612 GND ─ 점퍼 1가닥 ─ ESP32 GND (신호 기준만)
# 12/12 변경: 키트의 10kΩ이 5개뿐(1kΩ 5개)이라 원래안(10kΩ×5 + 10kΩ, 1/6) 대신
# 10kΩ×3(위) + 1kΩ×4(아래). 접점용 10kΩ 1개·1kΩ 1개를 빼고 남는 것으로 만듦.
DIV_TOP_N = 3
DIV_BOT_N = 4
DIV_TOP_R = 10e3             # 윗저항 한 개 (10kΩ)
DIV_BOT_R = 1e3              # 아래저항 한 개 (1kΩ)
DIV_TOP = DIV_TOP_R * DIV_TOP_N   # 10kΩ × 3 직렬
DIV_BOT = DIV_BOT_R * DIV_BOT_N   # 1kΩ × 4 직렬
ADC_LINEAR_MAX = 2.45  # [DS] ESP32 ADC 11dB 감쇠에서 선형 구간 상한 (대략)
SHUTDOWN_V = 3.4 * BAT_CELLS  # 10.2V: Pi 정상 종료 기준


def test_final_power():
    say("\n[10] 최종 전원 배선안 검사 (12/9 확정: 퓨즈 맨 앞, 배터리 전압 측정 추가)")

    # (1) 퓨즈 위치
    check("최종", "퓨즈를 배터리 바로 뒤에 둠 (스위치·충전구보다 앞)", "PASS",
          "충전구(DC 암잭) 단자 합선, 스위치 앞 배선 합선까지 퓨즈가 막음.\n"
          f"BMS는 연속 {BAT_BMS_CONT_A:.0f}A까지 허용하므로, 5~{BAT_BMS_CONT_A:.0f}A 과부하(선이 뜨거워지는 구간)는 퓨즈만 막을 수 있음.\n"
          "충전 전류 1.5A도 퓨즈를 지나지만 5A보다 훨씬 작아 문제없음")

    # (2) 켤 때 돌입 전류: 강압 모듈 입력 커패시터가 한꺼번에 충전됨
    c_in = 220e-6 + 100e-6  # [가정] XL4016 입력 220µF + DFR0884 입력 100µF
    r_loop = BAT_RINT + 0.05  # 배터리 내부저항 + 배선·퓨즈·스위치
    assume("강압 모듈 입력 커패시터 합계 320µF, 켤 때 경로 저항 0.2Ω")
    i_peak = BAT_V_MAX / r_loop
    tau = r_loop * c_in
    i2t = BAT_V_MAX ** 2 * c_in / (2 * r_loop)
    fuse_i2t_min = 5.0  # [가정] 5x20 5A 속단 퓨즈의 녹는 I²t 대략 하한(A²s)
    assume("5A 유리관 퓨즈가 녹는 데 필요한 I²t는 5A²s 이상 (속단형 기준 대략값, 이 상품은 미확인)")
    check("최종", "스위치를 켤 때 돌입 전류로 퓨즈가 끊어지는지",
          "PASS" if i2t < fuse_i2t_min / 10 else "WARN",
          f"순간 최대 약 {i_peak:.0f}A지만 {tau * 1e6:.0f}µs 만에 줄어듦. 퓨즈에 들어가는 에너지 I²t ≈ {i2t:.2f}A²s\n"
          f"→ 퓨즈가 녹는 데 필요한 양(≥{fuse_i2t_min}A²s)의 수십 분의 1이라 퓨즈는 안 끊어짐.\n"
          "단, BMS 단락 보호가 이 순간 전류에 반응할 수는 있음(미확인). 켜자마자 전원이 다시 꺼지면 이것이 원인 → 알려 주면 대책을 다시 계산")

    # (3) 배터리 전압 측정 분압
    ratio = DIV_BOT / (DIV_TOP + DIV_BOT)
    rows = []
    for v in (BAT_V_MAX, 11.1, SHUTDOWN_V, BAT_V_MIN):
        rows.append(f"배터리 {v:.1f}V → GPIO34 {v * ratio:.2f}V")
    i_div = BAT_V_MAX / (DIV_TOP + DIV_BOT) * 1000
    days = BAT_AH * 1000 / i_div / 24
    st = "PASS" if BAT_V_MAX * ratio <= ADC_LINEAR_MAX else "WARN"
    check("최종", f"배터리 전압 분압 ({DIV_TOP_R / 1e3:.0f}kΩ {DIV_TOP_N}개 직렬 + {DIV_BOT_R / 1e3:.0f}kΩ {DIV_BOT_N}개 직렬, 1/{1 / ratio:.1f})", st,
          "\n".join(rows) + f"\n최대 {BAT_V_MAX * ratio:.2f}V로 ESP32 ADC가 정확한 구간(약 {ADC_LINEAR_MAX}V 이하) 안.\n"
          f"분압 저항으로 새는 전류 {i_div:.2f}mA (스위치 뒤에 달아서 꺼 두면 0, 켜 둬도 배터리를 비우려면 약 {days:.0f}일).\n"
          "키트 저항 오차(±5%)와 ESP32 ADC 오차 때문에 그대로 읽으면 배터리 기준 ±0.5V 가까이 틀릴 수 있음\n"
          "→ 멀티미터로 배터리를 잰 값 2개(완충 직후, 10.5V 근처)로 보정하고, 16번 이상 평균해서 씀")
    # 첫 번째 저항이 합선(0Ω)되는 고장
    check("고장", "분압 윗저항이 합선되면", "WARN",
          f"윗저항이 모두 합선되면 GPIO34에 배터리 {BAT_V_MAX}V가 직접 걸려 ESP32가 망가짐. 윗저항 {DIV_TOP_N}개를 직렬로 쓰면 1개가 합선돼도 "
          f"{BAT_V_MAX * DIV_BOT / (DIV_TOP * (DIV_TOP_N - 1) / DIV_TOP_N + DIV_BOT):.2f}V라 안전.\n"
          f"(10kΩ 2개 + 1kΩ 4개도 1/6이지만 1개가 합선되면 {BAT_V_MAX * DIV_BOT / (DIV_TOP_R + DIV_BOT):.2f}V라 위험 → 쓰지 않음)\n"
          f"윗저항 2개 이상이 동시에 합선되는 경우({BAT_V_MAX * DIV_BOT / (DIV_TOP_R * (DIV_TOP_N - 2) + DIV_BOT):.2f}V 이상)는 다루지 않음.\n"
          f"아래저항({DIV_BOT_R / 1e3:.0f}kΩ {DIV_BOT_N}개) 중 하나가 끊어지면 GPIO34가 윗저항 {DIV_TOP / 1e3:.0f}kΩ을 거쳐 배터리에 이어짐 → "
          f"ESP32 보호 다이오드로 약 {(BAT_V_MAX - 3.6) / DIV_TOP * 1000:.1f}mA가 흐름(ESP32가 견디는지는 미확인).\n"
          "저항 다리끼리 닿지 않게 수축튜브를 씌우고, 연결 전에 GPIO34 쪽 전압을 멀티미터로 먼저 잼")

    # (4) 부하가 걸렸을 때 측정 지점 전압이 내려가는 양 → 종료 판단 기준
    i_typ = 1.5  # 주행 중 배터리 전류 대략 (시험 5)
    r_path = 0.02 + 0.02 + 0.03  # [가정] 퓨즈 + 스위치 + 배선
    assume("퓨즈 0.02Ω, 스위치 0.02Ω, 배터리~L2 배선 0.03Ω")
    dv = i_typ * (r_path + BAT_RINT)
    check("최종", "주행 중에는 재는 전압이 실제 남은 양보다 낮게 나옴", "WARN",
          f"주행 중(약 {i_typ}A) 배터리 내부저항과 퓨즈·스위치·배선 때문에 약 {dv:.2f}V 낮게 읽힘.\n"
          f"→ 종료 기준: 5초 평균이 {SHUTDOWN_V:.1f}V 아래로 10초 넘게 유지되면 Pi 종료. 순간 떨어짐(모터 출발)에는 반응하지 않게 함")

    # (5) GND 고리: 모터 전류 일부가 USB GND로 돌아오는 양
    r_a = 0.0066 * 2 * 0.2 + 0.01  # [가정] TB6612 GND→XL4016 OUT−, 20AWG 20cm + 접점
    r_b = (0.213 * 0.2 + 0.04) + 0.02 + (0.213 * 0.3 + 0.03) + 0.01 + (0.084 * 0.5 + 0.015) + 0.02
    assume("모터 귀환선 20AWG 20cm, 신호 GND 점퍼 28AWG 20cm, 마이크로 USB GND 28AWG 0.3m, USB-C GND 24AWG 0.5m")
    i_motor_peak = 2 * 2.03  # 시험 6의 급역회전 2개 동시
    share = r_a / (r_a + r_b)
    i_b = i_motor_peak * share
    check("최종", "GND 고리 (모터 전류 일부가 Pi·ESP32 USB GND로 돌아옴)",
          "PASS" if i_b * 0.1 < 0.1 else "WARN",
          f"모터 귀환선 {r_a * 1000:.0f}mΩ, USB 쪽 우회 경로 {r_b * 1000:.0f}mΩ → 모터 전류의 약 {share * 100:.0f}%가 USB 쪽으로 감.\n"
          f"급역회전 최대 {i_motor_peak:.1f}A일 때 USB GND로 약 {i_b * 1000:.0f}mA, ESP32와 Pi 사이 GND 흔들림 약 {i_b * 0.1 * 1000:.0f}mV.\n"
          "신호 판단 여유(약 0.8V)보다 훨씬 작아 괜찮음. 조건: TB6612 GND → XL4016 OUT−를 굵고 짧게 직접 연결하고,\n"
          "ESP32 GND 점퍼는 신호 기준용 1가닥만. 모터 전류가 점퍼로만 돌아가게 만들면(굵은 선 누락) 이 값이 수십 배가 됨")

    # (6) 선 굵기
    i_max = 3.43  # 시험 5 최악 지속
    d20 = i_max * 0.0333 * 1.0
    d22 = i_max * 0.053 * 1.0
    check("최종", "배터리 쪽 전원선 굵기 (187 리드선 굵기는 미확인)", "PASS" if d22 < 0.3 else "WARN",
          f"최악 지속 {i_max}A, 왕복 1m 기준 전압 강하: 20AWG {d20:.2f}V, 22AWG {d22:.2f}V.\n"
          "22AWG보다 가늘지만 않으면 됨. 배터리 자체 선(지름 3mm 실리콘선)은 충분히 굵음.\n"
          "187 리드선 피복을 벗겨 보고 심선이 아주 가늘면(점퍼선 수준) 전원선으로 쓰지 말 것")

    # (7) 켜는 순서
    check("최종", "켜는 순서 (스위치 → Pi 부팅 → ESP32 → 모터 가능)", "PASS",
          "스위치를 켜면 XL4016이 TB6612 VM에 6V를 주지만, ESP32가 아직 꺼져 있어 TB6612 VCC가 없고 STBY도 LOW → 모터 안 돎.\n"
          "ESP32는 Pi가 USB 전원을 줄 때 켜짐. 펌웨어가 준비될 때까지 STBY를 LOW로 둠.\n"
          "(TB6612에 VM만 있고 VCC가 없는 상태가 괜찮은지는 데이터시트로 재확인 필요, 미확인)")


# ---------------------------------------------------------------------------
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    say("=" * 72)
    say(" 자율 도킹 로봇 배선 시뮬레이션 (계산 검사, 부품 도착 전)")
    say("=" * 72)
    test_pins()
    run_levels()
    test_3v3()
    test_5v()
    test_battery()
    test_motor()
    test_dock()
    test_faults()
    test_runtime()
    test_final_power()

    say("\n" + "=" * 72)
    n = {s: sum(1 for r in RESULTS if r[2] == s) for s in ("PASS", "WARN", "FAIL")}
    say(f" 결과: 통과 {n['PASS']} / 주의 {n['WARN']} / 문제 {n['FAIL']}  (고장 주입의 '문제'는 일부러 넣은 실수)")
    design_fail = [r for r in RESULTS if r[2] == "FAIL" and r[0] != "고장"]
    say(f" 설계 그대로인데 '문제'인 항목: {len(design_fail)}개")
    for r in design_fail:
        say(f"   - [{r[0]}] {r[1]}")
    say("\n 이 결과가 기대는 가정 (실물로 확인할 것):")
    for a in ASSUMPTIONS:
        say(f"   - {a}")
    say("=" * 72)

    import os
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "결과_배선시뮬레이션.txt"), "w", encoding="utf-8") as f:
        f.write(OUT.getvalue())


if __name__ == "__main__":
    main()

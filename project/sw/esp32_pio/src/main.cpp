// 자율 도킹 로봇 ESP32 펌웨어 (실행부) - PlatformIO판
// 원본: ../esp32_firmware/esp32_firmware.ino (12/9 초안). 12/10 PlatformIO + micro_ros_platformio로 옮김.
// 상태: 12/10 micro-ROS 포함 빌드 성공(WSL2 Ubuntu, Jazzy, 경고 0). 실물 업로드·시험 전.
// 대상: ESP32 DevKitC WROOM-32D (CP2102), Arduino-ESP32 코어 2.x
// 핀맵: README 5-1
//
// 12/10 결정: 상태 토픽 /esp32_status 를 넣음 (README 13장 9번 중 하나).
// 12/12 코드 리뷰 반영 (모터 연결 전 안전 수정, 자세한 내용은 ../CHANGES_1212.md):
//   - 정지 방식 (CRITICAL-1): 정지 중엔 PI를 건너뛰고 적분을 비우고, 출력을 변화율 제한(DU_MAX)대로 0까지
//     내린 뒤 두 바퀴가 0이면 STBY LOW. STBY는 달릴 때만 HIGH이고 motor 태스크만 바꿈 (시작은 LOW).
//     예전(초안)엔 정지 중에도 PI가 돌아서, 바퀴가 못 돌면(충전대 밀착, 엔코더 빠짐) 출력이 남고
//     엔코더 부호가 반대면 손으로 민 것만으로 출력이 100%까지 올라갔음(계산).
//   - 0 명령(/cmd_vel v·w ≈ 0, /motor_test (0,0))도 같은 정지 경로 (12/12 결정). 도킹 뒤 0을 보내는 동안
//     남은 적분으로 충전대를 계속 미는 것과, 다음 명령에서 옛 적분이 튀는 것을 막음.
//   - 통신 감시를 motor 태스크 안(10ms마다)으로 옮김 (13장 8번 제안). 따로 있던 watchdog 태스크는 없앰.
//   - /motor_test (HIGH-1): PI 없이 바퀴 출력을 직접 줌 (H-2 부호 확인, H-3 CPR). ±0.3으로 자름.
//   - 바퀴마다 dir(모터 방향)·enc(엔코더 부호) 상수 (HIGH-2). H-2에서 /motor_test로 정함.
//   - 폭주·엔코더 빠짐 감지 (HIGH-3): 출력이 0.6보다 큰데 그 방향으로 0.02m/s도 안 도는 게 0.5초 넘으면
//     fault → 바로 STBY LOW, ESP32 리셋 전까지 정지. 충전대에 밀착한 채 계속 밀어도 걸림(바퀴가 못 도니까)
//     → 도킹(접점) 뒤엔 Pi가 /cmd_vel을 멈추거나 0을 보내야 함.
//
// /esp32_status (std_msgs/Float32MultiArray, 10Hz) 칸 순서:
//   [0] estop (1=정지 상태)      [1] 왼쪽 출력 u (-1~1)   [2] 오른쪽 출력 u
//   [3] 왼쪽 측정 속도 (m/s)     [4] 오른쪽 측정 속도     [5] 왼쪽 적분값
//   [6] 오른쪽 적분값            [7] 배터리 전압 (V, 분압 연결 전엔 NaN)
//   [8] IMU 읽힘 (1/0)           [9] 마지막 명령(/cmd_vel 또는 /motor_test) 뒤 지난 시간 (초, 60에서 멈춤)
//   [10] Pi와 시각 맞춤 (1/0)    [11] 에이전트에 연결한 횟수 (끊겼다 다시 붙으면 늘어남)
//   [12] 왼쪽 누적 카운트 (켠 뒤부터, enc 부호 적용)   [13] 오른쪽 누적 카운트
//        (float라 약 1600만 카운트 = 약 1.3km를 넘으면 끝자리가 틀림)
//   [14] ESP32 켜진 뒤 시간 (초. 줄어들면 ESP32가 재시작된 것)
//   [15] fault (1=폭주·엔코더 빠짐 감지로 멈춤. ESP32 리셋 전까지 안 풀림)
//   [16] 마지막 재시작 이유 esp_reset_reason() (ESP-IDF 4.4 esp_system.h 값):
//        1 전원·EN 버튼·업로드(ESP32는 EN도 1)  3 소프트웨어 재시작  4 패닉(오류)  5 인터럽트 워치독
//        6 태스크 워치독(motor 태스크 1초 멈춤)  7 기타 워치독  9 전압 강하(brownout)  0 모름
//        → fault가 의도하지 않은 재시작(4·5·6·7·9)으로 풀렸는지 보려고 (12/12 리뷰)
//   ([0]은 명령이 끊긴 것만 표시. 0 명령을 받아 멈춘 동안엔 [0]=0이고 [1]·[2]·[5]·[6]이 0)
//
// QoS (12/10 리뷰 반영): /imu, /dock_contact, /battery_voltage, /esp32_status 는 best-effort.
//   받는 노드는 best-effort(SensorDataQoS)로 구독해야 연결됨. /odom 만 reliable.

#include <Arduino.h>
#include <Wire.h>
#include <cmath>
#include <string.h>
#include "driver/pcnt.h"          // 엔코더 하드웨어 카운터 (CPU 인터럽트 부하 없음)
#include "esp_task_wdt.h"         // 하드웨어(태스크) 워치독
#include "esp_log.h"              // ESP 로그 끄기 (setup)
#include "esp_system.h"           // esp_reset_reason() (상태 [16])
#ifndef NO_MICROROS                // NO_MICROROS: Windows 점검용 빌드 (platformio.ini)
#include <micro_ros_platformio.h>
#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <rclc/executor.h>
#include <rmw_microros/rmw_microros.h>
#include <geometry_msgs/msg/twist.h>
#include <geometry_msgs/msg/vector3.h>
#include <nav_msgs/msg/odometry.h>
#include <sensor_msgs/msg/imu.h>
#include <std_msgs/msg/bool.h>
#include <std_msgs/msg/float32.h>
#include <std_msgs/msg/float32_multi_array.h>
#endif

// ---------------- 핀 (README 5-1) ----------------
const int PWMA = 27, AIN1 = 26, AIN2 = 25, PWMB = 14, BIN1 = 13, BIN2 = 33, STBY = 32;
const int ENC_LA = 16, ENC_LB = 17, ENC_RA = 18, ENC_RB = 19;
const int I2C_SDA = 21, I2C_SCL = 22;
const int DOCK_IN = 23;           // 도킹 접점 (직렬 1k + 외부 10k 풀다운, README 5-4 추천안)
const int BATT_PIN = 34;          // 배터리 분압 가운데 점 (ADC1, 입력 전용)

// ---------------- 상수 ----------------
const uint32_t SERIAL_BAUD = 921600;  // micro-ROS 통로. 115200은 /odom 50Hz에 모자람(계산, README F-2)
const float WHEEL_R = 0.0331f;    // 바퀴 반지름 [m]. 자로는 32.5mm, 12/13 1m 주행(odom 100.5cm, 줄자 약 102.5cm)에 맞춰 +2%
const float TRACK = 0.1307f;      // 바퀴 간격 [m]. 자로는 125mm, 12/13 제자리 회전(odom ±355도, 라이다 +345.9/-345.5도)에 맞춤
const int   CPR = 4729;           // 바퀴 1바퀴 카운트. 12/13 실측: 손으로 10바퀴, 왼 47379 · 오른 47193 → 평균 (13펄스×4×90 = 4680과 1% 차이)
const float M_PER_COUNT = 2.0f * PI * WHEEL_R / CPR;
const float V_FULL = 0.58f;       // 100% 출력 정속 [m/s] (시뮬레이션)
const float KP = 1.2f, KI = 12.0f;// 시뮬레이션 초안 게인
const float DU_MAX = 0.05f;       // 10ms당 출력 변화 최대 5% (0.2초에 0→100%)
const float DT = 0.01f;           // motor 태스크 주기 [s]
constexpr uint32_t CMD_TIMEOUT_MS = 200;  // 통신 워치독: 명령이 0.2초 끊기면 정지 (motor 태스크가 10ms마다 확인)
// 바퀴마다 방향 부호 (12/12, 리뷰 HIGH-2). 기본 +1, +1. H-2에서 /motor_test로 정한다.
//   dir: 모터 방향만 뒤집음 (drive에서 출력 × dir)
//   enc: 엔코더 부호만 뒤집음 (카운트 × enc)
//   → 둘을 맞추면 제어 계산 전체(출력, 카운트, 속도, 오도메트리)에서 "로봇 앞 = +".
//   기본값(+1, +1) 펌웨어에서 한쪽 바퀴에 u = +0.15를 줬을 때 본 것 → 넣을 값:
//     앞으로 돎, 카운트 +  → dir = +1, enc = +1
//     앞으로 돎, 카운트 -  → dir = +1, enc = -1
//     뒤로 돎,   카운트 +  → dir = -1, enc = -1
//     뒤로 돎,   카운트 -  → dir = -1, enc = +1
//   고친 뒤 다시 돌려 보면 "앞으로 돎, 카운트 +"가 나와야 함.
constexpr int L_DIR = -1, L_ENC = +1;   // 12/13 /motor_test: +0.10에 카운트 - (손으로 앞 = + 이므로 뒤로 돎) → dir -1
constexpr int R_DIR = +1, R_ENC = -1;   // 12/13 손으로 앞으로 돌리니 줄어듦 → enc -1. /motor_test +0.15에 앞으로 돎 → dir +1
// 폭주·엔코더 빠짐 감지 (12/12, 리뷰 HIGH-3). 정한 값(계산·실측 아님)
constexpr float RUN_U = 0.6f;         // 출력 |u|가 이보다 크고
const float RUN_V = 0.02f;        // 그 출력 방향으로 잰 바퀴 속도가 이보다 작은 채로 [m/s]
const int   RUN_N = 50;           // 이 주기 수(10ms × 50 = 0.5초)를 넘기면 fault (리셋 전까지 정지)
constexpr float RAW_U_MAX = 0.5f; // /motor_test 출력 한계(12/13: 0.3으로는 두 바퀴 다 안 돌아 0.5로). RUN_U보다 작아서 폭주 감지에 안 걸림
const float ZERO_CMD = 1e-3f;     // 0 명령: /cmd_vel의 |v|·|w|(또는 /motor_test의 두 출력)가 둘 다 이보다 작으면 정지 경로로 (12/12)
// 상수를 잘못 고치면 빌드가 멈추게 (12/12 리뷰)
static_assert(RUN_U < 1.0f && RAW_U_MAX < RUN_U, "RUN_U < 1 이고 RAW_U_MAX < RUN_U 여야 함 (/motor_test가 폭주 감지에 안 걸리게)");
static_assert((L_DIR == 1 || L_DIR == -1) && (L_ENC == 1 || L_ENC == -1) &&
              (R_DIR == 1 || R_DIR == -1) && (R_ENC == 1 || R_ENC == -1), "dir·enc는 +1 또는 -1만");
static_assert(CMD_TIMEOUT_MS <= 500, "통신 감시 시간은 0.5초 이하");
const float V_CMD_MAX = V_FULL;               // 받는 명령의 최대 직진 속도 = 바퀴 100% [m/s]
const float W_CMD_MAX = 2 * V_FULL / TRACK;   // 받는 명령의 최대 회전 속도 = 제자리 회전 100% [rad/s]
const int   ODOM_ACK_TIMEOUT_MS = 20;    // /odom 발행 뒤 에이전트 확인을 기다리는 최대 시간 (기본 1000ms는 너무 김)
const int   ODOM_FAIL_MAX = 50;          // /odom 확인을 연달아 이만큼 못 받으면 연결이 끊긴 것으로 봄 (약 1초)
// ROS 2 도메인 번호 (12/12). Pi ~/.bashrc의 ROS_DOMAIN_ID(17, pi_user_setup.sh)와 같아야 토픽이 보임. 0~101
// (예전엔 0으로 접속해서 Pi에서 ROS_DOMAIN_ID=17이면 ESP32 토픽이 안 보였음)
constexpr size_t ROS_DOMAIN = 17;
static_assert(ROS_DOMAIN <= 101, "ROS_DOMAIN_ID는 0~101");
const bool  BATT_ENABLED = false; // 분압을 GPIO34에 꽂은 뒤(README 4-5) true로. 그 전엔 NaN을 보냄
const float BATT_DIV = 8.5f;      // 12/12: 10kΩ×3(위) + 1kΩ×4(아래) → 4/34 = 1/8.5 (키트 10kΩ이 5개뿐)
const float BATT_CAL = 1.0f;      // 멀티미터와 두 점 비교 후 보정 (README 4-6)
const uint8_t MPU_ADDR = 0x68;    // GY-521 (AD0 = GND)

// ---------------- 공유 상태 (태스크끼리 주고받는 값은 mux 안에서만 읽고 씀) ----------------
portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
// comm → motor
float tgt_v = 0, tgt_w = 0;       // /cmd_vel 목표 (Pi에서)
float raw_l = 0, raw_r = 0;       // /motor_test 출력 (PI 끔, H-2·H-3용)
bool raw_mode = false;            // true: /motor_test를 따름, false: /cmd_vel을 따름 (마지막에 온 쪽)
uint32_t last_cmd_ms = 0;         // /cmd_vel 또는 /motor_test를 마지막으로 받은 시각
bool estop = true;                // 시작은 정지 상태
// motor → comm (100Hz마다 복사)
struct Snapshot { float x, y, th, v, w, uL, uR, vL, vR, iL, iR; int32_t cL, cR; bool fault; };
Snapshot snap = {};
// imu → comm
struct ImuData { bool ok; float gz, ax, ay, az; };
ImuData imu = {};
// comm 태스크 안에서만 씀
float batt_v = NAN;

// motor 태스크 안에서만 씀. count: 켠 뒤 누적 카운트(enc 적용), slow: 폭주 감지 조건이 이어진 주기 수
struct Wheel { pcnt_unit_t unit; int pwm, in1, in2, ch, dir, enc; float integ, u, v; int32_t count; int slow; };
Wheel L = {PCNT_UNIT_0, PWMA, AIN1, AIN2, 0, L_DIR, L_ENC, 0, 0, 0, 0, 0};
Wheel R = {PCNT_UNIT_1, PWMB, BIN1, BIN2, 1, R_DIR, R_ENC, 0, 0, 0, 0, 0};

void setupEncoder(pcnt_unit_t u, int a, int b) {  // 4체배 직교 디코딩
  pcnt_config_t c = {};
  c.pulse_gpio_num = a; c.ctrl_gpio_num = b; c.unit = u; c.channel = PCNT_CHANNEL_0;
  c.pos_mode = PCNT_COUNT_INC; c.neg_mode = PCNT_COUNT_DEC;
  c.lctrl_mode = PCNT_MODE_REVERSE; c.hctrl_mode = PCNT_MODE_KEEP;
  c.counter_h_lim = 32000; c.counter_l_lim = -32000;
  pcnt_unit_config(&c);
  c.pulse_gpio_num = b; c.ctrl_gpio_num = a; c.channel = PCNT_CHANNEL_1;
  c.pos_mode = PCNT_COUNT_DEC; c.neg_mode = PCNT_COUNT_INC;
  pcnt_unit_config(&c);
  pcnt_set_filter_value(u, 1023); pcnt_filter_enable(u);   // 12.8us(1023/80MHz)보다 짧은 잡음 무시 (최대값)
  pcnt_counter_clear(u); pcnt_counter_resume(u);
}

void drive(Wheel &w, float u) {          // u: -1..1 (로봇 앞 = +) → TB6612. dir로 모터 방향을 맞춤
  u *= w.dir;
  digitalWrite(w.in1, u > 0); digitalWrite(w.in2, u < 0);
  ledcWrite(w.ch, (uint32_t)(fabsf(u) * 1023));
}

// 바퀴 한 주기 (12/12 리뷰 반영). 돌려주는 값: 이번 주기 엔코더 카운트(enc 적용, 오도메트리용)
//   DRV_PI:   tgt = 목표 속도 [m/s]. 피드포워드 + PI (초안과 같은 계산)
//   DRV_RAW:  tgt = 목표 출력 [-0.3~0.3]. PI 끔 (/motor_test)
//   DRV_STOP: PI를 건너뛰고 적분을 비우고 출력을 0으로 (tgt 안 씀)
//   셋 다 출력 변화율 제한(10ms당 DU_MAX)을 거침. 그래서 정지 때 출력은 최대 0.2초에 걸쳐 0이 됨
enum DriveMode { DRV_STOP, DRV_PI, DRV_RAW };
int wheelStep(Wheel &w, DriveMode m, float tgt, float dt) {
  int16_t raw = 0; pcnt_get_counter_value(w.unit, &raw); pcnt_counter_clear(w.unit);   // 읽기 실패면 0
  int c = raw * w.enc;                                           // 엔코더 부호 맞춤 (로봇 앞 = +)
  w.count += c;
  w.v = c * M_PER_COUNT / dt;                                    // 측정 속도
  if (m == DRV_PI) {
    float e = tgt - w.v;
    float integ_try = constrain(w.integ + e * dt, -0.5f, 0.5f);
    float u_raw = tgt / V_FULL + KP * e + KI * integ_try;        // 피드포워드 + PI
    float u_new = constrain(u_raw, -1.0f, 1.0f);
    u_new = constrain(u_new, w.u - DU_MAX, w.u + DU_MAX);        // 출력 변화율 제한
    if (fabsf(u_new - u_raw) < 1e-6f) w.integ = integ_try;       // 제한 중엔 적분 멈춤(와인드업 방지)
    w.u = u_new;
  } else {
    w.integ = 0;                                                 // PI를 안 쓰는 동안 적분은 비워 둠
    float ut = (m == DRV_RAW) ? tgt : 0.0f;
    w.u = constrain(ut, w.u - DU_MAX, w.u + DU_MAX);             // 출력 변화율 제한 (|u| ≤ DU_MAX면 바로 0)
  }
  drive(w, w.u);
  // 폭주·엔코더 빠짐 감지: 출력은 큰데 그 방향으로 거의 안 돎 (반대로 돎 = 엔코더 부호 반대, 0 = 선 빠짐·막힘)
  // 정지 경로(출력을 0으로 내리는 중)에선 감지하지 않음
  bool stuck = m != DRV_STOP && fabsf(w.u) > RUN_U && (w.u > 0 ? w.v : -w.v) < RUN_V;
  w.slow = stuck ? w.slow + 1 : 0;
  return c;
}

// ---------------- 태스크 ----------------
void taskMotor(void *) {                 // 100Hz, 우선순위 가장 높음. 통신 감시와 STBY도 이 태스크가 맡음
  esp_task_wdt_add(NULL);
  float x = 0, y = 0, th = 0;            // 오도메트리 위치 (이 태스크만 고침)
  bool stby = false;                     // STBY 핀 상태 (setup에서 LOW로 둠)
  bool fault = false;                    // 폭주·엔코더 빠짐 감지. 한 번 걸리면 ESP32 리셋 전까지 정지
  TickType_t t0 = xTaskGetTickCount();
  for (;;) {
    float v, w, rl, rr; bool es, raw;
    portENTER_CRITICAL(&mux);
    // 통신 감시 (12/12: 50ms마다 돌던 watchdog 태스크 → 여기서 10ms마다). millis()는 setCommand와 같이 잠금 안에서 읽음
    if (!estop && (millis() - last_cmd_ms) > CMD_TIMEOUT_MS) estop = true;
    v = tgt_v; w = tgt_w; rl = raw_l; rr = raw_r; es = estop; raw = raw_mode;
    portEXIT_CRITICAL(&mux);

    // 0 명령도 정지 경로 (12/12 결정): PI의 "목표 0"으로 두면 바퀴가 막혔을 때(충전대 밀착) 남은 적분만큼
    // 계속 밀고, 다음 명령에서 옛 적분이 튐. 정지 경로에서 적분을 비우므로 다음 명령은 적분 0에서 시작
    bool zero = raw ? (fabsf(rl) < ZERO_CMD && fabsf(rr) < ZERO_CMD) : (fabsf(v) < ZERO_CMD && fabsf(w) < ZERO_CMD);
    DriveMode m = (es || fault || zero) ? DRV_STOP : (raw ? DRV_RAW : DRV_PI);
    float tl = rl, tr = rr;                                  // DRV_RAW: 바퀴 출력 그대로
    if (m == DRV_PI) { tl = v - w * TRACK / 2; tr = v + w * TRACK / 2; }   // 차동 구동 역기구학
    int cl = wheelStep(L, m, tl, DT), cr = wheelStep(R, m, tr, DT);

    if (!fault && (L.slow > RUN_N || R.slow > RUN_N)) {     // 폭주·엔코더 빠짐: 램프 없이 바로 끊음
      fault = true;
      digitalWrite(STBY, LOW); stby = false;
      L.u = R.u = 0; L.integ = R.integ = 0;
      drive(L, 0); drive(R, 0);
    }
    // STBY: 달릴 때(0이 아닌 PI·RAW 명령, fault 없음)만 HIGH. 정지 경로에선 두 바퀴 출력이 0까지 내려온 뒤 LOW
    bool run = (m != DRV_STOP) && !fault;
    if (run && !stby) { digitalWrite(STBY, HIGH); stby = true; }
    else if (!run && stby && L.u == 0 && R.u == 0) { digitalWrite(STBY, LOW); stby = false; }

    // 오도메트리: 바퀴 이동 거리 → 위치·방향 적분
    float dl = cl * M_PER_COUNT, dr = cr * M_PER_COUNT;
    float ds = (dl + dr) / 2, dth = (dr - dl) / TRACK;
    x += ds * cosf(th + dth / 2);
    y += ds * sinf(th + dth / 2);
    th = atan2f(sinf(th + dth), cosf(th + dth));             // -π~π로 감기
    Snapshot s = {x, y, th, (L.v + R.v) / 2, (R.v - L.v) / TRACK,
                  L.u, R.u, L.v, R.v, L.integ, R.integ, L.count, R.count, fault};
    portENTER_CRITICAL(&mux); snap = s; portEXIT_CRITICAL(&mux);

    esp_task_wdt_reset();
    vTaskDelayUntil(&t0, pdMS_TO_TICKS(10));
  }
}

// /cmd_vel 값을 목표로 넣음. NaN·무한대는 버림(마지막 명령 시각도 안 바꿔서, 계속 오면 워치독이 정지시킴).
// NaN이 들어가면 출력 u가 NaN이 되고, 그 다음 정상 명령에서 변화율 제한이 안 먹어 출력이 바로 ±100%로 뜀(리뷰 지적).
// 12/12: /motor_test 모드였으면 여기서 끝남.
void setCommand(double v_in, double w_in) {
  if (!std::isfinite(v_in) || !std::isfinite(w_in)) return;
  // 바퀴가 낼 수 있는 범위로 자름. double에서 먼저 자른 뒤 float로 (float 범위 밖 double을 바로 바꾸면 정의되지 않은 동작)
  float v = (float)constrain(v_in, -(double)V_CMD_MAX, (double)V_CMD_MAX);
  float w = (float)constrain(w_in, -(double)W_CMD_MAX, (double)W_CMD_MAX);
  portENTER_CRITICAL(&mux);
  tgt_v = v; tgt_w = w; raw_mode = false;
  last_cmd_ms = millis(); estop = false;
  portEXIT_CRITICAL(&mux);
}

// /motor_test (12/12, 리뷰 HIGH-1): 왼쪽 출력 l, 오른쪽 출력 r을 PI 없이 그대로 줌 (H-2 부호 확인, H-3 CPR).
// ±RAW_U_MAX로 자르고, NaN·무한대는 버림. /cmd_vel과 같은 0.2초 감시가 걸림(끊기면 정지 → 출력 0 → STBY LOW).
// 새 /cmd_vel이 오면 이 모드는 끝나고, 새 /motor_test가 오면 /cmd_vel 모드가 끝남.
void setRawCommand(double l_in, double r_in) {
  if (!std::isfinite(l_in) || !std::isfinite(r_in)) return;
  float l = (float)constrain(l_in, -(double)RAW_U_MAX, (double)RAW_U_MAX);   // double에서 먼저 자름 (setCommand와 같은 이유)
  float r = (float)constrain(r_in, -(double)RAW_U_MAX, (double)RAW_U_MAX);
  portENTER_CRITICAL(&mux);
  raw_l = l; raw_r = r; raw_mode = true;
  last_cmd_ms = millis(); estop = false;
  portEXIT_CRITICAL(&mux);
}

// ---------------- IMU (MPU-6050 / GY-521) ----------------
bool mpuWrite(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR); Wire.write(reg); Wire.write(val);
  return Wire.endTransmission() == 0;
}

bool mpuReadRaw(int16_t raw[7]) {        // 가속도 xyz, 온도, 자이로 xyz
  Wire.beginTransmission(MPU_ADDR); Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((uint8_t)MPU_ADDR, (uint8_t)14) != 14) return false;
  for (int i = 0; i < 7; i++) { int16_t hi = Wire.read(); raw[i] = (int16_t)((hi << 8) | Wire.read()); }
  return true;
}

bool mpuInit() {
  return mpuWrite(0x6B, 0x00)            // 잠 깨우기 (PWR_MGMT_1)
      && mpuWrite(0x1A, 0x03)            // 저역통과 필터 약 44Hz
      && mpuWrite(0x1B, 0x00)            // 자이로 ±250°/s (131 LSB/(°/s))
      && mpuWrite(0x1C, 0x00);           // 가속도 ±2g (16384 LSB/g)
}

void taskImu(void *) {                   // 100Hz. GY-521이 없거나 납땜 전이면 1초마다 다시 찾음
  Wire.begin(I2C_SDA, I2C_SCL);
  Wire.setClock(400000);
  bool ok = false;
  bool calibrated = false;               // 자이로 영점은 처음 한 번만 잼 (12/12 리뷰)
  float bias = 0;
  uint32_t next_try = 0;
  TickType_t t0 = xTaskGetTickCount();
  for (;;) {
    if (!ok && (int32_t)(millis() - next_try) >= 0) {   // millis()가 49일 뒤 0으로 돌아가도 맞게
      next_try = millis() + 1000;
      if (mpuInit()) {
        if (calibrated) {
          ok = true;                     // I2C 오류 뒤 다시 찾음: 달리는 중일 수 있어 영점은 다시 재지 않음
        } else {                         // 자이로 영점: 켤 때 로봇이 가만히 있어야 맞음
          float s = 0; int n = 0; int16_t raw[7];
          for (int i = 0; i < 100; i++) {
            if (mpuReadRaw(raw)) { s += raw[6]; n++; }
            vTaskDelay(pdMS_TO_TICKS(5));
          }
          if (n > 50) { bias = s / n; ok = true; calibrated = true; }
        }
        t0 = xTaskGetTickCount();
      }
    }
    ImuData d = {false, 0, 0, 0, 0};
    int16_t raw[7];
    if (ok) {
      if (mpuReadRaw(raw)) {
        const float G = 9.80665f / 16384.0f;
        d = {true, (raw[6] - bias) / 131.0f * (float)DEG_TO_RAD, raw[0] * G, raw[1] * G, raw[2] * G};
      } else {
        ok = false;                      // 선이 빠지면 다시 찾기
      }
    }
    portENTER_CRITICAL(&mux); imu = d; portEXIT_CRITICAL(&mux);
    vTaskDelayUntil(&t0, pdMS_TO_TICKS(10));
  }
}

// ---------------- 배터리 전압 ----------------
float readBattery() {
  if (!BATT_ENABLED) return NAN;         // 분압을 꽂기 전엔 GPIO34가 떠 있어서 값이 의미 없음
  uint32_t s = 0;
  for (int i = 0; i < 16; i++) s += analogReadMilliVolts(BATT_PIN);
  return s / 16.0f / 1000.0f * BATT_DIV * BATT_CAL;
}

// ---------------- micro-ROS ----------------
#ifndef NO_MICROROS
rcl_allocator_t alloc;
rclc_support_t support;
rcl_node_t node;
rclc_executor_t exec;
rcl_subscription_t sub_cmd, sub_test;
rcl_publisher_t pub_odom, pub_dock, pub_imu, pub_batt, pub_status;
geometry_msgs__msg__Twist cmd_msg;
geometry_msgs__msg__Vector3 test_msg;   // /motor_test: x = 왼쪽 출력, y = 오른쪽 출력 (z 안 씀)
nav_msgs__msg__Odometry odom_msg;
sensor_msgs__msg__Imu imu_msg;
std_msgs__msg__Bool dock_msg;
std_msgs__msg__Float32 batt_msg;
std_msgs__msg__Float32MultiArray status_msg;
const size_t STATUS_N = 17;             // 칸 순서는 맨 위 설명
float status_buf[STATUS_N];
char FRAME_ODOM[] = "odom";
char FRAME_BASE[] = "base_link";

void setStr(rosidl_runtime_c__String &s, char *txt) {
  s.data = txt; s.size = strlen(txt); s.capacity = s.size + 1;
}

void stamp(builtin_interfaces__msg__Time &t) {   // 에이전트(Pi)와 맞춘 시각
  int64_t ns = rmw_uros_epoch_nanos();
  t.sec = (int32_t)(ns / 1000000000LL);
  t.nanosec = (uint32_t)(ns % 1000000000LL);
}

void initMessages() {
  setStr(odom_msg.header.frame_id, FRAME_ODOM);
  setStr(odom_msg.child_frame_id, FRAME_BASE);
  setStr(imu_msg.header.frame_id, FRAME_BASE);   // IMU는 차체에 붙임. 자이로 z만 씀
  // 공분산: 가정값. 실측 후 조정 (대각선만, z·roll·pitch는 "모름"으로 크게)
  const double POSE_VAR[6] = {0.01, 0.01, 1e6, 1e6, 1e6, 0.05};
  for (int i = 0; i < 6; i++) {
    odom_msg.pose.covariance[i * 7] = POSE_VAR[i];
    odom_msg.twist.covariance[i * 7] = POSE_VAR[i];
  }
  imu_msg.orientation.w = 1;                     // 방향(쿼터니언)은 계산 안 함: 단위 쿼터니언을 넣고
  imu_msg.orientation_covariance[0] = -1;        //   공분산 [0] = -1로 "모름" 표시 (sensor_msgs/Imu 설명의 약속)
  for (int i = 0; i < 3; i++) {
    imu_msg.angular_velocity_covariance[i * 4] = 0.0004;
    imu_msg.linear_acceleration_covariance[i * 4] = 0.04;
  }
  status_msg.data.data = status_buf;
  status_msg.data.size = STATUS_N;
  status_msg.data.capacity = STATUS_N;
}

void onCmd(const void *m) {
  auto *t = (const geometry_msgs__msg__Twist *)m;
  setCommand(t->linear.x, t->angular.z);
}

void onTest(const void *m) {
  auto *t = (const geometry_msgs__msg__Vector3 *)m;
  setRawCommand(t->x, t->y);
}

#define RCCHECK(fn) { if ((fn) != RCL_RET_OK) return false; }
#define IGNORE(fn) do { auto _r = (fn); (void)_r; } while (0)   // 결과를 안 쓰는 호출 (컴파일 경고 막기)

// 발행·구독 방식 (12/10 리뷰 반영, micro-ROS Jazzy 소스 rmw_publish.c로 확인):
//  - reliable 발행은 rcl_publish마다 에이전트 확인을 기다림(기본 최대 1초). 루프가 막히면 /cmd_vel을 늦게 받아
//    워치독이 괜히 정지시킬 수 있음 → 작은 메시지는 best-effort(보내고 바로 돌아옴).
//  - /odom은 약 720바이트라 best-effort로 한 번에 보낼 수 있는 크기(기본 512바이트)를 넘음
//    → reliable로 두고 기다리는 시간만 ODOM_ACK_TIMEOUT_MS로 줄임.
//  - /cmd_vel 구독은 best-effort: 막혔다 풀릴 때 늦게 도착한 옛 명령이 다시 실행되지 않게. /motor_test도 같음.
bool createEntities() {
  alloc = rcl_get_default_allocator();
  // ROS_DOMAIN_ID를 정해서 접속 (12/12). init options는 rcl_init이 context 안에 복사해 두므로 바로 정리함
  // (rclc_support_init도 안에서 똑같이 함) → 끊겼다 다시 연결해도 새는 메모리 없음. 나머지는 destroyEntities가 정리
  rcl_init_options_t init_opts = rcl_get_zero_initialized_init_options();
  RCCHECK(rcl_init_options_init(&init_opts, alloc));
  bool sup_ok = rcl_init_options_set_domain_id(&init_opts, ROS_DOMAIN) == RCL_RET_OK
             && rclc_support_init_with_options(&support, 0, NULL, &init_opts, &alloc) == RCL_RET_OK;
  IGNORE(rcl_init_options_fini(&init_opts));
  if (!sup_ok) return false;
  RCCHECK(rclc_node_init_default(&node, "esp32_base", "", &support));
  RCCHECK(rclc_subscription_init_best_effort(&sub_cmd, &node,
          ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist), "cmd_vel"));
  RCCHECK(rclc_subscription_init_best_effort(&sub_test, &node,
          ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Vector3), "motor_test"));
  RCCHECK(rclc_publisher_init_default(&pub_odom, &node,
          ROSIDL_GET_MSG_TYPE_SUPPORT(nav_msgs, msg, Odometry), "odom"));
  RCCHECK(rmw_uros_set_publisher_session_timeout(rcl_publisher_get_rmw_handle(&pub_odom),
                                                 ODOM_ACK_TIMEOUT_MS));
  RCCHECK(rclc_publisher_init_best_effort(&pub_dock, &node,
          ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Bool), "dock_contact"));
  RCCHECK(rclc_publisher_init_best_effort(&pub_imu, &node,           // 약 330바이트 (계산)
          ROSIDL_GET_MSG_TYPE_SUPPORT(sensor_msgs, msg, Imu), "imu"));
  RCCHECK(rclc_publisher_init_best_effort(&pub_batt, &node,
          ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32), "battery_voltage"));
  RCCHECK(rclc_publisher_init_best_effort(&pub_status, &node,
          ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32MultiArray), "esp32_status"));
  // 핸들 수 = 구독 수(2). 1로 두면 두 번째 add_subscription이 실패해 연결이 끝내 안 됨
  RCCHECK(rclc_executor_init(&exec, &support.context, 2, &alloc));
  RCCHECK(rclc_executor_add_subscription(&exec, &sub_cmd, &cmd_msg, &onCmd, ON_NEW_DATA));
  RCCHECK(rclc_executor_add_subscription(&exec, &sub_test, &test_msg, &onTest, ON_NEW_DATA));
  return true;                           // 시각 맞추기는 taskComm에서 맞을 때까지 다시 함
}

void destroyEntities() {
  rmw_context_t *ctx = rcl_context_get_rmw_context(&support.context);
  if (ctx) IGNORE(rmw_uros_set_context_entity_destroy_session_timeout(ctx, 0));
  IGNORE(rcl_subscription_fini(&sub_cmd, &node));
  IGNORE(rcl_subscription_fini(&sub_test, &node));
  IGNORE(rcl_publisher_fini(&pub_odom, &node));
  IGNORE(rcl_publisher_fini(&pub_dock, &node));
  IGNORE(rcl_publisher_fini(&pub_imu, &node));
  IGNORE(rcl_publisher_fini(&pub_batt, &node));
  IGNORE(rcl_publisher_fini(&pub_status, &node));
  IGNORE(rclc_executor_fini(&exec));
  IGNORE(rcl_node_fini(&node));
  IGNORE(rclc_support_fini(&support));
}

void resetEntities() {                   // fini를 해도 안전하도록 0으로 초기화
  node = rcl_get_zero_initialized_node();
  sub_cmd = rcl_get_zero_initialized_subscription();
  sub_test = rcl_get_zero_initialized_subscription();
  pub_odom = rcl_get_zero_initialized_publisher();
  pub_dock = rcl_get_zero_initialized_publisher();
  pub_imu = rcl_get_zero_initialized_publisher();
  pub_batt = rcl_get_zero_initialized_publisher();
  pub_status = rcl_get_zero_initialized_publisher();
  exec = rclc_executor_get_zero_initialized_executor();
}

bool publishFast() {                     // 50Hz: 접점, 오도메트리, IMU. 돌려주는 값: /odom 확인을 받았는지
  Snapshot s; ImuData d;
  portENTER_CRITICAL(&mux); s = snap; d = imu; portEXIT_CRITICAL(&mux);

  dock_msg.data = digitalRead(DOCK_IN);
  IGNORE(rcl_publish(&pub_dock, &dock_msg, NULL));

  stamp(odom_msg.header.stamp);
  odom_msg.pose.pose.position.x = s.x;
  odom_msg.pose.pose.position.y = s.y;
  odom_msg.pose.pose.orientation.z = sinf(s.th / 2);
  odom_msg.pose.pose.orientation.w = cosf(s.th / 2);
  odom_msg.twist.twist.linear.x = s.v;
  odom_msg.twist.twist.angular.z = s.w;
  bool odom_ok = rcl_publish(&pub_odom, &odom_msg, NULL) == RCL_RET_OK;

  if (d.ok) {
    stamp(imu_msg.header.stamp);
    imu_msg.angular_velocity.z = d.gz;
    imu_msg.linear_acceleration.x = d.ax;
    imu_msg.linear_acceleration.y = d.ay;
    imu_msg.linear_acceleration.z = d.az;
    IGNORE(rcl_publish(&pub_imu, &imu_msg, NULL));
  }
  return odom_ok;
}

uint32_t connect_count = 0;              // 에이전트에 연결한 횟수 (comm 태스크만 씀)

void publishStatus() {                   // 10Hz
  Snapshot s; ImuData d; bool es; uint32_t age;
  portENTER_CRITICAL(&mux);
  s = snap; d = imu; es = estop; age = millis() - last_cmd_ms;
  portEXIT_CRITICAL(&mux);
  status_buf[0] = es ? 1 : 0;
  status_buf[1] = s.uL;  status_buf[2] = s.uR;
  status_buf[3] = s.vL;  status_buf[4] = s.vR;
  status_buf[5] = s.iL;  status_buf[6] = s.iR;
  status_buf[7] = batt_v;
  status_buf[8] = d.ok ? 1 : 0;
  status_buf[9] = (age > 60000 ? 60000 : age) / 1000.0f;
  status_buf[10] = rmw_uros_epoch_synchronized() ? 1 : 0;
  status_buf[11] = (float)connect_count;
  status_buf[12] = (float)s.cL;  status_buf[13] = (float)s.cR;   // H-2 부호, H-3 CPR 확인용
  status_buf[14] = millis() / 1000.0f;
  status_buf[15] = s.fault ? 1 : 0;
  status_buf[16] = (float)esp_reset_reason();   // 칸 설명은 맨 위
  IGNORE(rcl_publish(&pub_status, &status_msg, NULL));
}

enum AgentState { WAITING_AGENT, AGENT_AVAILABLE, AGENT_CONNECTED, AGENT_DISCONNECTED };

void taskComm(void *) {                  // 낮은 우선순위: 에이전트 연결, 명령 받기, 토픽 보내기
  AgentState st = WAITING_AGENT;
  uint32_t t_ping = 0, t_status = 0, t_batt = 0, t_bpub = 0, t_sync = 0;
  int odom_fail = 0;                     // /odom 확인을 연달아 못 받은 횟수
  TickType_t t0 = xTaskGetTickCount();
  for (;;) {
    uint32_t now = millis();
    if (now - t_batt >= 1000) { t_batt = now; batt_v = readBattery(); }
    switch (st) {
      case WAITING_AGENT:                // Pi의 에이전트가 뜰 때까지 기다림 (그동안 명령이 없으니 정지 상태)
        if (rmw_uros_ping_agent(100, 1) == RMW_RET_OK) st = AGENT_AVAILABLE;
        else vTaskDelay(pdMS_TO_TICKS(400));
        break;
      case AGENT_AVAILABLE:
        resetEntities();
        if (createEntities()) {
          st = AGENT_CONNECTED; connect_count++;
          t_ping = now; t_sync = 0; odom_fail = 0;
        } else {
          destroyEntities(); st = WAITING_AGENT;
        }
        break;
      case AGENT_CONNECTED:
        if (now - t_ping >= 1000) {      // 에이전트가 사라졌는지 1초마다 확인
          t_ping = now;
          if (rmw_uros_ping_agent(100, 3) != RMW_RET_OK) { st = AGENT_DISCONNECTED; break; }
        }
        // 시각 맞추기: 맞을 때까지 1초마다, 맞은 뒤엔 1분마다.
        // 안 맞으면 시각이 "ESP32 켜진 뒤 시간"이라 1970년 근처로 찍혀 다른 센서와 시각을 못 맞춤(리뷰 지적).
        if (now - t_sync >= (rmw_uros_epoch_synchronized() ? 60000u : 1000u)) {
          t_sync = now;
          IGNORE(rmw_uros_sync_session(100));
        }
        IGNORE(rclc_executor_spin_some(&exec, RCL_MS_TO_NS(5)));
        if (publishFast()) odom_fail = 0;
        else if (++odom_fail >= ODOM_FAIL_MAX) {
          // 핑은 되는데 발행 확인이 안 옴: 에이전트가 다시 켜져 예전 세션을 모르는 경우 등(리뷰 지적) → 다시 연결
          st = AGENT_DISCONNECTED; break;
        }
        if (now - t_status >= 100) { t_status = now; publishStatus(); }          // 10Hz
        if (now - t_bpub >= 1000) {                                             // 1Hz
          t_bpub = now; batt_msg.data = batt_v;
          IGNORE(rcl_publish(&pub_batt, &batt_msg, NULL));
        }
        break;
      case AGENT_DISCONNECTED:           // 다시 연결을 기다림
        destroyEntities();
        st = WAITING_AGENT;
        break;
    }
    // 20ms 주기. 핑·확인 대기로 늦어졌으면 몰아서 따라잡지 않고, 1틱만 쉬고 새로 시작
    if (xTaskGetTickCount() - t0 >= pdMS_TO_TICKS(20)) { vTaskDelay(1); t0 = xTaskGetTickCount(); }
    else vTaskDelayUntil(&t0, pdMS_TO_TICKS(20));
  }
}
#else
// 점검용(NO_MICROROS): 통신 없이 배터리만 읽음. 명령이 안 오니 계속 정지 상태.
void taskComm(void *) {
  for (;;) { batt_v = readBattery(); vTaskDelay(pdMS_TO_TICKS(1000)); }
}
#endif

void setup() {
  pinMode(STBY, OUTPUT); digitalWrite(STBY, LOW);         // 부팅 중 모터 꺼 둠. 그 뒤 STBY는 motor 태스크만 바꿈
  esp_log_level_set("*", ESP_LOG_NONE);   // ESP 로그 끔: USB 시리얼(UART0)은 micro-ROS 통로라 로그 글자가 끼면 프레임이 깨짐
  for (int p : {AIN1, AIN2, BIN1, BIN2}) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  ledcSetup(0, 20000, 10); ledcAttachPin(PWMA, 0);         // 20kHz PWM, 10비트
  ledcSetup(1, 20000, 10); ledcAttachPin(PWMB, 1);
  pinMode(DOCK_IN, INPUT_PULLDOWN);   // 접점 회로 전에도 0으로 읽힘. 외부 10k와 같이 써도 닿으면 약 2.9V(HIGH)
  for (int p : {ENC_LA, ENC_LB, ENC_RA, ENC_RB}) pinMode(p, INPUT_PULLUP);
  setupEncoder(PCNT_UNIT_0, ENC_LA, ENC_LB); setupEncoder(PCNT_UNIT_1, ENC_RA, ENC_RB);
  analogSetPinAttenuation(BATT_PIN, ADC_11db);             // 약 2.5V까지 직선 구간

  Serial.begin(SERIAL_BAUD);
  Serial.setDebugOutput(false);           // 코어 디버그 출력도 이 시리얼로 안 보냄
#ifndef NO_MICROROS
  set_microros_serial_transports(Serial);
  initMessages();
#endif

  // motor 태스크가 1초 멈추면 재시작 → 모터 꺼짐. 단, 재시작 전 오류 처리(코어 덤프 저장)하는 동안에도
  // PWM이 마지막 값으로 남아 있어서 실제로는 1초보다 조금 더 걸림(리뷰 지적, 시간 미측정)
  esp_task_wdt_init(1, true);
  // 통신 감시는 12/12부터 motor 태스크 안에서 함 (따로 있던 watchdog 태스크 없앰)
  xTaskCreatePinnedToCore(taskMotor, "motor", 4096, NULL, 5, NULL, 1);
  xTaskCreatePinnedToCore(taskImu, "imu", 4096, NULL, 3, NULL, 1);           // Wire 사용, 3KB는 빠듯할 수 있음
  xTaskCreatePinnedToCore(taskComm, "comm", 12288, NULL, 2, NULL, 0);
  // STBY를 여기서 HIGH로 올리지 않음 (12/12): 명령이 와서 달릴 때 motor 태스크가 올림
}

void loop() { vTaskDelay(portMAX_DELAY); }

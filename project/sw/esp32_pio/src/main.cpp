// 자율 도킹 로봇 ESP32 펌웨어 (실행부) - PlatformIO판
// 원본: ../esp32_firmware/esp32_firmware.ino (12/9 초안). 12/10 PlatformIO + micro_ros_platformio로 옮김.
// 상태: 12/10 micro-ROS 포함 빌드 성공(WSL2 Ubuntu, Jazzy, 경고 0). 실물 업로드·시험 전.
// 대상: ESP32 DevKitC WROOM-32D (CP2102), Arduino-ESP32 코어 2.x
// 핀맵: README 5-1
//
// 12/10 결정: 상태 토픽 /esp32_status 를 넣음 (README 13장 9번 중 하나).
// 아직 안 정한 것: 정지 방식, 폭주 감지, 통신 감시 위치 (13장 8·9번).
//   → F-5(모터 없이)와 H단계에서 /esp32_status 를 직접 보며 정하기로 함.
//     그래서 바퀴 제어(pidStep)와 감시(taskWatchdog)의 동작은 초안 그대로 둠.
//   주의: 초안 그대로면 바퀴가 못 돌 때(모터 없는 시험, 충전대 밀착, 엔코더 빠짐)
//         정지 명령 뒤에도 출력이 남음(계산). 모터를 연결하기 전(H단계 전)에 꼭 정할 것.
//
// /esp32_status (std_msgs/Float32MultiArray, 10Hz) 칸 순서:
//   [0] estop (1=정지 상태)      [1] 왼쪽 출력 u (-1~1)   [2] 오른쪽 출력 u
//   [3] 왼쪽 측정 속도 (m/s)     [4] 오른쪽 측정 속도     [5] 왼쪽 적분값
//   [6] 오른쪽 적분값            [7] 배터리 전압 (V, 분압 연결 전엔 NaN)
//   [8] IMU 읽힘 (1/0)           [9] 마지막 /cmd_vel 뒤 지난 시간 (초, 60에서 멈춤)
//   [10] Pi와 시각 맞춤 (1/0)    [11] 에이전트에 연결한 횟수 (끊겼다 다시 붙으면 늘어남)
//
// QoS (12/10 리뷰 반영): /imu, /dock_contact, /battery_voltage, /esp32_status 는 best-effort.
//   받는 노드는 best-effort(SensorDataQoS)로 구독해야 연결됨. /odom 만 reliable.

#include <Arduino.h>
#include <Wire.h>
#include <cmath>
#include <string.h>
#include "driver/pcnt.h"          // 엔코더 하드웨어 카운터 (CPU 인터럽트 부하 없음)
#include "esp_task_wdt.h"         // 하드웨어(태스크) 워치독
#ifndef NO_MICROROS                // NO_MICROROS: Windows 점검용 빌드 (platformio.ini)
#include <micro_ros_platformio.h>
#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <rclc/executor.h>
#include <rmw_microros/rmw_microros.h>
#include <geometry_msgs/msg/twist.h>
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
const float WHEEL_R = 0.0325f;    // 바퀴 반지름 [m] (12/12 실측: 지름 65mm)
const float TRACK = 0.125f;       // 바퀴 간격 [m] (12/12 실측 125mm, 바퀴가 흔들려 손으로 잡고 잼 → ±수 mm, 제자리 회전으로 보정 예정)
const int   CPR = 2520;           // 바퀴 1바퀴 카운트 (모터축 7펄스 가정, 실측 예정)
const float M_PER_COUNT = 2.0f * PI * WHEEL_R / CPR;
const float V_FULL = 0.58f;       // 100% 출력 정속 [m/s] (시뮬레이션)
const float KP = 1.2f, KI = 12.0f;// 시뮬레이션 초안 게인
const float DU_MAX = 0.05f;       // 10ms당 출력 변화 최대 5% (0.2초에 0→100%)
const float DT = 0.01f;           // motor 태스크 주기 [s]
const uint32_t CMD_TIMEOUT_MS = 200;  // 통신 워치독: 명령이 0.2초 끊기면 정지
const float V_CMD_MAX = V_FULL;               // 받는 명령의 최대 직진 속도 = 바퀴 100% [m/s]
const float W_CMD_MAX = 2 * V_FULL / TRACK;   // 받는 명령의 최대 회전 속도 = 제자리 회전 100% [rad/s]
const int   ODOM_ACK_TIMEOUT_MS = 20;    // /odom 발행 뒤 에이전트 확인을 기다리는 최대 시간 (기본 1000ms는 너무 김)
const int   ODOM_FAIL_MAX = 50;          // /odom 확인을 연달아 이만큼 못 받으면 연결이 끊긴 것으로 봄 (약 1초)
const bool  BATT_ENABLED = false; // 분압을 GPIO34에 꽂은 뒤(README 4-5) true로. 그 전엔 NaN을 보냄
const float BATT_DIV = 8.5f;      // 12/12: 10kΩ×3(위) + 1kΩ×4(아래) → 4/34 = 1/8.5 (키트 10kΩ이 5개뿐)
const float BATT_CAL = 1.0f;      // 멀티미터와 두 점 비교 후 보정 (README 4-6)
const uint8_t MPU_ADDR = 0x68;    // GY-521 (AD0 = GND)

// ---------------- 공유 상태 (태스크끼리 주고받는 값은 mux 안에서만 읽고 씀) ----------------
portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
// comm → motor
float tgt_v = 0, tgt_w = 0;       // /cmd_vel 목표 (Pi에서)
uint32_t last_cmd_ms = 0;
bool estop = true;                // 시작은 정지 상태
// motor → comm (100Hz마다 복사)
struct Snapshot { float x, y, th, v, w, uL, uR, vL, vR, iL, iR; };
Snapshot snap = {};
// imu → comm
struct ImuData { bool ok; float gz, ax, ay, az; };
ImuData imu = {};
// comm 태스크 안에서만 씀
float batt_v = NAN;

struct Wheel { pcnt_unit_t unit; int pwm, in1, in2, ch; float integ, u, v; };
Wheel L = {PCNT_UNIT_0, PWMA, AIN1, AIN2, 0, 0, 0, 0};
Wheel R = {PCNT_UNIT_1, PWMB, BIN1, BIN2, 1, 0, 0, 0};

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
  pcnt_set_filter_value(u, 100); pcnt_filter_enable(u);
  pcnt_counter_clear(u); pcnt_counter_resume(u);
}

void drive(Wheel &w, float u) {          // u: -1..1 → TB6612
  digitalWrite(w.in1, u > 0); digitalWrite(w.in2, u < 0);
  ledcWrite(w.ch, (uint32_t)(fabsf(u) * 1023));
}

// 바퀴 속도 제어: 초안과 같은 계산 (정지 방식은 아직 결정 전, 맨 위 설명).
// 바뀐 점: 이번 주기의 엔코더 카운트를 돌려줌 (오도메트리용).
int pidStep(Wheel &w, float vt, float dt) {
  int16_t c; pcnt_get_counter_value(w.unit, &c); pcnt_counter_clear(w.unit);
  w.v = c * M_PER_COUNT / dt;                                    // 측정 속도
  float e = vt - w.v;
  float integ_try = constrain(w.integ + e * dt, -0.5f, 0.5f);
  float u_raw = vt / V_FULL + KP * e + KI * integ_try;          // 피드포워드 + PI
  float u_new = constrain(u_raw, -1.0f, 1.0f);
  u_new = constrain(u_new, w.u - DU_MAX, w.u + DU_MAX);         // 출력 변화율 제한
  if (fabsf(u_new - u_raw) < 1e-6f) w.integ = integ_try;        // 제한 중엔 적분 멈춤(와인드업 방지)
  w.u = u_new; drive(w, w.u);
  return c;
}

// ---------------- 태스크 ----------------
void taskMotor(void *) {                 // 100Hz, 우선순위 가장 높음
  esp_task_wdt_add(NULL);
  float x = 0, y = 0, th = 0;            // 오도메트리 위치 (이 태스크만 고침)
  TickType_t t0 = xTaskGetTickCount();
  for (;;) {
    float v, w; bool es;
    portENTER_CRITICAL(&mux); v = tgt_v; w = tgt_w; es = estop; portEXIT_CRITICAL(&mux);
    if (es) { v = 0; w = 0; }
    float vl = v - w * TRACK / 2, vr = v + w * TRACK / 2;   // 차동 구동 역기구학
    int cl = pidStep(L, vl, DT), cr = pidStep(R, vr, DT);

    // 오도메트리: 바퀴 이동 거리 → 위치·방향 적분
    float dl = cl * M_PER_COUNT, dr = cr * M_PER_COUNT;
    float ds = (dl + dr) / 2, dth = (dr - dl) / TRACK;
    x += ds * cosf(th + dth / 2);
    y += ds * sinf(th + dth / 2);
    th = atan2f(sinf(th + dth), cosf(th + dth));             // -π~π로 감기
    Snapshot s = {x, y, th, (L.v + R.v) / 2, (R.v - L.v) / TRACK,
                  L.u, R.u, L.v, R.v, L.integ, R.integ};
    portENTER_CRITICAL(&mux); snap = s; portEXIT_CRITICAL(&mux);

    esp_task_wdt_reset();
    vTaskDelayUntil(&t0, pdMS_TO_TICKS(10));
  }
}

void taskWatchdog(void *) {              // 0.05초마다 통신 감시 (초안 그대로, 위치는 결정 전)
  for (;;) {
    portENTER_CRITICAL(&mux);
    if (!estop && (millis() - last_cmd_ms) > CMD_TIMEOUT_MS) estop = true;  // 정지: 목표 0
    portEXIT_CRITICAL(&mux);
    vTaskDelay(pdMS_TO_TICKS(50));
  }
}

// /cmd_vel 값을 목표로 넣음. NaN·무한대는 버림(마지막 명령 시각도 안 바꿔서, 계속 오면 워치독이 정지시킴).
// NaN이 들어가면 출력 u가 NaN이 되고, 그 다음 정상 명령에서 변화율 제한이 안 먹어 출력이 바로 ±100%로 뜀(리뷰 지적).
void setCommand(double v_in, double w_in) {
  if (!std::isfinite(v_in) || !std::isfinite(w_in)) return;
  float v = constrain((float)v_in, -V_CMD_MAX, V_CMD_MAX);   // 바퀴가 낼 수 있는 범위로 자름
  float w = constrain((float)w_in, -W_CMD_MAX, W_CMD_MAX);
  portENTER_CRITICAL(&mux);
  tgt_v = v; tgt_w = w;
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
  float bias = 0;
  uint32_t next_try = 0;
  TickType_t t0 = xTaskGetTickCount();
  for (;;) {
    if (!ok && millis() >= next_try) {
      next_try = millis() + 1000;
      if (mpuInit()) {                   // 자이로 영점: 켤 때 로봇이 가만히 있어야 맞음
        float s = 0; int n = 0; int16_t raw[7];
        for (int i = 0; i < 100; i++) {
          if (mpuReadRaw(raw)) { s += raw[6]; n++; }
          vTaskDelay(pdMS_TO_TICKS(5));
        }
        if (n > 50) { bias = s / n; ok = true; }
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
rcl_subscription_t sub_cmd;
rcl_publisher_t pub_odom, pub_dock, pub_imu, pub_batt, pub_status;
geometry_msgs__msg__Twist cmd_msg;
nav_msgs__msg__Odometry odom_msg;
sensor_msgs__msg__Imu imu_msg;
std_msgs__msg__Bool dock_msg;
std_msgs__msg__Float32 batt_msg;
std_msgs__msg__Float32MultiArray status_msg;
const size_t STATUS_N = 12;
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
  imu_msg.orientation_covariance[0] = -1;        // 방향(쿼터니언)은 계산 안 함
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

#define RCCHECK(fn) { if ((fn) != RCL_RET_OK) return false; }
#define IGNORE(fn) do { auto _r = (fn); (void)_r; } while (0)   // 결과를 안 쓰는 호출 (컴파일 경고 막기)

// 발행·구독 방식 (12/10 리뷰 반영, micro-ROS Jazzy 소스 rmw_publish.c로 확인):
//  - reliable 발행은 rcl_publish마다 에이전트 확인을 기다림(기본 최대 1초). 루프가 막히면 /cmd_vel을 늦게 받아
//    워치독이 괜히 정지시킬 수 있음 → 작은 메시지는 best-effort(보내고 바로 돌아옴).
//  - /odom은 약 720바이트라 best-effort로 한 번에 보낼 수 있는 크기(기본 512바이트)를 넘음
//    → reliable로 두고 기다리는 시간만 ODOM_ACK_TIMEOUT_MS로 줄임.
//  - /cmd_vel 구독은 best-effort: 막혔다 풀릴 때 늦게 도착한 옛 명령이 다시 실행되지 않게.
bool createEntities() {
  alloc = rcl_get_default_allocator();
  RCCHECK(rclc_support_init(&support, 0, NULL, &alloc));
  RCCHECK(rclc_node_init_default(&node, "esp32_base", "", &support));
  RCCHECK(rclc_subscription_init_best_effort(&sub_cmd, &node,
          ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist), "cmd_vel"));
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
  RCCHECK(rclc_executor_init(&exec, &support.context, 1, &alloc));
  RCCHECK(rclc_executor_add_subscription(&exec, &sub_cmd, &cmd_msg, &onCmd, ON_NEW_DATA));
  return true;                           // 시각 맞추기는 taskComm에서 맞을 때까지 다시 함
}

void destroyEntities() {
  rmw_context_t *ctx = rcl_context_get_rmw_context(&support.context);
  if (ctx) IGNORE(rmw_uros_set_context_entity_destroy_session_timeout(ctx, 0));
  IGNORE(rcl_subscription_fini(&sub_cmd, &node));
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
  pinMode(STBY, OUTPUT); digitalWrite(STBY, LOW);         // 부팅 중 모터 꺼 둠
  for (int p : {AIN1, AIN2, BIN1, BIN2}) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  ledcSetup(0, 20000, 10); ledcAttachPin(PWMA, 0);         // 20kHz PWM, 10비트
  ledcSetup(1, 20000, 10); ledcAttachPin(PWMB, 1);
  pinMode(DOCK_IN, INPUT_PULLDOWN);   // 접점 회로 전에도 0으로 읽힘. 외부 10k와 같이 써도 닿으면 약 2.9V(HIGH)
  for (int p : {ENC_LA, ENC_LB, ENC_RA, ENC_RB}) pinMode(p, INPUT_PULLUP);
  setupEncoder(PCNT_UNIT_0, ENC_LA, ENC_LB); setupEncoder(PCNT_UNIT_1, ENC_RA, ENC_RB);
  analogSetPinAttenuation(BATT_PIN, ADC_11db);             // 약 2.5V까지 직선 구간

  Serial.begin(SERIAL_BAUD);
#ifndef NO_MICROROS
  set_microros_serial_transports(Serial);
  initMessages();
#endif

  // motor 태스크가 1초 멈추면 재시작 → 모터 꺼짐. 단, 재시작 전 오류 처리(코어 덤프 저장)하는 동안에도
  // PWM이 마지막 값으로 남아 있어서 실제로는 1초보다 조금 더 걸림(리뷰 지적, 시간 미측정)
  esp_task_wdt_init(1, true);
  xTaskCreatePinnedToCore(taskMotor, "motor", 4096, NULL, 5, NULL, 1);
  xTaskCreatePinnedToCore(taskWatchdog, "wdg", 2048, NULL, 4, NULL, 1);
  xTaskCreatePinnedToCore(taskImu, "imu", 4096, NULL, 3, NULL, 1);           // Wire 사용, 3KB는 빠듯할 수 있음
  xTaskCreatePinnedToCore(taskComm, "comm", 12288, NULL, 2, NULL, 0);
  digitalWrite(STBY, HIGH);   // 초안 그대로: 시작은 estop=true라 목표 0
}

void loop() { vTaskDelay(portMAX_DELAY); }

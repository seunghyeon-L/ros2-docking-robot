// 자율 도킹 로봇 ESP32 펌웨어 (실행부) - 초안
// [12/10] 이 파일은 기록용. 지금 고치는 곳은 ../esp32_pio/src/main.cpp (PlatformIO판)
// 상태: 코드 작성 단계. ESP32 보드가 아직 도착하지 않아 실물에서 컴파일·업로드하지 않았다.
// 대상: ESP32 DevKitC WROOM-32D, Arduino-ESP32 코어 + micro_ros_arduino (설치 전)
// 핀맵: README 4-3 (예정)

#include <Arduino.h>
#include <Wire.h>
#include "driver/pcnt.h"          // 엔코더 하드웨어 카운터 (CPU 인터럽트 부하 없음)
#include "esp_task_wdt.h"         // 하드웨어(태스크) 워치독
#include <micro_ros_arduino.h>
#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <rclc/executor.h>
#include <geometry_msgs/msg/twist.h>
#include <nav_msgs/msg/odometry.h>
#include <std_msgs/msg/bool.h>

// ---------------- 핀 ----------------
const int PWMA = 27, AIN1 = 26, AIN2 = 25, PWMB = 14, BIN1 = 13, BIN2 = 33, STBY = 32;
const int ENC_LA = 16, ENC_LB = 17, ENC_RA = 18, ENC_RB = 19;
const int I2C_SDA = 21, I2C_SCL = 22;
const int DOCK_IN = 23;           // 도킹 접점 (직렬 1k + 외부 10k 풀다운, 시뮬레이션 추천)

// ---------------- 상수 ----------------
const float WHEEL_R = 0.0325f;    // 바퀴 반지름 [m] (가정, 실측 예정)
const float TRACK = 0.13f;        // 바퀴 간격 [m] (가정)
const int   CPR = 2520;           // 바퀴 1바퀴 카운트 (모터축 7펄스 가정, 실측 예정)
const float V_FULL = 0.58f;       // 100% 출력 정속 [m/s] (시뮬레이션)
const float KP = 1.2f, KI = 12.0f;// 시뮬레이션 초안 게인
const float DU_MAX = 0.05f;       // 10ms당 출력 변화 최대 5% (0.2초에 0→100%)
const uint32_t CMD_TIMEOUT_MS = 200;  // 통신 워치독: 명령이 0.2초 끊기면 정지

// ---------------- 공유 상태 ----------------
volatile float tgt_v = 0, tgt_w = 0;      // /cmd_vel 목표 (Pi에서)
volatile uint32_t last_cmd_ms = 0;
volatile bool estop = true;               // 시작은 정지 상태
SemaphoreHandle_t mtx;

struct Wheel { pcnt_unit_t unit; int pwm, in1, in2, ch; long last; float integ, u, v; };
Wheel L = {PCNT_UNIT_0, PWMA, AIN1, AIN2, 0, 0, 0, 0, 0};
Wheel R = {PCNT_UNIT_1, PWMB, BIN1, BIN2, 1, 0, 0, 0, 0};
volatile long odom_cnt_l = 0, odom_cnt_r = 0;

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

void pidStep(Wheel &w, float vt, float dt) {
  int16_t c; pcnt_get_counter_value(w.unit, &c); pcnt_counter_clear(w.unit);
  w.v = c / (float)CPR * 2 * PI * WHEEL_R / dt;               // 측정 속도
  float e = vt - w.v;
  float integ_try = constrain(w.integ + e * dt, -0.5f, 0.5f);
  float u_raw = vt / V_FULL + KP * e + KI * integ_try;          // 피드포워드 + PI
  float u_new = constrain(u_raw, -1.0f, 1.0f);
  u_new = constrain(u_new, w.u - DU_MAX, w.u + DU_MAX);         // 출력 변화율 제한
  if (fabsf(u_new - u_raw) < 1e-6f) w.integ = integ_try;        // 제한 중엔 적분 멈춤(와인드업 방지)
  w.u = u_new; drive(w, w.u);
  if (&w == &L) odom_cnt_l += c; else odom_cnt_r += c;
}

// ---------------- 태스크 ----------------
void taskMotor(void *) {                 // 100Hz, 우선순위 가장 높음
  esp_task_wdt_add(NULL);
  TickType_t t0 = xTaskGetTickCount();
  for (;;) {
    float v = tgt_v, w = tgt_w;
    if (estop) { v = 0; w = 0; }
    float vl = v - w * TRACK / 2, vr = v + w * TRACK / 2;   // 차동 구동 역기구학
    pidStep(L, vl, 0.01f); pidStep(R, vr, 0.01f);
    esp_task_wdt_reset();
    vTaskDelayUntil(&t0, pdMS_TO_TICKS(10));
  }
}

void taskWatchdog(void *) {              // 0.05초마다 통신 감시
  for (;;) {
    bool lost = (millis() - last_cmd_ms) > CMD_TIMEOUT_MS;
    if (lost && !estop) { estop = true; }  // 정지: 목표 0 → 변화율 제한으로 부드럽게 멈춤
    vTaskDelay(pdMS_TO_TICKS(50));
  }
}

void taskImu(void *) {                   // 50~100Hz, GY-521 자이로 z 읽기 (생략: Wire 레지스터 읽기)
  for (;;) { /* MPU-6050 0x47 GYRO_ZOUT 읽어 yaw rate 저장 */ vTaskDelay(pdMS_TO_TICKS(10)); }
}

// ---------------- micro-ROS ----------------
rcl_subscription_t sub_cmd; rcl_publisher_t pub_odom, pub_dock;
geometry_msgs__msg__Twist cmd_msg; nav_msgs__msg__Odometry odom_msg; std_msgs__msg__Bool dock_msg;
rclc_executor_t exec; rclc_support_t support; rcl_allocator_t alloc; rcl_node_t node;

void onCmd(const void *m) {
  auto *t = (const geometry_msgs__msg__Twist *)m;
  tgt_v = t->linear.x; tgt_w = t->angular.z;
  last_cmd_ms = millis(); estop = false;
}

void taskComm(void *) {                  // 보통 우선순위: 명령 받기, /odom·접점 상태 보내기
  for (;;) {
    rclc_executor_spin_some(&exec, RCL_MS_TO_NS(5));
    dock_msg.data = digitalRead(DOCK_IN);
    rcl_publish(&pub_dock, &dock_msg, NULL);
    // odom_msg 채우기: odom_cnt_l/r로 위치 적분 (생략)
    rcl_publish(&pub_odom, &odom_msg, NULL);
    vTaskDelay(pdMS_TO_TICKS(20));
  }
}

void setup() {
  pinMode(STBY, OUTPUT); digitalWrite(STBY, LOW);         // 부팅 중 모터 꺼 둠
  for (int p : {AIN1, AIN2, BIN1, BIN2}) pinMode(p, OUTPUT);
  ledcSetup(0, 20000, 10); ledcAttachPin(PWMA, 0);         // 20kHz PWM
  ledcSetup(1, 20000, 10); ledcAttachPin(PWMB, 1);
  pinMode(DOCK_IN, INPUT);
  for (int p : {ENC_LA, ENC_LB, ENC_RA, ENC_RB}) pinMode(p, INPUT_PULLUP);
  setupEncoder(PCNT_UNIT_0, ENC_LA, ENC_LB); setupEncoder(PCNT_UNIT_1, ENC_RA, ENC_RB);
  Wire.begin(I2C_SDA, I2C_SCL);
  set_microros_transports();                               // USB 시리얼
  alloc = rcl_get_default_allocator();
  rclc_support_init(&support, 0, NULL, &alloc);
  rclc_node_init_default(&node, "esp32_base", "", &support);
  rclc_subscription_init_default(&sub_cmd, &node, ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist), "cmd_vel");
  rclc_publisher_init_default(&pub_odom, &node, ROSIDL_GET_MSG_TYPE_SUPPORT(nav_msgs, msg, Odometry), "odom");
  rclc_publisher_init_default(&pub_dock, &node, ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Bool), "dock_contact");
  rclc_executor_init(&exec, &support.context, 1, &alloc);
  rclc_executor_add_subscription(&exec, &sub_cmd, &cmd_msg, &onCmd, ON_NEW_DATA);
  esp_task_wdt_init(1, true);                              // 1초 멈추면 재시작 → 모터 꺼짐
  mtx = xSemaphoreCreateMutex();
  xTaskCreatePinnedToCore(taskMotor, "motor", 4096, NULL, 5, NULL, 1);
  xTaskCreatePinnedToCore(taskWatchdog, "wdg", 2048, NULL, 4, NULL, 1);
  xTaskCreatePinnedToCore(taskImu, "imu", 3072, NULL, 3, NULL, 1);
  xTaskCreatePinnedToCore(taskComm, "comm", 8192, NULL, 2, NULL, 0);
  digitalWrite(STBY, HIGH);
}

void loop() { vTaskDelay(portMAX_DELAY); }

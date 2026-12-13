// 호스트(PC)에서 펌웨어 main.cpp의 motor·imu 태스크를 그대로 돌려 보는 시험 (12/12)
//
// 왜: 모터를 연결하기 전에 정지·STBY·/motor_test·폭주 감지·dir/enc가 계산대로 움직이는지 보려고.
// 어떻게: main.cpp를 NO_MICROROS로 이 파일 안에 넣고(#include FW_SRC), Arduino·ESP-IDF 함수는 stubs/의
//   가짜로 바꾼다. vTaskDelayUntil이 불릴 때마다 시간을 1ms씩 넘기며 아래 모터 모형을 돌리고,
//   "Pi" 역할(정해진 시각에 setCommand / setRawCommand 호출)을 한다. 펌웨어 코드는 고치지 않고 그대로 씀.
// 실행: test_host/run_tests.sh (WSL Ubuntu, g++).
//
// 모터 모형 (가정값, 실측 아님):
//   - 1차 지연 τ = 80ms, 데드밴드 15% (|출력| ≤ 0.15면 안 돎), 100% 출력에서 0.58m/s (펌웨어 V_FULL과 같게)
//   - STBY LOW 또는 IN1=IN2=LOW면 출력 0으로 보고 같은 τ로 느려짐 (실제 관성 정지는 더 길 수 있음)
//   - 손으로 밀기 = 그동안 바퀴 속도를 정해진 값으로 고정. 막힘 = 속도 0. 엔코더 빠짐 = 카운트 0
//   - 엔코더는 펌웨어의 M_PER_COUNT(CPR 2520 가정)로 카운트를 만든다
// FW_OLD로 빌드하면 12/12 수정 전 펌웨어(커밋 7ce6cde)를 같은 모형으로 돌려 "전에는 어땠는지"를 보여 줌.
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <string>
#include <vector>
#include "Arduino.h"
#include "Wire.h"
#include "esp_task_wdt.h"
#include "esp_log.h"
#include "driver/pcnt.h"

#ifndef FW_SRC
#error "FW_SRC (main.cpp 경로)를 -D로 주세요. run_tests.sh 참고"
#endif
#include FW_SRC

// ---------------- 가짜 하드웨어 상태 ----------------
static uint32_t g_ms = 0;              // millis()
static int g_pin[64];                  // 디지털 출력
static uint32_t g_duty[2];             // ledc 채널 0(왼쪽), 1(오른쪽), 10비트
static int g_filter[2] = {-1, -1};     // PCNT 필터 값
static bool g_log_off = false, g_dbg_off = false;
static int g_delay5 = 0;               // vTaskDelay(5ms) 횟수 (IMU 영점 재는 반복)
static bool g_i2c_fail = false;        // true면 I2C가 전부 실패 (선 빠짐 흉내)
static uint32_t g_end = 0, g_t0 = 0;   // 시나리오 끝 시각, 시작 시각
static std::function<void(int)> g_pi;  // "Pi": 시작 뒤 t[ms]마다 불림
static std::function<void()> g_on_cycle;
struct SimDone {};

const double SIM_TAU = 0.08, SIM_DEAD = 0.15, SIM_VFULL = 0.58;   // 모터 모형 (가정)
struct Plant {
  int motor_sign, enc_sign;            // +출력 → 앞(+1)/뒤(-1),  앞으로 돎 → 카운트 +(+1)/-(-1)
  bool enc_dead, block_fwd, hand;      // 엔코더 빠짐, 앞으로 막힘(충전대), 손으로 밀기
  double hand_v, v, pos, frac;         // 손 속도, 실제 속도(앞 +), 실제 이동 거리, 카운트 소수점
  int pcnt;
};
static Plant g_pl[2];

static double applied(int side) {      // TB6612가 모터에 주는 출력 (-1..1)
  if (!g_pin[STBY]) return 0;
  int in1 = g_pin[side ? BIN1 : AIN1], in2 = g_pin[side ? BIN2 : AIN2];
  double duty = g_duty[side] / 1023.0;
  if (in1 && !in2) return duty;
  if (!in1 && in2) return -duty;
  return 0;
}

static void plantStep1ms() {
  const double h = 0.001;
  for (int i = 0; i < 2; i++) {
    Plant &p = g_pl[i];
    double d = applied(i);
    double mag = fabs(d) > SIM_DEAD ? (fabs(d) - SIM_DEAD) / (1 - SIM_DEAD) * SIM_VFULL : 0;
    double vss = p.motor_sign * (d > 0 ? mag : -mag);
    p.v += (vss - p.v) * h / SIM_TAU;
    if (p.hand) p.v = p.hand_v;
    if (p.block_fwd && p.v > 0) p.v = 0;
    p.pos += p.v * h;
    if (!p.enc_dead) {
      p.frac += p.enc_sign * p.v * h / M_PER_COUNT;
      int n = (int)p.frac; p.frac -= n; p.pcnt += n;
      if (p.pcnt > 32000) p.pcnt = 32000;
      if (p.pcnt < -32000) p.pcnt = -32000;
    }
  }
}

static void simAdvance(uint32_t to) {
  while (g_ms < to) {
    g_ms++;
    plantStep1ms();
    int t = (int)(g_ms - g_t0);
#ifdef FW_OLD
    // 옛 펌웨어의 taskWatchdog (50ms마다) 흉내
    if (t % 50 == 0 && !estop && (millis() - last_cmd_ms) > CMD_TIMEOUT_MS) estop = true;
#endif
    if (g_pi) g_pi(t);
  }
}

// ---------------- 가짜 Arduino / FreeRTOS / ESP-IDF ----------------
uint32_t millis() { return g_ms; }
void pinMode(int, int) {}
void digitalWrite(int pin, int val) { g_pin[pin] = val ? 1 : 0; }
int digitalRead(int pin) { return g_pin[pin]; }
void ledcSetup(int, double, int) {}
void ledcAttachPin(int, int) {}
void ledcWrite(int ch, uint32_t duty) { g_duty[ch] = duty; }
uint32_t analogReadMilliVolts(int) { return 0; }
void analogSetPinAttenuation(int, adc_attenuation_t) {}
TickType_t xTaskGetTickCount() { return g_ms; }
void vTaskDelay(TickType_t t) {
  if (t == 5) g_delay5++;
  simAdvance(g_ms + t);
  if (g_ms >= g_end) throw SimDone();
}
void vTaskDelayUntil(TickType_t *prev, TickType_t inc) {
  if (g_on_cycle) g_on_cycle();
  *prev += inc;
  simAdvance(*prev);
  if (g_ms >= g_end) throw SimDone();
}
int xTaskCreatePinnedToCore(TaskFunction_t, const char *, uint32_t, void *, int, void *, int) { return 1; }
HardwareSerialStub Serial;
void HardwareSerialStub::begin(uint32_t) {}
void HardwareSerialStub::setDebugOutput(bool on) { if (!on) g_dbg_off = true; }
esp_err_t esp_task_wdt_init(uint32_t, bool) { return 0; }
esp_err_t esp_task_wdt_add(void *) { return 0; }
esp_err_t esp_task_wdt_reset() { return 0; }
void esp_log_level_set(const char *tag, esp_log_level_t level) {
  if (strcmp(tag, "*") == 0 && level == ESP_LOG_NONE) g_log_off = true;
}
esp_err_t pcnt_unit_config(const pcnt_config_t *) { return 0; }
esp_err_t pcnt_set_filter_value(pcnt_unit_t u, uint16_t v) { g_filter[u] = v; return v > 1023 ? 1 : 0; }
esp_err_t pcnt_filter_enable(pcnt_unit_t) { return 0; }
esp_err_t pcnt_counter_clear(pcnt_unit_t u) { g_pl[u].pcnt = 0; return 0; }
esp_err_t pcnt_counter_resume(pcnt_unit_t) { return 0; }
esp_err_t pcnt_get_counter_value(pcnt_unit_t u, int16_t *v) { *v = (int16_t)g_pl[u].pcnt; return 0; }
// MPU-6050 흉내: 읽으면 14바이트 (자이로 z = 100 LSB 고정)
TwoWireStub Wire;
static int g_rd = 0;
void TwoWireStub::begin(int, int) {}
void TwoWireStub::setClock(uint32_t) {}
void TwoWireStub::beginTransmission(uint8_t) {}
size_t TwoWireStub::write(uint8_t) { return 1; }
uint8_t TwoWireStub::endTransmission(bool) { return g_i2c_fail ? 2 : 0; }
uint8_t TwoWireStub::requestFrom(uint8_t, uint8_t n) { g_rd = 0; return g_i2c_fail ? 0 : n; }
int TwoWireStub::read() { int i = g_rd++; return (i == 13) ? 100 : 0; }

// ---------------- 시나리오 실행 ----------------
struct Rec {
  int t; float uL, uR, iL, iR, mvL, mvR; int stby, es, flt;
  double pvL, pvR, posL, posR; long cL, cR;
};
static std::vector<Rec> g_log;

static void resetAll() {
  memset(g_pin, 0, sizeof g_pin); memset(g_duty, 0, sizeof g_duty);
  for (int i = 0; i < 2; i++) g_pl[i] = Plant{+1, +1, false, false, false, 0, 0, 0, 0, 0};
  estop = true; tgt_v = tgt_w = 0; last_cmd_ms = 0; snap = Snapshot{};
  L.integ = L.u = L.v = 0; R.integ = R.u = R.v = 0;
#ifndef FW_OLD
  raw_mode = false; raw_l = raw_r = 0;
  L.count = R.count = 0; L.slow = R.slow = 0;
  L.dir = L.enc = R.dir = R.enc = +1;   // 모형의 기본 배선이 정방향이라 +1로 맞춤. 실물 상수(L_DIR...)는 e6에서 확인 (12/13)
#endif
  g_ms = 1000; g_t0 = g_ms;            // ESP32가 켜지고 1초 뒤에 시작했다고 봄
}

static Rec record() {
  Rec r;
  r.t = (int)(g_ms - g_t0);
  r.uL = L.u; r.uR = R.u; r.iL = L.integ; r.iR = R.integ; r.mvL = L.v; r.mvR = R.v;
  r.stby = g_pin[STBY]; r.es = estop ? 1 : 0;
#ifndef FW_OLD
  r.flt = snap.fault ? 1 : 0; r.cL = L.count; r.cR = R.count;
#else
  r.flt = 0; r.cL = r.cR = 0;
#endif
  r.pvL = g_pl[0].v; r.pvR = g_pl[1].v; r.posL = g_pl[0].pos; r.posR = g_pl[1].pos;
  return r;
}

// plant: 모형 설정, pi: "Pi"가 보내는 명령, tweak: setup 뒤 펌웨어 값 바꾸기(dir/enc)
static const std::vector<Rec> &runMotor(int dur_ms, std::function<void()> plant,
                                        std::function<void(int)> pi, std::function<void()> tweak = nullptr) {
  resetAll();
  if (plant) plant();
  setup();
  if (tweak) tweak();
  g_log.clear();
  g_pi = pi; g_end = g_t0 + dur_ms;
  g_on_cycle = [] { g_log.push_back(record()); };
  try { taskMotor(nullptr); } catch (SimDone &) {}
  g_pi = nullptr; g_on_cycle = nullptr;
  return g_log;
}

static bool at(int t, int from, int to) { return t >= from && t <= to && (t - from) % 100 == 0; }   // 10Hz 발행
[[maybe_unused]] static const Rec &recAt(const std::vector<Rec> &lg, int t) {
  for (const Rec &r : lg) if (r.t >= t) return r;
  return lg.back();
}
// from 뒤로 pred가 끝까지 계속 맞는 첫 시각 (없으면 -1)
static int settleTime(const std::vector<Rec> &lg, int from, std::function<bool(const Rec &)> pred) {
  int t = -1;
  for (const Rec &r : lg) {
    if (r.t < from) continue;
    if (pred(r)) { if (t < 0) t = r.t; } else t = -1;
  }
  return t;
}
static int firstTime(const std::vector<Rec> &lg, int from, std::function<bool(const Rec &)> pred) {
  for (const Rec &r : lg) if (r.t >= from && pred(r)) return r.t;
  return -1;
}
static double meanV(const std::vector<Rec> &lg, int from, int to, bool left, bool measured) {
  double s = 0; int n = 0;
  for (const Rec &r : lg)
    if (r.t >= from && r.t < to) { s += measured ? (left ? r.mvL : r.mvR) : (left ? r.pvL : r.pvR); n++; }
  return n ? s / n : NAN;
}
static float maxAbsU(const std::vector<Rec> &lg) {
  float m = 0;
  for (const Rec &r : lg) m = fmaxf(m, fmaxf(fabsf(r.uL), fabsf(r.uR)));
  return m;
}
static bool everStby(const std::vector<Rec> &lg) { for (const Rec &r : lg) if (r.stby) return true; return false; }
[[maybe_unused]] static bool everFault(const std::vector<Rec> &lg) { for (const Rec &r : lg) if (r.flt) return true; return false; }

struct Row { std::string id, what, result; bool pass; };
static std::vector<Row> g_rows;
static void row(const char *id, const char *what, bool pass, const char *fmt, ...) __attribute__((format(printf, 4, 5)));
static void row(const char *id, const char *what, bool pass, const char *fmt, ...) {
  char buf[512]; va_list ap; va_start(ap, fmt); vsnprintf(buf, sizeof buf, fmt, ap); va_end(ap);
  g_rows.push_back(Row{id, what, buf, pass});
}

// 명령 보내기 (옛 펌웨어엔 /motor_test가 없음)
static void cmd(double v, double w) { setCommand(v, w); }
#ifndef FW_OLD
static void rawCmd(double l, double r) { setRawCommand(l, r); }
#endif

int main() {
#ifdef FW_OLD
  const char *ver = "수정 전 펌웨어 (커밋 7ce6cde, 참고용: 리뷰가 지적한 문제를 모형이 재현하는지)";
#else
  const char *ver = "새 펌웨어 (작업 폴더의 src/main.cpp)";
#endif
  printf("## %s\n\n", ver);
  printf("모터 모형(가정): 1차 지연 80ms, 데드밴드 15%%, 100%% = 0.58m/s, CPR %d, 10Hz 발행\n\n", CPR);

  // ---- 0. 켤 때 ----
  {
    const auto &lg = runMotor(1500, nullptr, nullptr);
    bool hi = everStby(lg);
#ifdef FW_OLD
    row("0", "켜고 명령 없음 1.5초: STBY", hi, "STBY %s, 최대 출력 %.2f", hi ? "HIGH (켜자마자 올라감)" : "계속 LOW", maxAbsU(lg));
#else
    row("0", "켜고 명령 없음 1.5초: STBY 계속 LOW, 출력 0", !hi && maxAbsU(lg) == 0, "STBY %s, 최대 출력 %.2f", hi ? "HIGH" : "계속 LOW", maxAbsU(lg));
    row("0b", "setup: ESP 로그 끔, 디버그 출력 끔, PCNT 필터 ≤ 1023",
        g_log_off && g_dbg_off && g_filter[0] == 1023 && g_filter[1] == 1023,
        "로그 끔 %s, setDebugOutput(false) %s, 필터 %d/%d", g_log_off ? "예" : "아니오", g_dbg_off ? "예" : "아니오", g_filter[0], g_filter[1]);
#endif
  }

  // ---- a. 엔코더 부호 반대 + 명령 없음 + 손으로 0.5초 밀기 ----
  {
    const auto &lg = runMotor(3000,
      [] { for (auto &p : g_pl) p.enc_sign = -1; },
      [](int t) { for (auto &p : g_pl) { p.hand = (t >= 500 && t < 1000); p.hand_v = 0.10; } });
    const Rec &e = lg.back();
#ifdef FW_OLD
    row("a", "엔코더 부호 반대, 명령 없이 손으로 0.5초 밀기 (리뷰: 출력이 100%까지)", fabsf(e.uL) > 0.9f,
        "끝 출력 u = %.2f/%.2f, STBY %d, 바퀴 %.2fm/s로 계속 돎 → 폭주 재현", e.uL, e.uR, e.stby, e.pvL);
#else
    row("a", "엔코더 부호 반대, 명령 없이 손으로 0.5초 밀기 → 출력 0, STBY LOW",
        e.uL == 0 && e.uR == 0 && !everStby(lg) && fabs(e.pvL) < 0.005,
        "최대 출력 %.2f, 끝 u %.2f/%.2f, STBY %s, 끝 바퀴 속도 %.3fm/s, 누적 카운트 %ld",
        maxAbsU(lg), e.uL, e.uR, everStby(lg) ? "한 번이라도 HIGH" : "계속 LOW", e.pvL, e.cL);
#endif
  }

  // ---- b. 충전대 밀착(앞으로 막힘) 0.05m/s → 명령 끊김 ----
  for (int push : {500, 2000}) {
    int last = 500 + push;
    const auto &lg = runMotor(last + 1500,
      [] { for (auto &p : g_pl) p.block_fwd = true; },
      [last](int t) { if (at(t, 500, last)) cmd(0.05, 0); });
    const Rec &e = lg.back();
    const char *id = push == 500 ? "b1" : "b2";
#ifdef FW_OLD
    row(id, push == 500 ? "충전대 밀착, 0.05m/s 0.5초 뒤 끊김 (README 2-1 계산 43%)" : "충전대 밀착, 0.05m/s 2초 뒤 끊김 (README 2-1 계산 85%)",
        e.uL > 0.3f, "끊긴 뒤 1.5초에도 출력 u = %.2f, STBY %d → 출력 남음 재현", e.uL, e.stby);
#else
    int t0 = settleTime(lg, last, [](const Rec &r) { return r.uL == 0 && r.uR == 0; });
    int ts = settleTime(lg, last, [](const Rec &r) { return r.stby == 0; });
    int tf = firstTime(lg, 0, [](const Rec &r) { return r.flt == 1; });
    char what[160];
    snprintf(what, sizeof what, "충전대 밀착(바퀴 못 돎), 0.05m/s %.1f초 뒤 끊김 → 출력 0, STBY LOW", push / 1000.0);
    bool ok = e.uL == 0 && e.uR == 0 && e.stby == 0 && t0 >= 0 && t0 - last <= 450;
    if (tf >= 0 && tf < last)              // 명령이 오는 중에 fault가 먼저 걸린 경우
      row(id, what, ok, "밀착한 채 %dms 밀자 fault → 그때 바로 출력 0·STBY LOW (명령이 오는 중이었음), 끊긴 뒤에도 0 유지",
          tf - 500);
    else
      row(id, what, ok, "마지막 명령 뒤 출력 0까지 %dms, STBY LOW까지 %dms, fault %s",
          t0 - last, ts - last, tf >= 0 ? "끊긴 뒤 걸림" : "안 걸림");
#endif
  }

  // ---- b3. dock_controller 흐름: 밀착 → 0 명령을 계속 보냄(docked_stop_sec) → 끊김 ----
  // 12/12 결정: 0 명령도 정지 경로 → 0 명령을 받는 동안 출력 0, STBY LOW여야 함
  {
    const auto &lg = runMotor(4500,
      [] { for (auto &p : g_pl) p.block_fwd = true; },
      [](int t) { if (at(t, 500, 1000)) cmd(0.05, 0); if (at(t, 1100, 3000)) cmd(0, 0); });
    const Rec &m = recAt(lg, 2900), &e = lg.back();
#ifdef FW_OLD
    row("b3", "충전대 밀착 0.5초 → 0 명령 2초 → 끊김", e.uL > 0.3f,
        "0 명령 중 u = %.2f, 끊긴 뒤 1.5초에도 u = %.2f, STBY %d", m.uL, e.uL, e.stby);
#else
    int t0 = settleTime(lg, 1100, [](const Rec &r) { return r.uL == 0 && r.uR == 0 && r.stby == 0; });
    row("b3", "충전대 밀착 0.5초 → 0 명령 2초(dock_controller 방식) → 끊김: 0 명령 뒤 0.3초 안에 출력 0·STBY LOW",
        t0 >= 0 && t0 - 1100 <= 300 && !everFault(lg) && m.uL == 0 && m.iL == 0 && m.stby == 0 && e.uL == 0 && e.stby == 0,
        "첫 0 명령 뒤 출력 0·STBY LOW까지 %dms (그 뒤 끝까지 유지), 0 명령 중 u = %.2f 적분 %.3f STBY %d, fault %s, 끝 STBY %d",
        t0 - 1100, m.uL, m.iL, m.stby, everFault(lg) ? "걸림" : "없음", e.stby);
#endif
  }

  // ---- b4. 밀착 → 0 명령 → 뒤로 빼기(-0.05m/s): 옛 적분 없이 깨끗하게 다시 시작하는지 ----
  // 옛 적분(+)이 남아 있으면 뒤로 빼라는 명령인데도 처음엔 충전대 쪽(+)으로 밂
  {
    const auto &lg = runMotor(3600,
      [] { for (auto &p : g_pl) p.block_fwd = true; },
      [](int t) { if (at(t, 500, 1000)) cmd(0.05, 0); if (at(t, 1100, 2000)) cmd(0, 0); if (at(t, 2100, 3500)) cmd(-0.05, 0); });
    float upos = 0, dumax = 0;                 // 뒤로 빼기 명령 뒤 가장 큰 + 출력, 한 주기 출력 변화 최대
    for (size_t i = 0; i < lg.size(); i++) {
      if (lg[i].t >= 2100) upos = fmaxf(upos, fmaxf(lg[i].uL, lg[i].uR));
      if (i) dumax = fmaxf(dumax, fmaxf(fabsf(lg[i].uL - lg[i - 1].uL), fabsf(lg[i].uR - lg[i - 1].uR)));
    }
    const Rec &z = recAt(lg, 2050), &s = recAt(lg, 2100), &e = lg.back();
    double mv = meanV(lg, 3000, 3500, true, false);
#ifdef FW_OLD
    (void)s; (void)e; (void)mv; (void)dumax;
    row("b4", "충전대 밀착 → 0 명령 → 뒤로 빼기 -0.05m/s (옛 적분이 남아 앞으로 밂)", upos > 0.05f,
        "0 명령 끝 u = %.2f 적분 %.3f / 뒤로 빼라는데 앞(+) 출력 최대 %.2f", z.uL, z.iL, upos);
#else
    row("b4", "충전대 밀착 → 0 명령 → 0이 아닌 명령(뒤로 빼기 -0.05m/s): 적분 0에서 깨끗하게 다시 시작",
        z.uL == 0 && z.iL == 0 && z.stby == 0 && fabsf(s.iL) <= 0.001f && upos <= 0 && dumax <= DU_MAX + 1e-6f
          && fabs(mv + 0.05) <= 0.005 && e.posL < s.posL && !everFault(lg),
        "0 명령 끝 u %.2f 적분 %.3f STBY %d / 다시 시작한 첫 주기 적분 %.4f, 그 뒤 앞(+) 출력 최대 %.2f, 한 주기 출력 변화 최대 %.3f(한계 %.2f), 뒤로 %.3fm/s, fault %s",
        z.uL, z.iL, z.stby, s.iL, upos, dumax, DU_MAX, mv, everFault(lg) ? "걸림" : "없음");
#endif
  }

  // ---- c. 명령이 오는 중 엔코더 이상 ----
  struct CCase { const char *id, *what; std::function<void()> plant; int limit; };
  std::vector<CCase> cc = {
    {"c1", "두 바퀴 엔코더 부호 반대, 0.1m/s 계속 → fault", [] { for (auto &p : g_pl) p.enc_sign = -1; }, 1000},
    {"c2", "두 바퀴 엔코더 선 빠짐(카운트 0), 0.1m/s 계속 → fault", [] { for (auto &p : g_pl) p.enc_dead = true; }, 1500},
    {"c3", "왼쪽만 엔코더 부호 반대, 0.1m/s 계속 → fault", [] { g_pl[0].enc_sign = -1; }, 1000},
  };
  for (auto &c : cc) {
    const auto &lg = runMotor(4000, c.plant, [](int t) { if (at(t, 500, 4000)) cmd(0.1, 0); });
#ifdef FW_OLD
    const Rec &e = lg.back();
    (void)c.limit;
    row(c.id, c.what, fabsf(e.uL) > 0.9f || fabsf(e.uR) > 0.9f,
        "3.5초 뒤 출력 u = %.2f/%.2f, STBY %d, 바퀴 %.2f/%.2fm/s → 안 멈춤(폭주 감지 없음)", e.uL, e.uR, e.stby, e.pvL, e.pvR);
#else
    int tf = firstTime(lg, 0, [](const Rec &r) { return r.flt == 1; });
    bool held = tf >= 0;
    for (const Rec &r : lg) if (tf >= 0 && r.t > tf && (r.uL != 0 || r.uR != 0 || r.stby)) held = false;
    double dist = fmax(fabs(recAt(lg, tf < 0 ? 4000 : tf).posL), fabs(recAt(lg, tf < 0 ? 4000 : tf).posR));
    row(c.id, c.what, held && tf - 500 <= c.limit,
        "첫 명령 뒤 %dms에 fault (기준 ≤ %dms), 그 뒤 명령이 계속 와도 u 0·STBY LOW 유지: %s, 그때까지 바퀴 이동 %.2fm",
        tf - 500, c.limit, held ? "예" : "아니오", dist);
#endif
  }

  // ---- e. 정상 부호에서 거짓 fault 없이 잘 따라가는지 ----
  {
    const auto &lg = runMotor(4500, nullptr, [](int t) { if (at(t, 500, 3500)) cmd(0.1, 0); });
    double mv = (meanV(lg, 2500, 3500, true, true) + meanV(lg, 2500, 3500, false, true)) / 2;
    int tes = firstTime(lg, 3500, [](const Rec &r) { return r.es == 1; });
    [[maybe_unused]] int t0 = settleTime(lg, 3500, [](const Rec &r) { return r.uL == 0 && r.uR == 0; });
    int tw = settleTime(lg, 3500, [](const Rec &r) { return fabs(r.pvL) < 0.005 && fabs(r.pvR) < 0.005; });
    const Rec &e = lg.back();
#ifdef FW_OLD
    row("e1", "정상 부호, 0.1m/s 3초 → 끊김 (정지 시작이 0.2초보다 늦고, 끝나도 STBY HIGH)", tes - 3500 > 210 || e.stby,
        "평균 %.3fm/s, 마지막 명령 뒤 정지 시작 %dms, 바퀴 멈춤 %dms, 끝 STBY %d", mv, tes - 3500, tw - 3500, e.stby);
#else
    row("e1", "정상 부호, 0.1m/s 3초 따라가기 → 끊김", !everFault(lg) && fabs(mv - 0.1) <= 0.005 && tes - 3500 <= 210 && e.uL == 0 && e.stby == 0,
        "평균 %.3fm/s (2.5~3.5초), fault %s, 마지막 명령 뒤 정지 시작 %dms, 출력 0 %dms, 바퀴 멈춤 %dms(모형), 끝 STBY %d",
        mv, everFault(lg) ? "걸림" : "없음", tes - 3500, t0 - 3500, tw - 3500, e.stby);
#endif
  }
  {
    const auto &lg = runMotor(3600, nullptr, [](int t) { if (at(t, 500, 2000)) cmd(0.3, 0); if (at(t, 2100, 3500)) cmd(-0.3, 0); });
    double mv = meanV(lg, 3000, 3500, true, true);
#ifndef FW_OLD
    row("e2", "정상 부호, +0.3 → -0.3m/s 급반전 (거짓 fault 없나)", !everFault(lg) && fabs(mv + 0.3) <= 0.015,
        "fault %s, 반전 뒤 평균 %.3fm/s", everFault(lg) ? "걸림" : "없음", mv);
#else
    (void)mv;
#endif
  }
  {
    const auto &lg = runMotor(3100, nullptr, [](int t) { if (at(t, 500, 3000)) cmd(0.58, 0); });
    double mv = meanV(lg, 2500, 3000, true, true);
#ifndef FW_OLD
    row("e3", "정상 부호, 최고 속도 0.58m/s (출력 100% 근처)", !everFault(lg) && mv > 0.5,
        "fault %s, 평균 %.3fm/s, 최대 출력 %.2f", everFault(lg) ? "걸림" : "없음", mv, maxAbsU(lg));
#else
    (void)mv;
#endif
  }
  {
    const auto &lg = runMotor(2600, nullptr, [](int t) { if (at(t, 500, 2500)) cmd(0, 4.0); });
#ifndef FW_OLD
    row("e4", "정상 부호, 제자리 회전 4rad/s (바퀴 ∓0.25m/s)", !everFault(lg),
        "fault %s, 왼쪽 %.3f / 오른쪽 %.3fm/s", everFault(lg) ? "걸림" : "없음",
        meanV(lg, 2000, 2500, true, true), meanV(lg, 2000, 2500, false, true));
#else
    (void)lg;
#endif
  }

#ifndef FW_OLD
  // ---- d. /motor_test ----
  {
    const auto &lg = runMotor(2500, nullptr, [](int t) { if (at(t, 500, 1500)) rawCmd(0.15, 0); });
    const Rec &m = recAt(lg, 1450);
    int t0 = settleTime(lg, 1500, [](const Rec &r) { return r.uL == 0 && r.uR == 0; });
    const Rec &e = lg.back();
    row("d1", "/motor_test x=0.15 1초 → 끊김: 출력 그대로 0.15, PI 끔, 끊기면 정지",
        fabsf(m.uL - 0.15f) < 1e-6f && m.uR == 0 && m.iL == 0 && m.stby == 1 && t0 - 1500 <= 260 && e.stby == 0 && !everFault(lg),
        "중간 u = %.3f/%.3f, 적분 %.3f, STBY %d / 마지막 명령 뒤 출력 0까지 %dms, 끝 STBY %d, fault %s (모형에선 0.15가 데드밴드라 바퀴 %.3fm/s)",
        m.uL, m.uR, m.iL, m.stby, t0 - 1500, e.stby, everFault(lg) ? "걸림" : "없음", m.pvL);
  }
  {
    const auto &lg = runMotor(1600, nullptr, [](int t) {
      if (at(t, 500, 1500)) rawCmd(0.9, -0.9);
      if (t == 1250) rawCmd(NAN, 0.1);             // 버려져야 함
    });
    const Rec &m = recAt(lg, 1450);
    row("d2", "/motor_test 큰 값(0.9, -0.9)은 ±RAW_U_MAX(0.5)로 자름, NaN은 버림",
        fabsf(m.uL - RAW_U_MAX) < 1e-6f && fabsf(m.uR + RAW_U_MAX) < 1e-6f && !everFault(lg),
        "u = %.3f/%.3f, fault %s", m.uL, m.uR, everFault(lg) ? "걸림" : "없음");
  }
  {
    const auto &lg = runMotor(3500, nullptr, [](int t) {
      if (at(t, 500, 1000)) rawCmd(0.2, 0.2);
      if (at(t, 1100, 2500)) cmd(0.1, 0);
      if (at(t, 2600, 3000)) rawCmd(0.2, 0.2);
    });
    const Rec &a = recAt(lg, 1050), &b = recAt(lg, 2450), &c = recAt(lg, 2950);
    double mv = meanV(lg, 2000, 2500, true, false);
    row("d3", "모드 바꾸기: /motor_test → /cmd_vel(PI 켜짐) → /motor_test(PI 꺼짐)",
        fabsf(a.uL - 0.2f) < 1e-6f && a.iL == 0 && b.iL != 0 && fabs(mv - 0.1) <= 0.01 && fabsf(c.uL - 0.2f) < 1e-6f && c.iL == 0,
        "1.05초 u %.2f 적분 %.3f / 2.45초 적분 %.4f, 실제 %.3fm/s / 2.95초 u %.2f 적분 %.3f",
        a.uL, a.iL, b.iL, mv, c.uL, c.iL);
  }
  {
    const auto &lg = runMotor(2000, [] { g_pl[0].enc_sign = -1; }, [](int t) { if (at(t, 500, 1500)) rawCmd(0.25, 0); });
    const Rec &e = lg.back();
    row("d4", "H-2 상황: 엔코더 부호 반대인 채 /motor_test 0.25 → fault 없이 카운트만 -로 보임",
        !everFault(lg) && e.cL < 0 && e.posL > 0 && e.uL == 0 && e.stby == 0,
        "fault %s, 바퀴 %.3fm 앞으로, 누적 카운트 %ld, 끝 u %.2f STBY %d", everFault(lg) ? "걸림" : "없음", e.posL, e.cL, e.uL, e.stby);
  }
  {
    const auto &lg = runMotor(2600, nullptr, [](int t) {
      if (at(t, 500, 1000)) rawCmd(0.2, 0.2);
      if (at(t, 1100, 2000)) rawCmd(0, 0);
      if (at(t, 2100, 2500)) rawCmd(0.2, 0.2);
    });
    int t0 = settleTime(lg, 1100, [](const Rec &r) { return r.t > 2000 || (r.uL == 0 && r.uR == 0 && r.stby == 0); });
    const Rec &z = recAt(lg, 1950), &b = recAt(lg, 2450);
    row("d5", "/motor_test (0, 0) → 정지 경로(출력 0, STBY LOW) → 다시 0.2",
        t0 >= 0 && t0 - 1100 <= 300 && z.uL == 0 && z.stby == 0 && z.es == 0 && fabsf(b.uL - 0.2f) < 1e-6f && b.stby == 1 && !everFault(lg),
        "(0,0) 뒤 출력 0·STBY LOW까지 %dms, 받는 중 [0]=%d / 다시 0.2: u %.2f STBY %d", t0 - 1100, z.es, b.uL, b.stby);
  }

  // ---- e5. dir/enc 표대로 고치면 4가지 배선 모두 "앞 = +"가 되는지 ----
  int combos[4][2] = {{+1, +1}, {+1, -1}, {-1, -1}, {-1, +1}};   // (모터 +출력 → 앞?, 앞으로 돌 때 카운트 +?) 실제 배선
  for (int k = 0; k < 4; k++) {
    int ms = combos[k][0], es = combos[k][1];
    auto plant = [ms, es] { for (auto &p : g_pl) { p.motor_sign = ms; p.enc_sign = es; } };
    // 1) 기본값(+1,+1) 펌웨어로 H-2: 왼쪽 u = +0.25
    const auto &l1 = runMotor(2000, plant, [](int t) { if (at(t, 500, 1500)) rawCmd(0.25, 0.25); });
    bool fwd = l1.back().posL > 0; long cnt = l1.back().cL;
    // 2) 맨 위 표대로 dir/enc 정하기
    int dir = fwd ? +1 : -1;
    int enc = (fwd == (cnt > 0)) ? +1 : -1;
    // 3) 그 값으로 0.1m/s 따라가기
    const auto &l2 = runMotor(3000, plant, [](int t) { if (at(t, 500, 3000)) cmd(0.1, 0); },
                              [dir, enc] { L.dir = R.dir = dir; L.enc = R.enc = enc; });
    double mv = meanV(l2, 2000, 3000, true, false);
    bool ok = !everFault(l2) && l2.back().posL > 0 && fabs(mv - 0.1) <= 0.01 && l2.back().cL > 0;
    char id[8], what[160];
    snprintf(id, sizeof id, "e5-%d", k + 1);
    snprintf(what, sizeof what, "배선 (모터 %s, 엔코더 %s): H-2로 본 것 → 표대로 dir/enc → 0.1m/s",
             ms > 0 ? "정방향" : "반대", es > 0 ? "정방향" : "반대");
    row(id, what, ok, "H-2: %s, 카운트 %+ld → dir %+d enc %+d → 실제 %.3fm/s 앞으로, 카운트 %+ld, fault %s",
        fwd ? "앞으로 돎" : "뒤로 돎", cnt, dir, enc, mv, l2.back().cL, everFault(l2) ? "걸림" : "없음");
  }

  // ---- e6. 지금 main.cpp에 적힌 실물 부호(L_DIR, L_ENC, R_DIR, R_ENC)로, 그 부호가 맞는 배선에서 잘 달리는지 (12/13) ----
  {
    auto plant = [] { g_pl[0].motor_sign = L_DIR; g_pl[0].enc_sign = L_ENC; g_pl[1].motor_sign = R_DIR; g_pl[1].enc_sign = R_ENC; };
    auto tweak = [] { L.dir = L_DIR; L.enc = L_ENC; R.dir = R_DIR; R.enc = R_ENC; };
    const auto &lg = runMotor(3000, plant, [](int t) { if (at(t, 500, 3000)) cmd(0.1, 0); }, tweak);
    double vl = meanV(lg, 2000, 3000, true, false), vr = meanV(lg, 2000, 3000, false, false);
    bool ok = !everFault(lg) && fabs(vl - 0.1) <= 0.01 && fabs(vr - 0.1) <= 0.01 && lg.back().cL > 0 && lg.back().cR > 0;
    row("e6", "main.cpp의 실물 부호 + 그에 맞는 배선 → 0.1m/s", ok, "L dir %+d enc %+d, R dir %+d enc %+d → 왼 %.3f 오 %.3fm/s, 카운트 %+ld %+ld",
        L_DIR, L_ENC, R_DIR, R_ENC, vl, vr, lg.back().cL, lg.back().cR);
  }
#endif

  // ---- imu. I2C가 잠깐 끊겼다 돌아와도 자이로 영점을 다시 재지 않는지 ----
  {
    resetAll(); g_delay5 = 0; g_i2c_fail = false;
    g_pi = [](int t) { g_i2c_fail = (t >= 2000 && t < 2050); };
    g_end = g_t0 + 5000; g_on_cycle = nullptr;
    try { taskImu(nullptr); } catch (SimDone &) {}
    g_pi = nullptr;
    int cal = g_delay5 / 100;
#ifdef FW_OLD
    row("imu", "I2C 50ms 끊김 → 다시 찾을 때 자이로 영점 다시 잼(달리는 중이면 틀린 영점)", cal >= 2,
        "영점 잰 횟수 %d, 끝 IMU 읽힘 %d", cal, imu.ok ? 1 : 0);
#else
    row("imu", "I2C 50ms 끊김 → 다시 찾아도 자이로 영점은 처음 한 번만", cal == 1 && imu.ok,
        "영점 잰 횟수 %d, 끝 IMU 읽힘 %d", cal, imu.ok ? 1 : 0);
#endif
  }

  // ---- 표 ----
#ifdef FW_OLD
  printf("| # | 상황 | 수정 전 결과 | 문제 재현 |\n|---|---|---|---|\n");
  for (auto &r : g_rows) printf("| %s | %s | %s | %s |\n", r.id.c_str(), r.what.c_str(), r.result.c_str(), r.pass ? "예" : "아니오");
  printf("\n");
  return 0;
#else
  int fails = 0;
  printf("| # | 상황 | 결과 | 판정 |\n|---|---|---|---|\n");
  for (auto &r : g_rows) {
    printf("| %s | %s | %s | %s |\n", r.id.c_str(), r.what.c_str(), r.result.c_str(), r.pass ? "통과" : "**실패**");
    if (!r.pass) fails++;
  }
  printf("\n통과 %d / %d\n\n", (int)g_rows.size() - fails, (int)g_rows.size());
  return fails ? 1 : 0;
#endif
}

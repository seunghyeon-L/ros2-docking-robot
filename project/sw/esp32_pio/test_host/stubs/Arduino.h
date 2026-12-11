// 호스트 시험용 가짜 Arduino.h (ESP32 Arduino 코어 2.x에서 main.cpp가 쓰는 것만)
#pragma once
#include <cstdint>
#include <cstddef>
#include <cmath>
#include <math.h>
#include <cstring>
#include <initializer_list>

#define PI 3.1415926535897932384626433832795
#define DEG_TO_RAD 0.017453292519943295769236907684886
#define constrain(amt,low,high) ((amt)<(low)?(low):((amt)>(high)?(high):(amt)))   // 코어 2.x와 같은 매크로
#define LOW 0
#define HIGH 1
#define INPUT 0x01
#define OUTPUT 0x03
#define INPUT_PULLUP 0x05
#define INPUT_PULLDOWN 0x09

typedef uint32_t TickType_t;
typedef int portMUX_TYPE;
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(m) ((void)(m))     // 시험은 한 스레드라 잠금이 필요 없음
#define portEXIT_CRITICAL(m) ((void)(m))
#define pdMS_TO_TICKS(ms) ((TickType_t)(ms))  // ESP32 Arduino: 1틱 = 1ms
#define portMAX_DELAY 0xffffffffu
typedef enum { ADC_0db, ADC_2_5db, ADC_6db, ADC_11db } adc_attenuation_t;
typedef void (*TaskFunction_t)(void *);

uint32_t millis();                            // ESP32에서 unsigned long = 32비트
void pinMode(int pin, int mode);
void digitalWrite(int pin, int val);
int digitalRead(int pin);
void ledcSetup(int ch, double freq, int bits);
void ledcAttachPin(int pin, int ch);
void ledcWrite(int ch, uint32_t duty);
uint32_t analogReadMilliVolts(int pin);
void analogSetPinAttenuation(int pin, adc_attenuation_t a);
TickType_t xTaskGetTickCount();
void vTaskDelay(TickType_t t);
void vTaskDelayUntil(TickType_t *prev, TickType_t inc);
int xTaskCreatePinnedToCore(TaskFunction_t f, const char *name, uint32_t stack, void *arg, int prio, void *handle, int core);

struct HardwareSerialStub { void begin(uint32_t baud); void setDebugOutput(bool on); };
extern HardwareSerialStub Serial;

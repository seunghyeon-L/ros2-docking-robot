// 호스트 시험용 가짜 Wire.h (MPU-6050 흉내는 sim_firmware_test.cpp)
#pragma once
#include <cstdint>
#include <cstddef>
struct TwoWireStub {
  void begin(int sda, int scl);
  void setClock(uint32_t hz);
  void beginTransmission(uint8_t addr);
  size_t write(uint8_t b);
  uint8_t endTransmission(bool stop = true);
  uint8_t requestFrom(uint8_t addr, uint8_t n);
  int read();
};
extern TwoWireStub Wire;

// 호스트 시험용 가짜 esp_task_wdt.h
#pragma once
#include <cstdint>
#include "esp_err_stub.h"
esp_err_t esp_task_wdt_init(uint32_t timeout_s, bool panic);
esp_err_t esp_task_wdt_add(void *task);
esp_err_t esp_task_wdt_reset();

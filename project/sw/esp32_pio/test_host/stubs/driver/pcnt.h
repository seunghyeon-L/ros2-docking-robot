// 호스트 시험용 가짜 driver/pcnt.h (ESP-IDF 4.4 모양). 카운트는 시험의 모터 모형이 넣음
#pragma once
#include <cstdint>
#include "../esp_err_stub.h"
typedef enum { PCNT_UNIT_0, PCNT_UNIT_1, PCNT_UNIT_MAX } pcnt_unit_t;
typedef enum { PCNT_CHANNEL_0, PCNT_CHANNEL_1 } pcnt_channel_t;
typedef enum { PCNT_COUNT_DIS, PCNT_COUNT_INC, PCNT_COUNT_DEC } pcnt_count_mode_t;
typedef enum { PCNT_MODE_KEEP, PCNT_MODE_REVERSE, PCNT_MODE_DISABLE } pcnt_ctrl_mode_t;
typedef struct {
  int pulse_gpio_num, ctrl_gpio_num;
  pcnt_ctrl_mode_t lctrl_mode, hctrl_mode;
  pcnt_count_mode_t pos_mode, neg_mode;
  int16_t counter_h_lim, counter_l_lim;
  pcnt_unit_t unit;
  pcnt_channel_t channel;
} pcnt_config_t;
esp_err_t pcnt_unit_config(const pcnt_config_t *c);
esp_err_t pcnt_set_filter_value(pcnt_unit_t u, uint16_t v);   // 실제 칩은 10비트(최대 1023)
esp_err_t pcnt_filter_enable(pcnt_unit_t u);
esp_err_t pcnt_counter_clear(pcnt_unit_t u);
esp_err_t pcnt_counter_resume(pcnt_unit_t u);
esp_err_t pcnt_get_counter_value(pcnt_unit_t u, int16_t *v);

#pragma once
#include <stdbool.h>
#include "esp_err.h"

/* One run holds at most 30 s at 1 kHz. The buffer (4 B per sample) is allocated once by
 * sampler_reserve(), which must be called early in app_main before Wi-Fi starts. */
#define SAMPLER_MAX_SAMPLES 30000
esp_err_t sampler_reserve(void);

typedef struct {
    int adc;            /* 1 -> ADC1 CH6 (GPIO34), 2 -> ADC2 CH8 (GPIO25) */
    int rate_hz;        /* must divide 1000 */
    int seconds;
    int core;           /* 0 or 1: core the sampling task is pinned to */
    int prio;           /* FreeRTOS priority of the sampling task */
    const char *label;
} sampler_cfg_t;

/* Runs one sampling run, then dumps it over the console as text:
 *   #BEGIN,key=value,...
 *   S,<delta_us>,<raw12>,<status>      status bit0 = ADC read error, bit1 = delta saturated
 *   #END,fail=..,sat=..
 * Returns ESP_OK on success. Does NOT print #OK/#ERR (the caller does). */
esp_err_t sampler_run_and_dump(const sampler_cfg_t *cfg, bool radio_on);

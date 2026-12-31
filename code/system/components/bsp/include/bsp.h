/* Thin hardware modules for the original ESP32. Each is exercised on the chip by
 * firmware/selftest. No decision logic lives here. */
#pragma once
#include "authority.h"
#include "codec.h"
#include "driver/gpio.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_err.h"

/* Serial console on UART0. */
void bsp_console_init(void);
/* Reads available bytes for at most timeout_ms; MORE means no complete line yet. */
codec_line_status_t bsp_console_poll(codec_line_t *line, uint32_t timeout_ms);
void bsp_console_print(void *unused, const char *line);
void bsp_console_drain(void);

/* Non-volatile storage. Nothing is ever erased automatically. */
bool bsp_store_init(void);
auth_load_t bsp_store_load(const char *space, uint8_t *blob, size_t cap, size_t *len);
bool bsp_store_save(const char *space, const uint8_t *blob, size_t len); /* one atomic blob */
bool bsp_store_erase(const char *space);
uint32_t bsp_store_next_boot(const char *space); /* persisted start counter; 0 on failure */

/* One output pulse timed by esp_timer. `ended` runs in the timer task. */
typedef void (*bsp_pulse_ended_fn)(void *arg);
bool bsp_actuator_init(gpio_num_t pin, bsp_pulse_ended_fn ended, void *arg);
bool bsp_actuator_start(uint32_t pulse_ms);

/* Records rising edges and pulse widths on one pin. */
#define BSP_OBS_MAX 32
bool bsp_observer_init(gpio_num_t pin, bool pull_down);
void bsp_observer_take(int *rises, int *level, int32_t widths_us[BSP_OBS_MAX], int *n);

/* One ADC channel, 12 bit, 12 dB attenuation. */
typedef struct {
    adc_oneshot_unit_handle_t unit;
    adc_channel_t channel;
} bsp_adc_t;
bool bsp_adc_init(bsp_adc_t *a, adc_unit_t unit, adc_channel_t channel);
int bsp_adc_read(bsp_adc_t *a); /* raw value, -1 on failure */

/* Starts the radio without connecting: the documented condition for hardware random numbers. */
bool bsp_radio_start(void);
bool bsp_radio_running(void);
int bsp_rng(void *unused, unsigned char *out, size_t n); /* mbedTLS f_rng form */

/* Experiment instrument: a full digital reset a set time after arming, from a timer interrupt. */
bool bsp_reset_init(void);
bool bsp_reset_arm(uint64_t delay_us);

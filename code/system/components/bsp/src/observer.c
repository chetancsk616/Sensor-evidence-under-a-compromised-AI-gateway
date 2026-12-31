#include "esp_attr.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "bsp.h"

static gpio_num_t s_pin;
static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;
static volatile int s_rises, s_widths;
static volatile int64_t s_rise_us;
static volatile int32_t s_width_us[BSP_OBS_MAX];

static void IRAM_ATTR edge_isr(void *arg)
{
    (void)arg;
    const int64_t now = esp_timer_get_time();
    const int level = gpio_get_level(s_pin);
    portENTER_CRITICAL_ISR(&s_mux);
    if (level) {
        s_rises++;
        s_rise_us = now;
    } else if (s_rise_us != 0) {
        if (s_widths < BSP_OBS_MAX) {
            s_width_us[s_widths++] = (int32_t)(now - s_rise_us);
        }
        s_rise_us = 0;
    }
    portEXIT_CRITICAL_ISR(&s_mux);
}

bool bsp_observer_init(gpio_num_t pin, bool pull_down)
{
    s_pin = pin;
    const esp_err_t svc = gpio_install_isr_service(0);
    if (svc != ESP_OK && svc != ESP_ERR_INVALID_STATE) {
        return false;
    }
    /* Direction is set separately so a self-test can watch a pin it also drives. */
    return (!pull_down || (gpio_reset_pin(pin) == ESP_OK && gpio_set_direction(pin, GPIO_MODE_INPUT) == ESP_OK &&
                           gpio_set_pull_mode(pin, GPIO_PULLDOWN_ONLY) == ESP_OK)) &&
           gpio_set_intr_type(pin, GPIO_INTR_ANYEDGE) == ESP_OK &&
           gpio_isr_handler_add(pin, edge_isr, NULL) == ESP_OK && gpio_intr_enable(pin) == ESP_OK;
}

void bsp_observer_take(int *rises, int *level, int32_t widths_us[BSP_OBS_MAX], int *n)
{
    portENTER_CRITICAL(&s_mux);
    *rises = s_rises;
    *n = s_widths;
    for (int i = 0; i < s_widths; i++) {
        widths_us[i] = s_width_us[i];
    }
    s_rises = 0;
    s_widths = 0;
    portEXIT_CRITICAL(&s_mux);
    *level = gpio_get_level(s_pin);
}

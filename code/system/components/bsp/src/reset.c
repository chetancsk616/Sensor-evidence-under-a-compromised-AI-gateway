#include "driver/gptimer.h"
#include "esp_attr.h"
#include "esp_rom_sys.h"
#include "bsp.h"

static gptimer_handle_t s_timer;

static bool IRAM_ATTR reset_now(gptimer_handle_t t, const gptimer_alarm_event_data_t *e, void *arg)
{
    (void)t;
    (void)e;
    (void)arg;
    esp_rom_software_reset_system();
    return false;
}

bool bsp_reset_init(void)
{
    const gptimer_config_t g = { .clk_src = GPTIMER_CLK_SRC_DEFAULT, .direction = GPTIMER_COUNT_UP,
                                 .resolution_hz = 1000000 };
    const gptimer_event_callbacks_t cb = { .on_alarm = reset_now };
    return gptimer_new_timer(&g, &s_timer) == ESP_OK && gptimer_register_event_callbacks(s_timer, &cb, NULL) == ESP_OK &&
           gptimer_enable(s_timer) == ESP_OK;
}

bool bsp_reset_arm(uint64_t delay_us)
{
    const gptimer_alarm_config_t alarm = { .alarm_count = delay_us };
    return delay_us > 0 && gptimer_set_raw_count(s_timer, 0) == ESP_OK &&
           gptimer_set_alarm_action(s_timer, &alarm) == ESP_OK && gptimer_start(s_timer) == ESP_OK;
}

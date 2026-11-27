#include "esp_event.h"
#include "esp_random.h"
#include "esp_wifi.h"
#include "bsp.h"

static bool s_running;

bool bsp_radio_start(void)
{
    const wifi_init_config_t w = WIFI_INIT_CONFIG_DEFAULT();
    const esp_err_t loop = esp_event_loop_create_default();
    s_running = (loop == ESP_OK || loop == ESP_ERR_INVALID_STATE) && esp_wifi_init(&w) == ESP_OK &&
                esp_wifi_set_storage(WIFI_STORAGE_RAM) == ESP_OK && esp_wifi_set_mode(WIFI_MODE_STA) == ESP_OK &&
                esp_wifi_start() == ESP_OK && esp_wifi_set_ps(WIFI_PS_NONE) == ESP_OK;
    return s_running;
}

bool bsp_radio_running(void)
{
    return s_running;
}

int bsp_rng(void *unused, unsigned char *out, size_t n)
{
    (void)unused;
    esp_fill_random(out, n);
    return 0;
}

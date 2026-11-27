#include "esp_timer.h"
#include "bsp.h"

static gpio_num_t s_pin;
static bsp_pulse_ended_fn s_ended;
static void *s_arg;
static esp_timer_handle_t s_off;

static void pulse_off(void *unused)
{
    (void)unused;
    gpio_set_level(s_pin, 0);
    if (s_ended != NULL) {
        s_ended(s_arg);
    }
}

bool bsp_actuator_init(gpio_num_t pin, bsp_pulse_ended_fn ended, void *arg)
{
    s_pin = pin;
    s_ended = ended;
    s_arg = arg;
    const esp_timer_create_args_t t = { .callback = pulse_off, .name = "pulse_off" };
    return gpio_reset_pin(pin) == ESP_OK && gpio_set_level(pin, 0) == ESP_OK &&
           gpio_set_direction(pin, GPIO_MODE_OUTPUT) == ESP_OK &&
           gpio_set_drive_capability(pin, GPIO_DRIVE_CAP_0) == ESP_OK && /* weakest drive: no resistor in the wire */
           (s_off != NULL || esp_timer_create(&t, &s_off) == ESP_OK);
}

bool bsp_actuator_start(uint32_t pulse_ms)
{
    if (gpio_set_level(s_pin, 1) != ESP_OK) {
        return false;
    }
    /* If the off timer cannot be armed, lower the pin at once: never leave it high. */
    if (esp_timer_start_once(s_off, (uint64_t)pulse_ms * 1000) != ESP_OK) {
        gpio_set_level(s_pin, 0);
        return false;
    }
    return true;
}

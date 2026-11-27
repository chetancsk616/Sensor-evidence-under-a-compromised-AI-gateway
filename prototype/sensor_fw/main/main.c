/*
 * Sensor node (board 2). See prototype/SPEC.md.
 *
 * Gateway-reachable command:
 *   read <nonce32hex>     -> signed evidence about the voltage on GPIO25
 * Test-harness commands (instrumentation, outside the attacker model):
 *   stim <0..255>         set the physical quantity (DAC on GPIO25)
 *   obs                   pulses seen on GPIO26 (the authority's actuation pin) since last obs
 *   info
 */
#include "proto_util.h"
#include "keys.h"

#include "freertos/task.h"
#include "driver/dac_oneshot.h"
#include "driver/gpio.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_attr.h"
#include "esp_mac.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "nvs.h"
#include "nvs_flash.h"

#define NODE_ID "sens01"
#define OBS_GPIO GPIO_NUM_26
#define SENSE_CHAN ADC_CHANNEL_8 /* ADC2, GPIO25: the same pad the DAC drives */
#define MAX_PULSES 32

static adc_oneshot_unit_handle_t s_adc;
static dac_oneshot_handle_t s_dac;
static uint32_t s_boot;
static uint32_t s_seq;
static int s_stim;

static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;
static volatile int s_rises, s_widths;
static volatile int64_t s_rise_us;
static volatile int32_t s_width_us[MAX_PULSES];

static void IRAM_ATTR edge_isr(void *arg)
{
    (void)arg;
    const int64_t now = esp_timer_get_time();
    const int level = gpio_get_level(OBS_GPIO);
    portENTER_CRITICAL_ISR(&s_mux);
    if (level) {
        s_rises++;
        s_rise_us = now;
    } else if (s_rise_us != 0) {
        if (s_widths < MAX_PULSES) {
            s_width_us[s_widths++] = (int32_t)(now - s_rise_us);
        }
        s_rise_us = 0;
    }
    portEXIT_CRITICAL_ISR(&s_mux);
}

static int adc_read_one(void)
{
    int raw = 0;
    return adc_oneshot_read(s_adc, SENSE_CHAN, &raw) == ESP_OK ? raw : -1;
}

static void cmd_read(const char *nonce)
{
    if (!is_hex(nonce, NONCE_HEX_LEN)) {
        printf("#ERR,bad nonce\n");
        return;
    }
    const int v = median15(adc_read_one);
    if (v < 0) {
        printf("#ERR,sensor read failed\n");
        return;
    }
    const uint64_t ctr = ((uint64_t)s_boot << 32) | ++s_seq;
    char body[128], tag[TAG_HEX_LEN + 1];
    snprintf(body, sizeof(body), "E1|%s|%llu|%s|%d", NODE_ID, (unsigned long long)ctr, nonce, v);
    const int64_t t0 = esp_timer_get_time();
    hmac_hex(K_SENSOR, body, tag);
    const int64_t sign_us = esp_timer_get_time() - t0;
    printf("EV,%s,%s,%lld\n#OK\n", body, tag, (long long)sign_us);
}

static void cmd_obs(void)
{
    int32_t w[MAX_PULSES];
    portENTER_CRITICAL(&s_mux);
    const int rises = s_rises, n = s_widths;
    for (int i = 0; i < n; i++) {
        w[i] = s_width_us[i];
    }
    s_rises = 0;
    s_widths = 0;
    portEXIT_CRITICAL(&s_mux);
    printf("OBS,count,%d\nOBS,level,%d\nOBS,widths,", rises, gpio_get_level(OBS_GPIO));
    for (int i = 0; i < n; i++) {
        printf("%s%ld", i ? ";" : "", (long)w[i]);
    }
    printf("\n#OK\n");
}

static void cmd_info(void)
{
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    printf("INFO,role,sensor\n");
    printf("INFO,idf_version,%s\n", esp_get_idf_version());
    printf("INFO,mac,%02x:%02x:%02x:%02x:%02x:%02x\n", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    printf("INFO,boot_count,%lu\n", (unsigned long)s_boot);
    printf("INFO,stim,%d\n", s_stim);
    printf("INFO,sense,%d\n", median15(adc_read_one));
    printf("#OK\n");
}

static void hardware_init(void)
{
    ESP_ERROR_CHECK(nvs_flash_init());
    nvs_handle_t h;
    ESP_ERROR_CHECK(nvs_open("sensor", NVS_READWRITE, &h));
    const esp_err_t r = nvs_get_u32(h, "boot", &s_boot);
    ESP_ERROR_CHECK(r == ESP_ERR_NVS_NOT_FOUND ? ESP_OK : r);
    s_boot++; /* keeps the evidence counter increasing across reboots */
    ESP_ERROR_CHECK(nvs_set_u32(h, "boot", s_boot));
    ESP_ERROR_CHECK(nvs_commit(h));
    nvs_close(h);

    const gpio_config_t obs = {
        .pin_bit_mask = 1ULL << OBS_GPIO,
        .mode = GPIO_MODE_INPUT,
        .pull_down_en = GPIO_PULLDOWN_ENABLE,
        .intr_type = GPIO_INTR_ANYEDGE,
    };
    ESP_ERROR_CHECK(gpio_config(&obs));
    ESP_ERROR_CHECK(gpio_install_isr_service(0));
    ESP_ERROR_CHECK(gpio_isr_handler_add(OBS_GPIO, edge_isr, NULL));

    /* ADC first, DAC second, so the DAC setting of the shared pad is applied last. */
    const adc_oneshot_unit_init_cfg_t u = { .unit_id = ADC_UNIT_2 };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&u, &s_adc));
    const adc_oneshot_chan_cfg_t ch = { .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12 };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, SENSE_CHAN, &ch));
    const dac_oneshot_config_t d = { .chan_id = DAC_CHAN_0 };
    ESP_ERROR_CHECK(dac_oneshot_new_channel(&d, &s_dac));
    ESP_ERROR_CHECK(dac_oneshot_output_voltage(s_dac, 0));
}

void app_main(void)
{
    console_init();
    ESP_ERROR_CHECK(hmac_selftest() ? ESP_OK : ESP_FAIL);
    hardware_init();
    printf("BOOT,ready\n");
    fflush(stdout);

    static char line[LINE_MAX_LEN];
    for (;;) {
        if (console_read_line(line, sizeof(line)) < 0) {
            printf("#ERR,line too long\n");
            fflush(stdout);
            continue;
        }
        char *argv[MAX_ARGS];
        const int argc = split_args(line, argv);
        uint64_t v;
        if (argc == 2 && strcmp(argv[0], "read") == 0) {
            cmd_read(argv[1]);
        } else if (argc == 2 && strcmp(argv[0], "stim") == 0 && parse_u64(argv[1], 255, &v)) {
            ESP_ERROR_CHECK(dac_oneshot_output_voltage(s_dac, (uint8_t)v));
            s_stim = (int)v;
            printf("#OK\n");
        } else if (argc == 1 && strcmp(argv[0], "obs") == 0) {
            cmd_obs();
        } else if (argc == 1 && strcmp(argv[0], "info") == 0) {
            cmd_info();
        } else if (argc == 1 && strcmp(argv[0], "restart") == 0) {
            printf("#OK\n");
            fflush(stdout);
            uart_wait_tx_idle_polling(UART_NUM_0);
            esp_restart();
        } else {
            printf("#ERR,unknown command\n");
        }
        fflush(stdout);
    }
}

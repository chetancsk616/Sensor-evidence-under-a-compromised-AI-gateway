/* Sensor node (board 2). Gateway-reachable: read <nonce>.
 * Test instrumentation: stim <0..255> (sets the physical quantity), obs (pulses seen on the
 * authority's actuation wire), suite <hmac|ecdsa>, sys, restart. */
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "driver/dac_oneshot.h"
#include "esp_mac.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "bsp.h"
#include "keyring.h"
#include "keys.h"
#include "shell.h"

#define NODE_ID "sens01"
#define OBS_GPIO GPIO_NUM_26
#define SENSE_UNIT ADC_UNIT_2
#define SENSE_CHAN ADC_CHANNEL_8 /* GPIO25: the same pad the DAC drives */

static sensor_node_t s_node;
static sensor_keys_t s_keys;
static bsp_adc_t s_adc;
static dac_oneshot_handle_t s_dac;
static int s_stim;

static int64_t p_now(void *c)
{
    (void)c;
    return esp_timer_get_time();
}

static int p_read(void *c)
{
    (void)c;
    return bsp_adc_read(&s_adc);
}

static bool p_sign(void *c, const char *body, char *tag, size_t cap)
{
    (void)c;
    return keyring_sign_ev(&s_keys, bsp_rng, NULL, body, tag, cap);
}

static void cmd_obs(void)
{
    int rises, level, n;
    int32_t w[BSP_OBS_MAX];
    bsp_observer_take(&rises, &level, w, &n);
    printf("OBS,count,%d\nOBS,level,%d\nOBS,widths,", rises, level);
    for (int i = 0; i < n; i++) {
        printf("%s%" PRId32, i ? ";" : "", w[i]);
    }
    printf("\n#OK\n");
}

static void cmd_sys(void)
{
    uint8_t mac[6] = { 0 };
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    printf("INFO,role,sensor\n");
    printf("INFO,idf_version,%s\n", esp_get_idf_version());
    printf("INFO,mac,%02x:%02x:%02x:%02x:%02x:%02x\n", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    printf("INFO,suite,%s\n", s_keys.suite == SUITE_ECDSA ? "ecdsa" : "hmac");
    printf("INFO,boot,%" PRIu32 "\n", s_node.boot);
    printf("INFO,stim,%d\n", s_stim);
    printf("INFO,sense,%d\n", policy_median(p_read, NULL, 15));
    printf("INFO,min_free_heap,%u\n", (unsigned)esp_get_minimum_free_heap_size());
    printf("INFO,stack_free_min,%u\n", (unsigned)uxTaskGetStackHighWaterMark(NULL));
    bsp_console_print(NULL, "#OK");
}

static void platform_command(char *line)
{
    char *argv[4];
    const int argc = codec_split_args(line, argv, 4);
    uint64_t v;
    suite_id_t suite;
    if (argc == 2 && strcmp(argv[0], "stim") == 0 && codec_parse_u64(argv[1], 255, &v)) {
        if (dac_oneshot_output_voltage(s_dac, (uint8_t)v) == ESP_OK) {
            s_stim = (int)v;
            bsp_console_print(NULL, "#OK");
        } else {
            bsp_console_print(NULL, "#ERR,dac failed");
        }
    } else if (argc == 1 && strcmp(argv[0], "obs") == 0) {
        cmd_obs();
    } else if (argc == 2 && strcmp(argv[0], "suite") == 0 && keyring_parse_suite(argv[1], &suite)) {
        s_keys.suite = suite;
        bsp_console_print(NULL, "#OK");
    } else if (argc == 1 && strcmp(argv[0], "sys") == 0) {
        cmd_sys();
    } else if (argc == 1 && strcmp(argv[0], "restart") == 0) {
        bsp_console_print(NULL, "#OK");
        bsp_console_drain();
        esp_restart();
    } else {
        bsp_console_print(NULL, "#ERR,unknown command");
    }
}

void app_main(void)
{
    bsp_console_init();
    ESP_ERROR_CHECK(suite_selftest() ? ESP_OK : ESP_FAIL);
    memcpy(s_keys.ev_hmac, K_EV_HMAC, sizeof(s_keys.ev_hmac));
    memcpy(s_keys.ev_priv, K_EV_PRIV, sizeof(s_keys.ev_priv));
    ESP_ERROR_CHECK(bsp_observer_init(OBS_GPIO, true) ? ESP_OK : ESP_FAIL);
    /* ADC first, DAC second, so the DAC setting of the shared pad is applied last. */
    ESP_ERROR_CHECK(bsp_adc_init(&s_adc, SENSE_UNIT, SENSE_CHAN) ? ESP_OK : ESP_FAIL);
    const dac_oneshot_config_t d = { .chan_id = DAC_CHAN_0 };
    ESP_ERROR_CHECK(dac_oneshot_new_channel(&d, &s_dac));
    ESP_ERROR_CHECK(dac_oneshot_output_voltage(s_dac, 0));

    /* Without a persisted, increasing boot number the evidence counter could repeat: stop. */
    const uint32_t boot = bsp_store_init() ? bsp_store_next_boot("sensor") : 0;
    const sensor_platform_t p = { .now_us = p_now, .read_sensor = p_read, .sign = p_sign };
    ESP_ERROR_CHECK(sensor_init(&s_node, NODE_ID, &p, boot) ? ESP_OK : ESP_FAIL);
    bsp_console_print(NULL, "BOOT,ready");

    static codec_line_t line;
    codec_line_reset(&line);
    for (;;) {
        const codec_line_status_t st = bsp_console_poll(&line, 100);
        if (st == CODEC_LINE_TOO_LONG) {
            bsp_console_print(NULL, "#ERR,line too long");
        } else if (st == CODEC_LINE_READY && !shell_sensor(&s_node, line.buf, bsp_console_print, NULL)) {
            platform_command(line.buf);
        }
    }
}

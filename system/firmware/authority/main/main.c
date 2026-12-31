/* Authority (board 1). Connects the portable core to the hardware modules.
 *
 * Platform commands, all test instrumentation outside the attacker model:
 *   suite <hmac|ecdsa> | sys | restart | resetat <us> | nvsbench <n> | screenbench <n>
 * Everything else is handled by shell_authority(). The screen (off by default) uses the model
 * compiled in for the current architecture and freshness, if there is one. */
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "esp_attr.h"
#include "esp_mac.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "bsp.h"
#include "keyring.h"
#include "keys.h"
#include "screen_model.h"
#include "shell.h"

#define SENSE_UNIT ADC_UNIT_1
#if CONFIG_IDF_TARGET_ESP32S3 /* an ESP32-S3 has no GPIO22-25 and no GPIO34 */
#define ACT_GPIO GPIO_NUM_5
#define SENSE_CHAN ADC_CHANNEL_3 /* GPIO4 */
#else
#define ACT_GPIO GPIO_NUM_25
#define SENSE_CHAN ADC_CHANNEL_6 /* GPIO34 */
#endif
#define STATE_SPACE "authority"
#define STAGE_MAGIC 0x5a17c0de

static authority_t s_auth;
static authority_keys_t s_keys;
static bsp_adc_t s_adc;
static screen_t s_screen;

/* Progress through the latest request, kept in RTC memory so it survives an injected reset. */
static RTC_NOINIT_ATTR uint32_t s_magic, s_stage, s_mask;
static uint32_t s_prev_stage, s_prev_mask;
static uint64_t s_reset_after_us; /* 0 = not armed */

static int64_t p_now(void *c)
{
    (void)c;
    return esp_timer_get_time();
}

static bool p_random(void *c, uint8_t *out, size_t n)
{
    /* No radio, no documented entropy: refuse to issue a challenge. */
    return bsp_radio_running() && bsp_rng(c, out, n) == 0;
}

static auth_load_t p_load(void *c, uint8_t *blob, size_t cap, size_t *len)
{
    (void)c;
    return bsp_store_load(STATE_SPACE, blob, cap, len);
}

static bool p_store(void *c, const uint8_t *blob, size_t len)
{
    (void)c;
    return bsp_store_save(STATE_SPACE, blob, len);
}

static bool p_erase(void *c)
{
    (void)c;
    return bsp_store_erase(STATE_SPACE);
}

static int p_read(void *c)
{
    (void)c;
    return bsp_adc_read(&s_adc);
}

static bool p_actuate(void *c, uint32_t ms)
{
    (void)c;
    return bsp_actuator_start(ms);
}

static bool p_verify_cmd(void *c, const char *body, const char *tag)
{
    (void)c;
    return keyring_verify_cmd(&s_keys, body, tag);
}

static bool p_verify_ev(void *c, const char *body, const char *tag)
{
    (void)c;
    return keyring_verify_ev(&s_keys, body, tag);
}

static bool p_sign_receipt(void *c, const char *body, char *tag, size_t cap)
{
    (void)c;
    return keyring_sign_receipt(&s_keys, body, tag, cap);
}

static void p_trace(void *c, auth_stage_t stage)
{
    (void)c;
    if (stage == STAGE_START) {
        s_mask = 0;
    }
    s_stage = (uint32_t)stage;
    s_mask |= 1u << stage;
}

static void on_pulse_end(void *arg)
{
    authority_pulse_ended((authority_t *)arg);
}

static void load_keys(void)
{
    memcpy(s_keys.op_hmac, K_OP_HMAC, sizeof(s_keys.op_hmac));
    memcpy(s_keys.ev_hmac, K_EV_HMAC, sizeof(s_keys.ev_hmac));
    memcpy(s_keys.receipt_hmac, K_RECEIPT_HMAC, sizeof(s_keys.receipt_hmac));
    memcpy(s_keys.op_pub, K_OP_PUB, sizeof(s_keys.op_pub));
    memcpy(s_keys.ev_pub, K_EV_PUB, sizeof(s_keys.ev_pub));
}

static void kv(const char *key, uint64_t v)
{
    printf("INFO,%s,%" PRIu64 "\n", key, v);
}

static void cmd_sys(void)
{
    uint8_t mac[6] = { 0 };
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    printf("INFO,idf_version,%s\n", esp_get_idf_version());
    printf("INFO,mac,%02x:%02x:%02x:%02x:%02x:%02x\n", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    printf("INFO,suite,%s\n", s_keys.suite == SUITE_ECDSA ? "ecdsa" : "hmac");
    kv("radio_started", bsp_radio_running() ? 1 : 0);
    kv("reset_reason", (uint64_t)esp_reset_reason());
    kv("prev_stage", s_prev_stage);
    kv("prev_stage_mask", s_prev_mask);
    kv("free_heap", esp_get_free_heap_size());
    kv("min_free_heap", esp_get_minimum_free_heap_size());
    kv("stack_free_min", uxTaskGetStackHighWaterMark(NULL));
    bsp_console_print(NULL, "#OK");
}

/* The compiled-in model for the current configuration, or NULL (features only). */
static void select_model(void)
{
    s_screen.model = NULL;
    for (size_t i = 0; i < sizeof(SCREEN_MODELS) / sizeof(SCREEN_MODELS[0]); i++) {
        if (SCREEN_MODELS[i].arch == (char)s_auth.cfg.arch && SCREEN_MODELS[i].fresh == (int)s_auth.cfg.fresh) {
            s_screen.model = (const screen_model_t *)(const void *)SCREEN_MODELS[i].words;
        }
    }
}

/* Times n scorings and classifications on a copy of the screen, so its history is untouched. */
static void cmd_screenbench(uint64_t n)
{
    static screen_t copy;
    if (s_screen.model == NULL) {
        bsp_console_print(NULL, "#ERR,no model");
        return;
    }
    copy = s_screen;
    screen_obs_t o = { .cmd_auth = true, .cmd_ctr = 1, .pulse_ms = 50, .ev_present = true, .ev_auth = true,
                       .ev_ctr = 1, .ev_has_ms = true, .ev_ms = 1, .value = 3000 };
    for (uint64_t i = 1; i <= n; i++) {
        o.t_us = (int64_t)i * 1000000;
        o.cmd_ctr = i * 1000;
        o.ev_ms = i * 997;
        o.ev_ctr = ((uint64_t)1 << 32) | i;
        const int64_t t0 = esp_timer_get_time();
        screen_score(&copy, &o);
        const int64_t t1 = esp_timer_get_time();
        screen_finish(&copy, &o, EV_OK);
        printf("BENCH,%" PRId64 ",%" PRId64 "\n", t1 - t0, esp_timer_get_time() - t1);
        if (i % 100 == 0) {
            vTaskDelay(1);
        }
    }
    printf("INFO,screen_state_bytes,%u\nINFO,screen_model_bytes,%u\n", (unsigned)sizeof(screen_t),
           (unsigned)sizeof(screen_model_t));
    bsp_console_print(NULL, "#OK");
}

/* Times n writes of a state record, in a separate namespace. */
static void cmd_nvsbench(uint64_t n)
{
    state_record_t r = { 0 };
    uint8_t blob[STATE_BLOB_LEN];
    bool ok = true;
    for (uint64_t i = 1; i <= n && ok; i++) {
        r.cmd_ctr = i;
        state_encode(&r, blob);
        const int64_t t0 = esp_timer_get_time();
        ok = bsp_store_save("bench", blob, sizeof(blob));
        printf("NVS,%" PRId64 "\n", esp_timer_get_time() - t0);
        if (i % 100 == 0) {
            vTaskDelay(1);
        }
    }
    bsp_console_print(NULL, ok ? "#OK" : "#ERR,store failed");
}

static void platform_command(char *line)
{
    char *argv[4];
    const int argc = codec_split_args(line, argv, 4);
    uint64_t v;
    suite_id_t suite;
    if (argc == 2 && strcmp(argv[0], "suite") == 0 && keyring_parse_suite(argv[1], &suite)) {
        s_keys.suite = suite;
        bsp_console_print(NULL, "#OK");
    } else if (argc == 1 && strcmp(argv[0], "sys") == 0) {
        cmd_sys();
    } else if (argc == 2 && strcmp(argv[0], "resetat") == 0 && codec_parse_u64(argv[1], 10000000, &v) && v > 0) {
        s_reset_after_us = v; /* the timer starts when the next req line has arrived */
        bsp_console_print(NULL, "#OK");
    } else if (argc == 2 && strcmp(argv[0], "nvsbench") == 0 && codec_parse_u64(argv[1], 100000, &v)) {
        cmd_nvsbench(v);
    } else if (argc == 2 && strcmp(argv[0], "screenbench") == 0 && codec_parse_u64(argv[1], 100000, &v)) {
        cmd_screenbench(v);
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
    const bool kept = s_magic == STAGE_MAGIC;
    s_prev_stage = kept ? s_stage : STAGE_IDLE;
    s_prev_mask = kept ? s_mask : 0;
    s_magic = STAGE_MAGIC;
    s_stage = STAGE_IDLE;
    s_mask = 0;

    bsp_console_init();
    ESP_ERROR_CHECK(suite_selftest() ? ESP_OK : ESP_FAIL);
    load_keys();
    ESP_ERROR_CHECK(bsp_actuator_init(ACT_GPIO, on_pulse_end, &s_auth) ? ESP_OK : ESP_FAIL);
    ESP_ERROR_CHECK(bsp_adc_init(&s_adc, SENSE_UNIT, SENSE_CHAN) ? ESP_OK : ESP_FAIL);
    ESP_ERROR_CHECK(bsp_reset_init() ? ESP_OK : ESP_FAIL);
    const bool stored = bsp_store_init();
    const uint32_t boot = stored ? bsp_store_next_boot("meta") : 0;
    bsp_radio_start(); /* on failure challenges are refused, see p_random */

    const authority_platform_t p = {
        .now_us = p_now, .random = p_random, .load = p_load, .store = p_store, .erase = p_erase,
        .read_sensor = p_read, .actuate = p_actuate, .verify_cmd = p_verify_cmd, .verify_ev = p_verify_ev,
        .sign_receipt = p_sign_receipt, .trace = p_trace,
    };
    authority_config_t cfg;
    authority_default_config(&cfg);
    const bool ready = authority_init(&s_auth, &cfg, &p, boot);
    screen_reset(&s_screen); /* off until the harness selects a mode */
    s_auth.screen = &s_screen;
    select_model();
    bsp_console_print(NULL, ready ? "BOOT,ready" : "BOOT,ready,state_unreadable");

    static codec_line_t line;
    codec_line_reset(&line);
    for (;;) {
        const codec_line_status_t st = bsp_console_poll(&line, 10);
        authority_poll(&s_auth);
        if (st == CODEC_LINE_TOO_LONG) {
            bsp_console_print(NULL, "#ERR,line too long");
        } else if (st == CODEC_LINE_READY) {
            if (s_reset_after_us != 0 && strncmp(line.buf, "req ", 4) == 0) {
                const uint64_t delay = s_reset_after_us;
                s_reset_after_us = 0;
                ESP_ERROR_CHECK(bsp_reset_arm(delay) ? ESP_OK : ESP_FAIL);
            }
            if (!shell_authority(&s_auth, line.buf, bsp_console_print, NULL)) {
                platform_command(line.buf);
            }
            select_model(); /* the configuration may have changed */
        }
    }
}

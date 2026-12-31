/*
 * Authority (board 1): decides whether a gateway-relayed request may drive the actuation pin.
 * See prototype/SPEC.md.
 *
 * Gateway-reachable commands:
 *   chal
 *   req <cmd_body> <cmd_tag> [<value>]                  (A with value, B without)
 *   req <cmd_body> <cmd_tag> <ev_body> <ev_tag>         (C)
 * Test-harness commands (instrumentation, outside the attacker model):
 *   mode <A|B|C> <0..3> | clear | window <ms> | info | restart
 * Extended-experiment build (see ../../SPEC_EXT.md); with the defaults it behaves like authority_fw:
 *   order <before|after>   persist freshness state before or after starting the pulse
 *   cooldown <ms>          rate-limit interval (default 500)
 *   resetat <us>           hard digital reset <us> after the next request starts
 *   nvsbench <n>           time n counter commits in a separate namespace
 */
#include "proto_util.h"
#include "keys.h"

#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_event.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "driver/gptimer.h"
#include "esp_attr.h"
#include "esp_rom_sys.h"

#define DEVICE_ID "auth01"
#define NODE_ID "sens01"
#define ACT_GPIO GPIO_NUM_25
#define SENSE_CHAN ADC_CHANNEL_6 /* GPIO34 */
#define HARD_MAX_PULSE_MS 200
#define COOLDOWN_MS 500
#define STAGE_MAGIC 0x5a17c0de

/* Progress through the latest request; RTC memory survives the injected reset. */
enum { ST_IDLE, ST_CMD_AUTH, ST_SENSOR, ST_POLICY, ST_COMMIT, ST_COMMITTED, ST_PIN_HIGH, ST_DONE };
static RTC_NOINIT_ATTR uint32_t s_stage_magic;
static RTC_NOINIT_ATTR uint32_t s_stage;
static RTC_NOINIT_ATTR uint32_t s_pin_set;
static RTC_NOINIT_ATTR uint32_t s_committed;
static uint32_t s_prev_stage, s_prev_pin, s_prev_commit;

static bool s_order_after;
static uint32_t s_cooldown_ms = COOLDOWN_MS;
static gptimer_handle_t s_reset_timer;
static uint64_t s_reset_after_us; /* 0 = not armed */
static int64_t s_mark[5];         /* command authenticated, sensor done, policy done, commit done, pin set */

static bool IRAM_ATTR reset_now(gptimer_handle_t t, const gptimer_alarm_event_data_t *e, void *arg)
{
    (void)t;
    (void)e;
    (void)arg;
    esp_rom_software_reset_system();
    return false;
}

static char s_arch = 'C';
static int s_fresh = 3;
static uint32_t s_window_ms = 2000;

static uint64_t s_ram_cmd, s_ram_ev; /* F1 */
static uint64_t s_nv_cmd, s_nv_ev;   /* F2, mirrors NVS */
static nvs_handle_t s_nvs;

static char s_chal[NONCE_HEX_LEN + 1]; /* F3 */
static bool s_chal_valid;
static int64_t s_chal_us;

static volatile bool s_pulsing;
static volatile int64_t s_last_end_us;
static esp_timer_handle_t s_off_timer;
static adc_oneshot_unit_handle_t s_adc;

static void pulse_off(void *arg)
{
    (void)arg;
    gpio_set_level(ACT_GPIO, 0);
    s_last_end_us = esp_timer_get_time();
    s_pulsing = false;
}

static int adc_read_one(void)
{
    int raw = 0;
    return adc_oneshot_read(s_adc, SENSE_CHAN, &raw) == ESP_OK ? raw : -1;
}

typedef struct {
    uint64_t ctr;
    const char *nonce;
    uint64_t pulse_ms, lo, hi;
} command_t;

/* Returns NULL if acceptable, else the rejection reason. `ctr_ok_*` select the stored counter. */
static const char *check_fresh(uint64_t ctr, const char *nonce, uint64_t ram_last, uint64_t nv_last,
                               const char *stale_reason)
{
    switch (s_fresh) {
    case 1:
        return ctr > ram_last ? NULL : stale_reason;
    case 2:
        return ctr > nv_last ? NULL : stale_reason;
    case 3:
        if (!s_chal_valid) {
            return "NO_CHAL";
        }
        if (esp_timer_get_time() - s_chal_us > (int64_t)s_window_ms * 1000) {
            return "CHAL_EXPIRED";
        }
        return strcmp(nonce, s_chal) == 0 ? NULL : stale_reason;
    default:
        return NULL;
    }
}

static const char *commit_state(uint64_t cmd_ctr, uint64_t ev_ctr, int64_t *nvs_us)
{
    s_stage = ST_COMMIT;
    if (s_fresh == 1) {
        s_ram_cmd = cmd_ctr;
        s_ram_ev = ev_ctr;
    } else if (s_fresh == 2) {
        const int64_t t0 = esp_timer_get_time();
        if (nvs_set_u64(s_nvs, "cmd", cmd_ctr) != ESP_OK || nvs_set_u64(s_nvs, "ev", ev_ctr) != ESP_OK ||
            nvs_commit(s_nvs) != ESP_OK) {
            return "NVS_FAIL";
        }
        *nvs_us = esp_timer_get_time() - t0;
        s_nv_cmd = cmd_ctr;
        s_nv_ev = ev_ctr;
    } else if (s_fresh == 3) {
        s_chal_valid = false;
    }
    s_committed = 1;
    s_stage = ST_COMMITTED;
    return NULL;
}

static const char *decide(int argc, char **argv, int *value_out, int64_t *nvs_us)
{
    const int want = s_arch == 'A' ? 4 : s_arch == 'B' ? 3 : 5;
    if (argc != want) {
        return "BAD_FORM";
    }

    /* 1. Operator command: authenticate first, parse second. */
    const char *cbody = argv[1];
    if (strlen(cbody) > 160 || !tag_ok(K_OP, cbody, argv[2])) {
        return "BAD_CMD_TAG";
    }
    char cbuf[161];
    strcpy(cbuf, cbody);
    char *c[7];
    command_t cmd;
    if (!split_fields(cbuf, c, 7) || strcmp(c[0], "C1") != 0 || !parse_u64(c[2], UINT64_MAX, &cmd.ctr) ||
        !is_hex(c[3], NONCE_HEX_LEN) || !parse_u64(c[4], 1000000, &cmd.pulse_ms) ||
        !parse_u64(c[5], 4095, &cmd.lo) || !parse_u64(c[6], 4095, &cmd.hi)) {
        return "BAD_CMD_FIELDS";
    }
    cmd.nonce = c[3];
    if (strcmp(c[1], DEVICE_ID) != 0) {
        return "WRONG_DEVICE";
    }
    const char *why = check_fresh(cmd.ctr, cmd.nonce, s_ram_cmd, s_nv_cmd, "STALE_CMD");
    if (why != NULL) {
        return why;
    }

    s_mark[0] = esp_timer_get_time();
    s_stage = ST_SENSOR;

    /* 2. Sensor value, according to the architecture. */
    uint64_t value = 0;
    uint64_t ev_ctr = 0;
    if (s_arch == 'A') {
        if (!parse_u64(argv[3], 4095, &value)) {
            return "BAD_VALUE";
        }
    } else if (s_arch == 'B') {
        const int v = median15(adc_read_one);
        if (v < 0) {
            return "SENSOR_FAIL";
        }
        value = (uint64_t)v;
    } else {
        const char *ebody = argv[3];
        if (strlen(ebody) > 160 || !tag_ok(K_SENSOR, ebody, argv[4])) {
            return "BAD_EV_TAG";
        }
        char ebuf[161];
        strcpy(ebuf, ebody);
        char *e[5];
        if (!split_fields(ebuf, e, 5) || strcmp(e[0], "E1") != 0 || !parse_u64(e[2], UINT64_MAX, &ev_ctr) ||
            !is_hex(e[3], NONCE_HEX_LEN) || !parse_u64(e[4], 4095, &value)) {
            return "BAD_EV_FIELDS";
        }
        if (strcmp(e[1], NODE_ID) != 0) {
            return "WRONG_NODE";
        }
        why = check_fresh(ev_ctr, e[3], s_ram_ev, s_nv_ev, "STALE_EV");
        if (why != NULL) {
            return why;
        }
    }
    *value_out = (int)value;
    s_mark[1] = esp_timer_get_time();
    s_stage = ST_POLICY;

    /* 3. Policy: sensor condition, hard bound, rate limit. */
    if (value < cmd.lo || value > cmd.hi) {
        return "CONDITION";
    }
    if (cmd.pulse_ms < 1 || cmd.pulse_ms > HARD_MAX_PULSE_MS) {
        return "OVER_LIMIT";
    }
    if (s_pulsing || esp_timer_get_time() - s_last_end_us < (int64_t)s_cooldown_ms * 1000) {
        return "RATE";
    }

    s_mark[2] = esp_timer_get_time();

    /* 4. Commit freshness state and act, in the configured order (default: commit first). */
    if (!s_order_after) {
        const char *err = commit_state(cmd.ctr, ev_ctr, nvs_us);
        if (err != NULL) {
            return err;
        }
        s_mark[3] = esp_timer_get_time();
        s_stage = ST_PIN_HIGH;
    }
    s_pulsing = true;
    gpio_set_level(ACT_GPIO, 1);
    s_pin_set = 1;
    s_mark[4] = esp_timer_get_time();
    ESP_ERROR_CHECK(esp_timer_start_once(s_off_timer, cmd.pulse_ms * 1000));
    if (s_order_after) {
        const char *err = commit_state(cmd.ctr, ev_ctr, nvs_us);
        if (err != NULL) {
            return err;
        }
        s_mark[3] = esp_timer_get_time();
    }
    s_stage = ST_DONE;
    return NULL;
}

static void cmd_req(int argc, char **argv)
{
    int value = -1;
    int64_t nvs_us = 0;
    memset(s_mark, 0, sizeof(s_mark));
    s_stage = ST_CMD_AUTH;
    s_pin_set = 0;
    s_committed = 0;
    if (s_reset_after_us != 0) {
        const gptimer_alarm_config_t alarm = { .alarm_count = s_reset_after_us };
        s_reset_after_us = 0;
        ESP_ERROR_CHECK(gptimer_set_raw_count(s_reset_timer, 0));
        ESP_ERROR_CHECK(gptimer_set_alarm_action(s_reset_timer, &alarm));
        ESP_ERROR_CHECK(gptimer_start(s_reset_timer));
    }
    const int64_t t0 = esp_timer_get_time();
    const char *why = decide(argc, argv, &value, &nvs_us);
    const int64_t proc_us = esp_timer_get_time() - t0;
    /* Microseconds from request start to the end of each stage; -1 if not reached. */
    printf("TIM");
    for (int i = 0; i < 5; i++) {
        printf(",%lld", s_mark[i] ? (long long)(s_mark[i] - t0) : -1LL);
    }
    printf("\n");
    printf("RES,%s,%s,%lld,%d,%lld\n#OK\n", why == NULL ? "ACCEPT" : "REJECT", why == NULL ? "OK" : why,
           (long long)proc_us, value, (long long)nvs_us);
}

static void cmd_chal(void)
{
    uint8_t r[NONCE_HEX_LEN / 2];
    esp_fill_random(r, sizeof(r));
    to_hex(r, sizeof(r), s_chal);
    s_chal_valid = true;
    s_chal_us = esp_timer_get_time();
    printf("CHAL,%s\n#OK\n", s_chal);
}

static void cmd_info(void)
{
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    wifi_mode_t m = WIFI_MODE_NULL;
    esp_wifi_get_mode(&m);
    printf("INFO,role,authority\n");
    printf("INFO,idf_version,%s\n", esp_get_idf_version());
    printf("INFO,mac,%02x:%02x:%02x:%02x:%02x:%02x\n", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    printf("INFO,arch,%c\n", s_arch);
    printf("INFO,fresh,%d\n", s_fresh);
    printf("INFO,window_ms,%lu\n", (unsigned long)s_window_ms);
    printf("INFO,hard_max_pulse_ms,%d\n", HARD_MAX_PULSE_MS);
    printf("INFO,cooldown_ms,%d\n", COOLDOWN_MS);
    printf("INFO,radio_started,%d\n", m != WIFI_MODE_NULL ? 1 : 0);
    printf("INFO,ram_cmd,%llu\n", (unsigned long long)s_ram_cmd);
    printf("INFO,nv_cmd,%llu\n", (unsigned long long)s_nv_cmd);
    printf("INFO,reset_reason,%d\n", (int)esp_reset_reason());
    printf("INFO,prev_stage,%lu\n", (unsigned long)s_prev_stage);
    printf("INFO,prev_pin_set,%lu\n", (unsigned long)s_prev_pin);
    printf("INFO,prev_committed,%lu\n", (unsigned long)s_prev_commit);
    printf("INFO,order,%s\n", s_order_after ? "after" : "before");
    printf("INFO,cooldown_now_ms,%lu\n", (unsigned long)s_cooldown_ms);
    printf("INFO,free_heap,%u\n", (unsigned)esp_get_free_heap_size());
    printf("INFO,min_free_heap,%u\n", (unsigned)esp_get_minimum_free_heap_size());
    printf("INFO,stack_free_min,%u\n", (unsigned)uxTaskGetStackHighWaterMark(NULL));
    printf("#OK\n");
}

static void hardware_init(void)
{
    ESP_ERROR_CHECK(gpio_reset_pin(ACT_GPIO));
    ESP_ERROR_CHECK(gpio_set_level(ACT_GPIO, 0));
    ESP_ERROR_CHECK(gpio_set_direction(ACT_GPIO, GPIO_MODE_OUTPUT));
    ESP_ERROR_CHECK(gpio_set_drive_capability(ACT_GPIO, GPIO_DRIVE_CAP_0));

    const esp_timer_create_args_t t = { .callback = pulse_off, .name = "pulse_off" };
    ESP_ERROR_CHECK(esp_timer_create(&t, &s_off_timer));

    esp_err_t r = nvs_flash_init();
    ESP_ERROR_CHECK(r); /* never auto-erase: that would silently reset the F2 counters */
    ESP_ERROR_CHECK(nvs_open("authority", NVS_READWRITE, &s_nvs));
    r = nvs_get_u64(s_nvs, "cmd", &s_nv_cmd);
    ESP_ERROR_CHECK(r == ESP_ERR_NVS_NOT_FOUND ? ESP_OK : r);
    r = nvs_get_u64(s_nvs, "ev", &s_nv_ev);
    ESP_ERROR_CHECK(r == ESP_ERR_NVS_NOT_FOUND ? ESP_OK : r);

    const adc_oneshot_unit_init_cfg_t u = { .unit_id = ADC_UNIT_1 };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&u, &s_adc));
    const adc_oneshot_chan_cfg_t ch = { .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12 };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, SENSE_CHAN, &ch));

    const gptimer_config_t g = { .clk_src = GPTIMER_CLK_SRC_DEFAULT, .direction = GPTIMER_COUNT_UP,
                                 .resolution_hz = 1000000 };
    ESP_ERROR_CHECK(gptimer_new_timer(&g, &s_reset_timer));
    const gptimer_event_callbacks_t cb = { .on_alarm = reset_now };
    ESP_ERROR_CHECK(gptimer_register_event_callbacks(s_reset_timer, &cb, NULL));
    ESP_ERROR_CHECK(gptimer_enable(s_reset_timer));

    /* Start the radio without connecting: documented condition for hardware-random output. */
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    const wifi_init_config_t w = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&w));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
}

void app_main(void)
{
    const bool kept = s_stage_magic == STAGE_MAGIC;
    s_prev_stage = kept ? s_stage : ST_IDLE;
    s_prev_pin = kept ? s_pin_set : 0;
    s_prev_commit = kept ? s_committed : 0;
    s_stage_magic = STAGE_MAGIC;
    s_stage = ST_IDLE;
    s_pin_set = 0;
    s_committed = 0;
    console_init();
    ESP_ERROR_CHECK(hmac_selftest() ? ESP_OK : ESP_FAIL);
    hardware_init();
    s_last_end_us = esp_timer_get_time(); /* the cooldown also applies from boot */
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
        if (argc <= 0) {
            printf("#ERR,bad arguments\n");
        } else if (strcmp(argv[0], "req") == 0) {
            cmd_req(argc, argv);
        } else if (strcmp(argv[0], "chal") == 0 && argc == 1) {
            cmd_chal();
        } else if (strcmp(argv[0], "info") == 0) {
            cmd_info();
        } else if (strcmp(argv[0], "mode") == 0 && argc == 3 && strlen(argv[1]) == 1 &&
                   strchr("ABC", argv[1][0]) != NULL && strlen(argv[2]) == 1 && argv[2][0] >= '0' &&
                   argv[2][0] <= '3') {
            s_arch = argv[1][0];
            s_fresh = argv[2][0] - '0';
            s_chal_valid = false;
            printf("#OK\n");
        } else if (strcmp(argv[0], "clear") == 0) {
            s_ram_cmd = s_ram_ev = s_nv_cmd = s_nv_ev = 0;
            s_chal_valid = false;
            const bool ok = nvs_erase_all(s_nvs) == ESP_OK && nvs_commit(s_nvs) == ESP_OK;
            printf(ok ? "#OK\n" : "#ERR,nvs clear failed\n");
        } else if (strcmp(argv[0], "window") == 0 && argc == 2) {
            uint64_t ms;
            if (parse_u64(argv[1], 600000, &ms)) {
                s_window_ms = (uint32_t)ms;
                printf("#OK\n");
            } else {
                printf("#ERR,bad window\n");
            }
        } else if (strcmp(argv[0], "order") == 0 && argc == 2 &&
                   (strcmp(argv[1], "before") == 0 || strcmp(argv[1], "after") == 0)) {
            s_order_after = argv[1][0] == 'a';
            printf("#OK\n");
        } else if (strcmp(argv[0], "cooldown") == 0 && argc == 2) {
            uint64_t ms;
            if (parse_u64(argv[1], 600000, &ms)) {
                s_cooldown_ms = (uint32_t)ms;
                printf("#OK\n");
            } else {
                printf("#ERR,bad cooldown\n");
            }
        } else if (strcmp(argv[0], "resetat") == 0 && argc == 2) {
            uint64_t us;
            if (parse_u64(argv[1], 10000000, &us) && us > 0) {
                s_reset_after_us = us;
                printf("#OK\n");
            } else {
                printf("#ERR,bad delay\n");
            }
        } else if (strcmp(argv[0], "nvsbench") == 0 && argc == 2) {
            uint64_t n;
            nvs_handle_t h;
            if (!parse_u64(argv[1], 100000, &n) || nvs_open("bench", NVS_READWRITE, &h) != ESP_OK) {
                printf("#ERR,bad count\n");
            } else {
                bool ok = true;
                for (uint64_t i = 1; i <= n && ok; i++) {
                    const int64_t t0 = esp_timer_get_time();
                    /* the same two 64-bit writes plus commit that the F2 path performs */
                    ok = nvs_set_u64(h, "cmd", i) == ESP_OK && nvs_set_u64(h, "ev", i) == ESP_OK &&
                         nvs_commit(h) == ESP_OK;
                    printf("NVS,%lld\n", (long long)(esp_timer_get_time() - t0));
                    if (i % 100 == 0) {
                        vTaskDelay(1);
                    }
                }
                nvs_close(h);
                printf(ok ? "#OK\n" : "#ERR,commit failed\n");
            }
        } else if (strcmp(argv[0], "restart") == 0) {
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

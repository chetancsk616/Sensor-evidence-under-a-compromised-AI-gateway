/*
 * Evidence-path pilot firmware (original ESP32, ESP-IDF v5.3.1).
 *
 * Line-based command shell over the USB-UART console (see CONFIG_ESP_CONSOLE_UART_BAUDRATE).
 * Every command ends with "#OK" or "#ERR,<reason>" so scripts can sync on it.
 *
 *   info
 *   wifi on <ssid> <password> | wifi off | wifi status
 *   sample <adc1|adc2> <rate_hz> <seconds> <core 0|1> <prio> <label>
 *   rng <n_words> <label>
 *   rngsrc <on|off>          bootloader_random_enable()/disable()
 *   bench <sha256|hmac|ecdsa> <iters>
 *   restart
 *
 * At boot, before anything else, the firmware prints 16 early esp_random()
 * words ("BOOT,rng_early,...") for the reset-predictability experiment (E3).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_system.h"
#include "esp_chip_info.h"
#include "esp_random.h"
#include "esp_mac.h"
#include "esp_heap_caps.h"
#include "esp_console.h"
#include "driver/uart.h"
#include "esp_err.h"
#include "bootloader_random.h"

#include "sampler.h"
#include "net.h"
#include "bench.h"

static bool s_blrnd_on;

static int fail(const char *msg)
{
    printf("#ERR,%s\n", msg);
    return 0;   /* console REPL treats non-zero as an error print; we report ourselves */
}

static int cmd_info(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    esp_chip_info_t ci;
    esp_chip_info(&ci);
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);

    printf("INFO,idf_version,%s\n", esp_get_idf_version());
    printf("INFO,chip_revision,%u\n", (unsigned)ci.revision);
    printf("INFO,cores,%d\n", ci.cores);
    printf("INFO,cpu_mhz,%d\n", CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ);
    printf("INFO,freertos_hz,%d\n", CONFIG_FREERTOS_HZ);
#ifdef CONFIG_ESP_WIFI_TASK_CORE_ID
    printf("INFO,wifi_task_core,%d\n", CONFIG_ESP_WIFI_TASK_CORE_ID);
#else
    printf("INFO,wifi_task_core,unknown\n");
#endif
    printf("INFO,mac,%02x:%02x:%02x:%02x:%02x:%02x\n", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    printf("INFO,free_heap,%u\n", (unsigned)esp_get_free_heap_size());
    printf("INFO,largest_block,%u\n", (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));
    printf("INFO,radio_on,%d\n", net_radio_on() ? 1 : 0);
    printf("INFO,bootloader_random_on,%d\n", s_blrnd_on ? 1 : 0);
    printf("#OK\n");
    return 0;
}

static int cmd_wifi(int argc, char **argv)
{
    if (argc >= 2 && strcmp(argv[1], "off") == 0) {
        net_wifi_off();
        printf("#OK\n");
    } else if (argc >= 2 && strcmp(argv[1], "status") == 0) {
        net_print_status();
        printf("#OK\n");
    } else if (argc >= 3 && strcmp(argv[1], "on") == 0) {
        if (s_blrnd_on) {
            return fail("disable rngsrc before starting Wi-Fi");
        }
        const char *pass = (argc >= 4) ? argv[3] : "";
        const esp_err_t r = net_wifi_on(argv[2], pass, 20000);
        if (r != ESP_OK) {
            printf("#ERR,wifi on failed: %s\n", esp_err_to_name(r));
            return 0;
        }
        net_print_status();
        printf("#OK\n");
    } else {
        return fail("usage: wifi on <ssid> <password> | wifi off | wifi status");
    }
    return 0;
}

static int cmd_sample(int argc, char **argv)
{
    if (argc != 7) {
        return fail("usage: sample <adc1|adc2> <rate_hz> <seconds> <core> <prio> <label>");
    }
    if (s_blrnd_on) {
        return fail("disable rngsrc before using the ADC");
    }
    sampler_cfg_t cfg = {
        .adc = (strcmp(argv[1], "adc1") == 0) ? 1 : (strcmp(argv[1], "adc2") == 0) ? 2 : 0,
        .rate_hz = atoi(argv[2]),
        .seconds = atoi(argv[3]),
        .core = atoi(argv[4]),
        .prio = atoi(argv[5]),
        .label = argv[6],
    };
    const esp_err_t r = sampler_run_and_dump(&cfg, net_radio_on());
    if (r != ESP_OK) {
        printf("#ERR,sample failed: %s\n", esp_err_to_name(r));
        return 0;
    }
    printf("#OK\n");
    return 0;
}

static int cmd_rng(int argc, char **argv)
{
    if (argc != 3) {
        return fail("usage: rng <n_words> <label>");
    }
    const int n = atoi(argv[1]);
    if (n < 1 || n > 100000) {
        return fail("n_words out of range");
    }
    printf("#BEGIN,label=%s,rng_words=%d,radio=%d,bootloader_random=%d\n",
           argv[2], n, net_radio_on() ? 1 : 0, s_blrnd_on ? 1 : 0);
    for (int i = 0; i < n; i++) {
        printf("R,%08lx\n", (unsigned long)esp_random());
    }
    printf("#END\n#OK\n");
    return 0;
}

static int cmd_rngsrc(int argc, char **argv)
{
    if (argc != 2) {
        return fail("usage: rngsrc <on|off>");
    }
    if (strcmp(argv[1], "on") == 0) {
        if (net_radio_on()) {
            return fail("radio is on; entropy source is already available");
        }
        bootloader_random_enable();
        s_blrnd_on = true;
    } else if (strcmp(argv[1], "off") == 0) {
        bootloader_random_disable();
        s_blrnd_on = false;
    } else {
        return fail("usage: rngsrc <on|off>");
    }
    printf("#OK\n");
    return 0;
}

static int cmd_bench(int argc, char **argv)
{
    if (argc != 3) {
        return fail("usage: bench <sha256|hmac|ecdsa> <iters>");
    }
    const esp_err_t r = bench_run(argv[1], atoi(argv[2]));
    if (r != ESP_OK) {
        printf("#ERR,bench failed: %s\n", esp_err_to_name(r));
        return 0;
    }
    printf("#OK\n");
    return 0;
}

static int cmd_restart(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    printf("#OK\n");
    fflush(stdout);
    esp_restart();
    return 0;
}

static void reg(const char *name, const char *help, esp_console_cmd_func_t fn)
{
    const esp_console_cmd_t c = { .command = name, .help = help, .hint = NULL, .func = fn };
    ESP_ERROR_CHECK(esp_console_cmd_register(&c));
}

void app_main(void)
{
    /* First thing: early RNG words, before Wi-Fi or any entropy source is enabled. */
    ESP_ERROR_CHECK(sampler_reserve());
    printf("BOOT,rng_early");
    for (int i = 0; i < 16; i++) {
        printf(",%08lx", (unsigned long)esp_random());
    }
    printf("\n");

    esp_console_repl_t *repl = NULL;
    esp_console_repl_config_t rc = ESP_CONSOLE_REPL_CONFIG_DEFAULT();
    rc.prompt = "pilot>";
    rc.max_cmdline_length = 256;
    esp_console_dev_uart_config_t uc = ESP_CONSOLE_DEV_UART_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_console_new_repl_uart(&uc, &rc, &repl));

    /* The IDF REPL puts the UART on the 1 MHz REF_TICK clock (for light-sleep wakeup), which
     * cannot divide down to a usable baud rate above ~115200 (garbled output). We never sleep,
     * so move the UART back to the default (APB) clock at the same settings. */
    {
        uart_config_t cfg = {
            .baud_rate = CONFIG_ESP_CONSOLE_UART_BAUDRATE,
            .data_bits = UART_DATA_8_BITS,
            .parity = UART_PARITY_DISABLE,
            .stop_bits = UART_STOP_BITS_1,
            .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
            .source_clk = UART_SCLK_DEFAULT,
        };
        ESP_ERROR_CHECK(uart_param_config(CONFIG_ESP_CONSOLE_UART_NUM, &cfg));
    }

    reg("info", "print build and runtime info", cmd_info);
    reg("wifi", "wifi on <ssid> <pass> | off | status", cmd_wifi);
    reg("sample", "sample <adc1|adc2> <rate> <sec> <core> <prio> <label>", cmd_sample);
    reg("rng", "rng <n_words> <label>", cmd_rng);
    reg("rngsrc", "rngsrc <on|off>", cmd_rngsrc);
    reg("bench", "bench <sha256|hmac|ecdsa> <iters>", cmd_bench);
    reg("restart", "software reset", cmd_restart);

    printf("BOOT,ready\n");
    ESP_ERROR_CHECK(esp_console_start_repl(repl));
}

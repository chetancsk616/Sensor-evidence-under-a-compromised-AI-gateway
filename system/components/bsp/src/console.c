#include <stdio.h>

#include "driver/uart.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "bsp.h"

/* A USB-serial bridge delivers data in 64-byte packets, and the host driver can hold a reply that
 * ends exactly on a packet boundary until more bytes arrive. So once the output has been quiet for a
 * moment, one blank line is sent. It goes out in its own short packet, and hosts ignore it. */
#define FLUSH_AFTER_US 5000

static bool s_unflushed;
static int64_t s_printed_at;

void bsp_console_init(void)
{
    const uart_config_t cfg = {
        .baud_rate = CONFIG_ESP_CONSOLE_UART_BAUDRATE,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 4096, 0, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_0, &cfg));
}

static void flush_if_quiet(void)
{
    if (s_unflushed && esp_timer_get_time() - s_printed_at >= FLUSH_AFTER_US) {
        s_unflushed = false;
        putchar('\n');
        fflush(stdout);
    }
}

codec_line_status_t bsp_console_poll(codec_line_t *line, uint32_t timeout_ms)
{
    const int64_t limit_us = (int64_t)timeout_ms * 1000;
    int64_t quiet_since = esp_timer_get_time();
    uint8_t c;
    do {
        flush_if_quiet();
        if (uart_read_bytes(UART_NUM_0, &c, 1, pdMS_TO_TICKS(10)) == 1) {
            const codec_line_status_t st = codec_line_feed(line, (char)c);
            if (st != CODEC_LINE_MORE) {
                return st;
            }
            quiet_since = esp_timer_get_time();
        }
    } while (esp_timer_get_time() - quiet_since < limit_us);
    return CODEC_LINE_MORE;
}

void bsp_console_print(void *unused, const char *line)
{
    (void)unused;
    puts(line);
    fflush(stdout);
    s_unflushed = true;
    s_printed_at = esp_timer_get_time();
}

void bsp_console_drain(void)
{
    fflush(stdout);
    uart_wait_tx_idle_polling(UART_NUM_0);
}

/* Small helpers shared by the authority and sensor-node firmware. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "driver/uart.h"
#include "esp_err.h"
#include "mbedtls/md.h"

#define LINE_MAX_LEN 600
#define MAX_ARGS 8
#define NONCE_HEX_LEN 32
#define TAG_HEX_LEN 64

static inline void console_init(void)
{
    const uart_config_t cfg = {
        .baud_rate = CONFIG_ESP_CONSOLE_UART_BAUDRATE,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 2048, 0, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_0, &cfg));
}

/* Blocks for one line. Returns its length, or -1 if it did not fit (and was discarded). */
static inline int console_read_line(char *buf, size_t n)
{
    size_t len = 0;
    bool overflow = false;
    for (;;) {
        uint8_t c;
        if (uart_read_bytes(UART_NUM_0, &c, 1, portMAX_DELAY) != 1) {
            continue;
        }
        if (c == '\n' || c == '\r') {
            if (len == 0 && !overflow) {
                continue;
            }
            buf[len] = '\0';
            return overflow ? -1 : (int)len;
        }
        if (len < n - 1) {
            buf[len++] = (char)c;
        } else {
            overflow = true;
        }
    }
}

/* Splits on single spaces. Returns the argument count, or -1 if there are too many. */
static inline int split_args(char *line, char **argv)
{
    int argc = 0;
    char *save = NULL;
    for (char *t = strtok_r(line, " ", &save); t != NULL; t = strtok_r(NULL, " ", &save)) {
        if (argc == MAX_ARGS) {
            return -1;
        }
        argv[argc++] = t;
    }
    return argc;
}

static inline void to_hex(const uint8_t *in, size_t n, char *out)
{
    for (size_t i = 0; i < n; i++) {
        sprintf(out + 2 * i, "%02x", in[i]);
    }
    out[2 * n] = '\0';
}

/* Exactly `len` lowercase hex characters. */
static inline bool is_hex(const char *s, size_t len)
{
    if (strlen(s) != len) {
        return false;
    }
    for (size_t i = 0; i < len; i++) {
        if (!((s[i] >= '0' && s[i] <= '9') || (s[i] >= 'a' && s[i] <= 'f'))) {
            return false;
        }
    }
    return true;
}

/* Digits only, no sign, no overflow, value <= max. */
static inline bool parse_u64(const char *s, uint64_t max, uint64_t *out)
{
    if (*s == '\0') {
        return false;
    }
    uint64_t v = 0;
    for (; *s; s++) {
        if (*s < '0' || *s > '9') {
            return false;
        }
        const uint64_t d = (uint64_t)(*s - '0');
        if (v > (UINT64_MAX - d) / 10) {
            return false;
        }
        v = v * 10 + d;
    }
    if (v > max) {
        return false;
    }
    *out = v;
    return true;
}

static inline void hmac_hex(const uint8_t key[32], const char *msg, char out[TAG_HEX_LEN + 1])
{
    uint8_t mac[32];
    ESP_ERROR_CHECK(mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), key, 32,
                                    (const uint8_t *)msg, strlen(msg), mac) == 0 ? ESP_OK : ESP_FAIL);
    to_hex(mac, sizeof(mac), out);
}

/* Constant-time comparison of the expected tag with the supplied one. */
static inline bool tag_ok(const uint8_t key[32], const char *msg, const char *tag)
{
    if (!is_hex(tag, TAG_HEX_LEN)) {
        return false;
    }
    char want[TAG_HEX_LEN + 1];
    hmac_hex(key, msg, want);
    volatile uint8_t diff = 0;
    for (int i = 0; i < TAG_HEX_LEN; i++) {
        diff |= (uint8_t)(want[i] ^ tag[i]);
    }
    return diff == 0;
}

/* RFC 4231 test case 2: proves the HMAC path works before any request is judged. */
static inline bool hmac_selftest(void)
{
    uint8_t mac[32];
    char hex[TAG_HEX_LEN + 1];
    const char *msg = "what do ya want for nothing?";
    if (mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), (const uint8_t *)"Jefe", 4,
                        (const uint8_t *)msg, strlen(msg), mac) != 0) {
        return false;
    }
    to_hex(mac, sizeof(mac), hex);
    return strcmp(hex, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843") == 0;
}

/* Splits a '|' separated body into exactly `want` non-empty fields (modifies buf). */
static inline bool split_fields(char *buf, char **f, int want)
{
    int n = 0;
    char *p = buf;
    for (;;) {
        if (n == want) {
            return false;
        }
        f[n++] = p;
        char *bar = strchr(p, '|');
        if (bar == NULL) {
            break;
        }
        *bar = '\0';
        p = bar + 1;
    }
    if (n != want) {
        return false;
    }
    for (int i = 0; i < n; i++) {
        if (f[i][0] == '\0') {
            return false;
        }
    }
    return true;
}

/* Median of 15 raw ADC readings supplied by `read_one` (returns <0 on failure). */
static inline int median15(int (*read_one)(void))
{
    int v[15];
    for (int i = 0; i < 15; i++) {
        const int x = read_one();
        if (x < 0) {
            return -1;
        }
        int j = i;
        while (j > 0 && v[j - 1] > x) {
            v[j] = v[j - 1];
            j--;
        }
        v[j] = x;
    }
    return v[7];
}

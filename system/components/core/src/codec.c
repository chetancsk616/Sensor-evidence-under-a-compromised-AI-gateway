#include "codec.h"

#include <string.h>

static const char *const REASONS[EV_REASON_COUNT] = {
    "OK",           "BAD_FORM",  "BAD_CMD_TAG", "BAD_CMD_FIELDS", "WRONG_DEVICE",  "NO_CHAL",    "CHAL_EXPIRED",
    "STALE_CMD",    "BAD_VALUE", "SENSOR_FAIL", "BAD_EV_TAG",     "BAD_EV_FIELDS", "WRONG_NODE", "STALE_EV",
    "CONDITION",    "OVER_LIMIT", "RATE",       "STORE_FAIL",     "ACT_FAIL",      "NOT_READY",  "SCREENED",
    "NO_BOUND",     "MARGIN",    "TOO_OLD",     "BOUND_VIOLATED",
};

const char *ev_reason_name(ev_reason_t r)
{
    return (unsigned)r < EV_REASON_COUNT ? REASONS[r] : "UNKNOWN";
}

void codec_to_hex(const uint8_t *in, size_t n, char *out)
{
    static const char digits[] = "0123456789abcdef";
    for (size_t i = 0; i < n; i++) {
        out[2 * i] = digits[in[i] >> 4];
        out[2 * i + 1] = digits[in[i] & 0x0f];
    }
    out[2 * n] = '\0';
}

static int nibble(char c)
{
    if (c >= '0' && c <= '9') {
        return c - '0';
    }
    if (c >= 'a' && c <= 'f') {
        return c - 'a' + 10;
    }
    return -1;
}

bool codec_is_hex(const char *s, size_t len)
{
    for (size_t i = 0; i < len; i++) {
        if (nibble(s[i]) < 0) { /* also stops at an early terminator */
            return false;
        }
    }
    return s[len] == '\0';
}

bool codec_from_hex(const char *s, uint8_t *out, size_t n)
{
    if (!codec_is_hex(s, 2 * n)) {
        return false;
    }
    for (size_t i = 0; i < n; i++) {
        out[i] = (uint8_t)((nibble(s[2 * i]) << 4) | nibble(s[2 * i + 1]));
    }
    return true;
}

bool codec_parse_u64(const char *s, uint64_t max, uint64_t *out)
{
    if (s[0] == '\0' || (s[0] == '0' && s[1] != '\0')) {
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

bool codec_split_fields(char *buf, char **fields, int want)
{
    int n = 0;
    char *p = buf;
    for (;;) {
        if (n == want) {
            return false;
        }
        fields[n++] = p;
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
        if (fields[i][0] == '\0') {
            return false;
        }
    }
    return true;
}

int codec_split_args(char *line, char **argv, int max)
{
    int argc = 0;
    char *p = line;
    while (*p) {
        while (*p == ' ') {
            *p++ = '\0';
        }
        if (*p == '\0') {
            break;
        }
        if (argc == max) {
            return -1;
        }
        argv[argc++] = p;
        while (*p && *p != ' ') {
            p++;
        }
    }
    return argc;
}

void codec_line_reset(codec_line_t *l)
{
    l->len = 0;
    l->overflow = false;
    l->buf[0] = '\0';
}

codec_line_status_t codec_line_feed(codec_line_t *l, char c)
{
    if (c == '\n' || c == '\r') {
        if (l->len == 0 && !l->overflow) {
            return CODEC_LINE_MORE;
        }
        const bool too_long = l->overflow;
        l->buf[l->len] = '\0';
        l->len = 0;
        l->overflow = false;
        return too_long ? CODEC_LINE_TOO_LONG : CODEC_LINE_READY;
    }
    if (c == '\0') { /* an embedded terminator would silently truncate the line */
        l->overflow = true;
    } else if (l->len < sizeof(l->buf) - 1) {
        l->buf[l->len++] = c;
    } else {
        l->overflow = true;
    }
    return CODEC_LINE_MORE;
}

/* Strict text parsing and encoding. Everything here handles attacker-controlled input. */
#pragma once
#include "ev_types.h"

/* out must hold 2 * n + 1 bytes. Lowercase. */
void codec_to_hex(const uint8_t *in, size_t n, char *out);

/* True if s is exactly len lowercase hex characters. */
bool codec_is_hex(const char *s, size_t len);

/* Exactly 2 * n lowercase hex characters into n bytes. */
bool codec_from_hex(const char *s, uint8_t *out, size_t n);

/* Decimal digits only: no sign, no spaces, no leading zero (except "0"), no overflow, value <= max. */
bool codec_parse_u64(const char *s, uint64_t max, uint64_t *out);

/* Splits buf in place on '|' into exactly `want` non-empty fields. */
bool codec_split_fields(char *buf, char **fields, int want);

/* Splits line in place on runs of spaces. Returns the count, or -1 if there are more than max. */
int codec_split_args(char *line, char **argv, int max);

typedef struct {
    char buf[EV_LINE_MAX];
    size_t len;
    bool overflow;
} codec_line_t;

typedef enum { CODEC_LINE_MORE, CODEC_LINE_READY, CODEC_LINE_TOO_LONG } codec_line_status_t;

void codec_line_reset(codec_line_t *l);

/* Feed one byte. After READY, l->buf holds the line; the next byte starts a new one. */
codec_line_status_t codec_line_feed(codec_line_t *l, char c);

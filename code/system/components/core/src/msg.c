#include "msg.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "codec.h"

static bool copy_body(const char *body, char *buf)
{
    const size_t n = strlen(body);
    if (n == 0 || n > EV_BODY_MAX) {
        return false;
    }
    memcpy(buf, body, n + 1);
    return true;
}

static bool copy_id(const char *s, char *out)
{
    const size_t n = strlen(s);
    if (n == 0 || n > EV_ID_MAX) {
        return false;
    }
    memcpy(out, s, n + 1);
    return true;
}

bool msg_parse_command(const char *body, msg_command_t *out)
{
    char buf[EV_BODY_MAX + 1];
    char *f[7];
    uint64_t pulse, lo, hi;
    if (!copy_body(body, buf) || !codec_split_fields(buf, f, 7) || strcmp(f[0], "C1") != 0 ||
        !copy_id(f[1], out->device) || !codec_parse_u64(f[2], UINT64_MAX, &out->ctr) ||
        !codec_is_hex(f[3], EV_NONCE_HEX) || !codec_parse_u64(f[4], MSG_PULSE_PARSE_MAX, &pulse) ||
        !codec_parse_u64(f[5], EV_ADC_MAX, &lo) || !codec_parse_u64(f[6], EV_ADC_MAX, &hi)) {
        return false;
    }
    memcpy(out->nonce, f[3], EV_NONCE_HEX + 1);
    out->pulse_ms = (uint32_t)pulse;
    out->lo = (uint16_t)lo;
    out->hi = (uint16_t)hi;
    return true;
}

bool msg_parse_evidence(const char *body, msg_evidence_t *out)
{
    char buf[EV_BODY_MAX + 1];
    char *f[6];
    uint64_t value, ms = 0;
    const bool timed = strncmp(body, "E2|", 3) == 0;
    if (!copy_body(body, buf) || !codec_split_fields(buf, f, timed ? 6 : 5) ||
        strcmp(f[0], timed ? "E2" : "E1") != 0 || !copy_id(f[1], out->node) ||
        !codec_parse_u64(f[2], UINT64_MAX, &out->ctr) || !codec_is_hex(f[3], EV_NONCE_HEX) ||
        !codec_parse_u64(f[4], EV_ADC_MAX, &value) || (timed && !codec_parse_u64(f[5], UINT64_MAX, &ms))) {
        return false;
    }
    out->has_ms = timed;
    out->ms = ms;
    memcpy(out->nonce, f[3], EV_NONCE_HEX + 1);
    out->value = (uint16_t)value;
    return true;
}

bool msg_format_evidence(const msg_evidence_t *e, char *out, size_t n)
{
    int w = snprintf(out, n, "%s|%s|%" PRIu64 "|%s|%u", e->has_ms ? "E2" : "E1", e->node, e->ctr, e->nonce,
                     (unsigned)e->value);
    if (e->has_ms && w > 0 && (size_t)w < n) {
        const int more = snprintf(out + w, n - (size_t)w, "|%" PRIu64, e->ms);
        w = more > 0 ? w + more : -1;
    }
    return w > 0 && (size_t)w < n;
}

bool msg_format_receipt(const msg_receipt_t *r, char *out, size_t n)
{
    const int w = snprintf(out, n, "R1|%s|%s|%" PRIu32 "|%" PRIu64 "|%u", r->device, r->nonce, r->boot, r->ctr,
                           (unsigned)r->state);
    return w > 0 && (size_t)w < n;
}

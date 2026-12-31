#include "sensor_node.h"

#include <string.h>

#include "codec.h"
#include "msg.h"
#include "policy.h"

bool sensor_init(sensor_node_t *s, const char *node_id, const sensor_platform_t *p, uint32_t boot)
{
    memset(s, 0, sizeof(*s));
    if (boot == 0 || strlen(node_id) == 0 || strlen(node_id) > EV_ID_MAX) {
        return false;
    }
    strcpy(s->node_id, node_id);
    s->p = *p;
    s->boot = boot;
    s->samples = 15;
    return true;
}

sensor_status_t sensor_read(sensor_node_t *s, const char *nonce, char *body, size_t body_cap, char *tag,
                            size_t tag_cap, int64_t *sign_us)
{
    if (!codec_is_hex(nonce, EV_NONCE_HEX)) {
        return SENSOR_BAD_NONCE;
    }
    if (s->boot == 0 || s->seq == UINT32_MAX) {
        return SENSOR_EXHAUSTED;
    }
    const int v = policy_median(s->p.read_sensor, s->p.ctx, s->samples);
    if (v < 0 || v > EV_ADC_MAX) {
        return SENSOR_READ_FAIL;
    }
    msg_evidence_t e;
    memset(&e, 0, sizeof(e));
    memcpy(e.node, s->node_id, sizeof(e.node));
    memcpy(e.nonce, nonce, EV_NONCE_HEX + 1);
    e.ctr = ((uint64_t)s->boot << 32) | ++s->seq;
    e.value = (uint16_t)v;
    e.has_ms = s->timed;
    e.ms = s->timed ? (uint64_t)(s->p.now_us(s->p.ctx) / 1000) : 0;
    const bool formatted = msg_format_evidence(&e, body, body_cap);
    const int64_t t0 = s->p.now_us(s->p.ctx);
    if (!formatted || !s->p.sign(s->p.ctx, body, tag, tag_cap)) {
        return SENSOR_SIGN_FAIL;
    }
    *sign_us = s->p.now_us(s->p.ctx) - t0;
    return SENSOR_OK;
}

const char *sensor_status_text(sensor_status_t st)
{
    static const char *const T[] = { "ok", "bad nonce", "sensor read failed", "counter exhausted", "signing failed" };
    return (unsigned)st < sizeof(T) / sizeof(T[0]) ? T[st] : "unknown";
}

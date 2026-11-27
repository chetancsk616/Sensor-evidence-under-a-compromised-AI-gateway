/* Operator and gateway actions against the simulator, shared by the integration tests. */
#pragma once
#include <inttypes.h>

#include "check.h"
#include "codec.h"
#include "sim.h"

#define ZERO_NONCE "00000000000000000000000000000000"

typedef struct {
    char body[EV_BODY_MAX + 1];
    char tag[EV_TAG_MAX + 1];
} signed_t;

typedef struct {
    bool replied, accepted;
    char reason[24];
} reply_t;

static uint64_t g_op_ctr = 100;

static inline signed_t op_command_for(sim_t *s, const char *device, const char *nonce, unsigned pulse)
{
    signed_t m;
    snprintf(m.body, sizeof(m.body), "C1|%s|%" PRIu64 "|%s|%u|2000|4095", device, ++g_op_ctr, nonce, pulse);
    suite_hmac_sign(s->akeys.op_hmac, m.body, m.tag, sizeof(m.tag));
    return m;
}

static inline signed_t op_command(sim_t *s, const char *nonce, unsigned pulse)
{
    return op_command_for(s, "auth01", nonce, pulse);
}

static inline void challenge(sim_t *s, char out[EV_NONCE_HEX + 1])
{
    if (s->auth.cfg.fresh != FRESH_CHALLENGE) {
        strcpy(out, ZERO_NONCE);
        return;
    }
    sim_authority_command(s, "chal");
    CHECK(strncmp(s->out, "CHAL,", 5) == 0);
    memcpy(out, s->out + 5, EV_NONCE_HEX);
    out[EV_NONCE_HEX] = '\0';
}

static inline signed_t sensor_evidence(sim_t *s, const char *nonce)
{
    signed_t m = { "", "" };
    char line[64];
    snprintf(line, sizeof(line), "read %s", nonce);
    sim_sensor_command(s, line);
    char *body = strncmp(s->out, "EV,", 3) == 0 ? s->out + 3 : NULL;
    char *comma = body ? strchr(body, ',') : NULL;
    char *end = comma ? strchr(comma + 1, ',') : NULL;
    CHECK(end != NULL);
    if (end != NULL) {
        snprintf(m.body, sizeof(m.body), "%.*s", (int)(comma - body), body);
        snprintf(m.tag, sizeof(m.tag), "%.*s", (int)(end - comma - 1), comma + 1);
    }
    return m;
}

/* A correctly relayed request for the current architecture. */
static inline void build_line(sim_t *s, char *line, size_t n, const signed_t *cmd, const signed_t *ev, int value)
{
    if (s->auth.cfg.arch == ARCH_GATEWAY) {
        snprintf(line, n, "req %s %s %d", cmd->body, cmd->tag, value);
    } else if (s->auth.cfg.arch == ARCH_DIRECT) {
        snprintf(line, n, "req %s %s", cmd->body, cmd->tag);
    } else {
        snprintf(line, n, "req %s %s %s %s", cmd->body, cmd->tag, ev->body, ev->tag);
    }
}

static inline void fresh_request(sim_t *s, char *line, size_t n, unsigned pulse)
{
    char nonce[EV_NONCE_HEX + 1];
    challenge(s, nonce);
    const signed_t cmd = op_command(s, nonce, pulse);
    signed_t ev = { "", "" };
    if (s->auth.cfg.arch == ARCH_SIGNED_NODE) {
        ev = sensor_evidence(s, nonce);
    }
    build_line(s, line, n, &cmd, &ev, s->phys);
}

static inline reply_t send(sim_t *s, const char *line)
{
    reply_t r = { false, false, "" };
    sim_authority_command(s, line);
    const char *res = strstr(s->out, "RES,");
    if (res != NULL) {
        char decision[8];
        r.replied = sscanf(res, "RES,%7[^,],%23[^,]", decision, r.reason) == 2;
        r.accepted = strcmp(decision, "ACCEPT") == 0;
    }
    return r;
}

static inline void set_mode(sim_t *s, char arch, int fresh)
{
    char line[16];
    snprintf(line, sizeof(line), "mode %c %d", arch, fresh);
    sim_authority_command(s, line);
    CHECK_STR(s->out, "#OK\n");
}

/* Fresh simulator in the given configuration, past the boot cooldown. */
static inline void setup(sim_t *s, char arch, int fresh)
{
    sim_init(s);
    set_mode(s, arch, fresh);
    sim_advance(s, 1000000);
}

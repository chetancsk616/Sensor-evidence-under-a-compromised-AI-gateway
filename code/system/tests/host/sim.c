#include "sim.h"

#include <stdio.h>
#include <string.h>

#include "codec.h"

static void opportunity(sim_t *s)
{
    if (s->crash_at >= 0 && s->opportunities++ == s->crash_at) {
        s->crash_at = -1;
        s->crashed = true;
        s->crash_stage = s->last_stage;
        longjmp(s->escape, 1);
    }
}

/* splitmix64: deterministic, so every run of a test is repeatable. Not for real use. */
static uint64_t next_random(sim_t *s)
{
    uint64_t z = (s->rng_state += 0x9e3779b97f4a7c15u);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9u;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebu;
    return z ^ (z >> 31);
}

static int sim_rng(void *ctx, unsigned char *out, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        out[i] = (unsigned char)next_random((sim_t *)ctx);
    }
    return 0;
}

static int64_t p_now(void *ctx)
{
    return ((sim_t *)ctx)->now_us;
}

static bool p_random(void *ctx, uint8_t *out, size_t n)
{
    sim_t *s = ctx;
    return !s->fail_random && sim_rng(s, out, n) == 0;
}

static auth_load_t p_load(void *ctx, uint8_t *blob, size_t cap, size_t *len)
{
    sim_t *s = ctx;
    if (s->fail_load) {
        return LOAD_ERROR;
    }
    if (s->flash_len == 0) {
        return LOAD_EMPTY;
    }
    if (s->flash_len > cap) {
        return LOAD_ERROR;
    }
    memcpy(blob, s->flash, s->flash_len);
    *len = s->flash_len;
    return LOAD_OK;
}

static bool p_store(void *ctx, const uint8_t *blob, size_t len)
{
    sim_t *s = ctx;
    opportunity(s); /* reset before anything is written */
    if (s->fail_store || len > sizeof(s->flash)) {
        return false;
    }
    if (s->torn_store) { /* a storage layer that breaks the atomicity assumption */
        memcpy(s->flash, blob, len / 2);
        memset(s->flash + len / 2, 0xff, len - len / 2);
        s->flash_len = len;
        s->torn_store = false;
        s->crashed = true;
        s->crash_stage = s->last_stage;
        longjmp(s->escape, 1);
    }
    memcpy(s->flash, blob, len);
    s->flash_len = len;
    s->stores++;
    opportunity(s); /* reset after the write, before the caller learns of it */
    return true;
}

static bool p_erase(void *ctx)
{
    ((sim_t *)ctx)->flash_len = 0;
    return true;
}

static int p_read(void *ctx)
{
    sim_t *s = ctx;
    return s->fail_sensor ? -1 : s->phys;
}

static bool p_actuate(void *ctx, uint32_t pulse_ms)
{
    sim_t *s = ctx;
    opportunity(s);
    if (s->fail_actuate || s->line_high) {
        return false;
    }
    s->line_high = true;
    s->pulse_start_us = s->now_us;
    s->pulse_end_us = s->now_us + (int64_t)pulse_ms * 1000;
    s->pulses_total++;
    s->obs_rises++;
    opportunity(s);
    return true;
}

static bool p_verify_cmd(void *ctx, const char *body, const char *tag)
{
    return keyring_verify_cmd(&((sim_t *)ctx)->akeys, body, tag);
}

static bool p_verify_ev(void *ctx, const char *body, const char *tag)
{
    return keyring_verify_ev(&((sim_t *)ctx)->akeys, body, tag);
}

static bool p_sign_receipt(void *ctx, const char *body, char *tag, size_t cap)
{
    return keyring_sign_receipt(&((sim_t *)ctx)->akeys, body, tag, cap);
}

static void p_trace(void *ctx, auth_stage_t stage)
{
    sim_t *s = ctx;
    s->last_stage = (int)stage;
    opportunity(s);
}

static bool p_sensor_sign(void *ctx, const char *body, char *tag, size_t cap)
{
    sim_t *s = ctx;
    return keyring_sign_ev(&s->skeys, sim_rng, s, body, tag, cap);
}

static void end_pulse(sim_t *s, int64_t at_us)
{
    if (s->obs_nwidths < SIM_MAX_PULSES) {
        s->obs_widths[s->obs_nwidths++] = at_us - s->pulse_start_us;
    }
    s->line_high = false;
}

static void boot_authority(sim_t *s, const authority_config_t *cfg)
{
    const authority_platform_t p = {
        .ctx = s, .now_us = p_now, .random = p_random, .load = p_load, .store = p_store, .erase = p_erase,
        .read_sensor = p_read, .actuate = p_actuate, .verify_cmd = p_verify_cmd, .verify_ev = p_verify_ev,
        .sign_receipt = p_sign_receipt, .trace = p_trace,
    };
    authority_config_t copy = *cfg;
    authority_init(&s->auth, &copy, &p, ++s->auth_boot);
    s->auth.screen = &s->screen;
    screen_reset(&s->screen); /* history is in RAM; mode and model are configuration */
}

static void boot_sensor(sim_t *s)
{
    const sensor_platform_t p = { .ctx = s, .now_us = p_now, .read_sensor = p_read, .sign = p_sensor_sign };
    const bool timed = s->sensor.timed; /* the harness restores its settings after a restart */
    sensor_init(&s->sensor, "sens01", &p, ++s->sensor_boot);
    s->sensor.timed = timed;
}

void sim_init(sim_t *s)
{
    memset(s, 0, sizeof(*s));
    s->crash_at = -1;
    s->phys = 3000;
    s->now_us = 1000000;
    s->rng_state = 1;
    for (int i = 0; i < SUITE_HMAC_KEY_LEN; i++) {
        s->akeys.op_hmac[i] = (uint8_t)(i + 1);
        s->akeys.ev_hmac[i] = s->skeys.ev_hmac[i] = (uint8_t)(i + 65);
        s->akeys.receipt_hmac[i] = (uint8_t)(i + 129);
    }
    authority_config_t cfg;
    authority_default_config(&cfg);
    boot_authority(s, &cfg);
    boot_sensor(s);
}

void sim_reset_authority(sim_t *s)
{
    if (s->line_high) { /* the pin returns to its reset state: the pulse is cut short */
        end_pulse(s, s->now_us);
    }
    /* The harness restores its configuration after a reset, as it does on the real board. */
    const authority_config_t cfg = s->auth.cfg;
    boot_authority(s, &cfg);
}

void sim_reset_sensor(sim_t *s)
{
    boot_sensor(s);
}

void sim_advance(sim_t *s, int64_t us)
{
    const int64_t target = s->now_us + us;
    if (s->line_high && s->pulse_end_us <= target) {
        s->now_us = s->pulse_end_us;
        end_pulse(s, s->now_us);
        authority_pulse_ended(&s->auth);
    }
    s->now_us = target;
    authority_poll(&s->auth);
}

void sim_observe(sim_t *s, int *rises, int *level)
{
    *rises = s->obs_rises;
    *level = s->line_high ? 1 : 0;
    s->obs_rises = 0;
    s->obs_nwidths = 0;
}

static void collect(void *ctx, const char *line)
{
    sim_t *s = ctx;
    const int w = snprintf(s->out + s->out_len, sizeof(s->out) - s->out_len, "%s\n", line);
    if (w > 0 && (size_t)w < sizeof(s->out) - s->out_len) {
        s->out_len += (size_t)w;
    }
}

static bool copy_line(const char *line, char *buf)
{
    const size_t n = strlen(line);
    if (n >= EV_LINE_MAX) {
        return false;
    }
    memcpy(buf, line, n + 1);
    return true;
}

bool sim_authority_command(sim_t *s, const char *line)
{
    char buf[EV_LINE_MAX];
    s->out_len = 0;
    s->out[0] = '\0';
    s->crashed = false;
    s->opportunities = 0;
    s->last_stage = STAGE_IDLE;
    if (!copy_line(line, buf)) {
        collect(s, "#ERR,line too long");
        return true;
    }
    if (strncmp(buf, "suite ", 6) == 0) {
        collect(s, keyring_parse_suite(buf + 6, &s->akeys.suite) ? "#OK" : "#ERR,bad suite");
        return true;
    }
    if (setjmp(s->escape) != 0) {
        s->out_len = 0;
        s->out[0] = '\0'; /* a reset board sends no reply */
        sim_reset_authority(s);
        return true;
    }
    const bool known = shell_authority(&s->auth, buf, collect, s);
    s->crash_at = -1;
    return known;
}

bool sim_sensor_command(sim_t *s, const char *line)
{
    char buf[EV_LINE_MAX];
    s->out_len = 0;
    s->out[0] = '\0';
    if (!copy_line(line, buf)) {
        collect(s, "#ERR,line too long");
        return true;
    }
    if (strncmp(buf, "suite ", 6) == 0) {
        collect(s, keyring_parse_suite(buf + 6, &s->skeys.suite) ? "#OK" : "#ERR,bad suite");
        return true;
    }
    return shell_sensor(&s->sensor, buf, collect, s);
}

#include "authority.h"

#include <string.h>

#include "codec.h"

void authority_default_config(authority_config_t *cfg)
{
    memset(cfg, 0, sizeof(*cfg));
    strcpy(cfg->device_id, "auth01");
    strcpy(cfg->node_id, "sens01");
    cfg->arch = ARCH_SIGNED_NODE;
    cfg->fresh = FRESH_CHALLENGE;
    cfg->order = ORDER_COMMIT_FIRST;
    cfg->journal = false;
    cfg->window_ms = 2000;
    cfg->sensor_samples = 15;
    cfg->limits.hard_max_pulse_ms = 200;
    cfg->limits.cooldown_ms = 500;
}

static bool config_valid(const authority_config_t *c)
{
    return (c->arch == ARCH_GATEWAY || c->arch == ARCH_DIRECT || c->arch == ARCH_SIGNED_NODE) &&
           (unsigned)c->fresh <= FRESH_CHALLENGE && (unsigned)c->order <= ORDER_ACT_FIRST &&
           c->sensor_samples >= 1 && c->sensor_samples <= 31 && (c->sensor_samples & 1) == 1 &&
           c->guard.drift_ppm <= CERTIFY_MAX_PPM && (unsigned)c->watch.mode <= WATCH_PERSIST && c->watch.headroom_pct <= 1000;
}

static bool store_record(authority_t *a, const state_record_t *r)
{
    uint8_t blob[STATE_BLOB_LEN];
    state_encode(r, blob);
    if (!a->p.store(a->p.ctx, blob, sizeof(blob))) {
        return false;
    }
    a->stored = *r;
    return true;
}

bool authority_init(authority_t *a, const authority_config_t *cfg, const authority_platform_t *p, uint32_t boot)
{
    memset(a, 0, sizeof(*a));
    a->cfg = *cfg;
    a->p = *p;
    a->boot = boot;
    a->last_end_us = p->now_us(p->ctx); /* the cooldown also applies from boot */
    if (!config_valid(cfg)) {
        return false;
    }

    uint8_t blob[STATE_BLOB_LEN + 1];
    size_t len = 0;
    const auth_load_t got = p->load(p->ctx, blob, sizeof(blob), &len);
    if (got == LOAD_ERROR || (got == LOAD_OK && !state_decode(blob, len, &a->stored))) {
        memset(&a->stored, 0, sizeof(a->stored));
        return false;
    }
    a->ready = true;
    a->latched = a->stored.latched != 0;

    if (a->stored.phase == STATE_PENDING) {
        state_record_t r = a->stored;
        r.phase = STATE_INTERRUPTED;
        if (!store_record(a, &r)) {
            a->stored.phase = STATE_INTERRUPTED; /* report it even if it cannot be saved now */
        }
    }
    return true;
}

bool authority_configure(authority_t *a, const authority_config_t *cfg)
{
    if (!config_valid(cfg)) {
        return false;
    }
    a->cfg = *cfg;
    fresh_challenge_clear(&a->chal);
    ratemon_reset(&a->watch); /* new bounds: compare from here on. The latch is not touched. */
    return true;
}

bool authority_challenge(authority_t *a, char out[EV_NONCE_HEX + 1])
{
    uint8_t r[EV_NONCE_HEX / 2];
    fresh_challenge_clear(&a->chal); /* a failed request for randomness leaves no challenge */
    if (!a->ready || !a->p.random(a->p.ctx, r, sizeof(r))) {
        return false;
    }
    fresh_challenge_set(&a->chal, r, a->p.now_us(a->p.ctx));
    memcpy(out, a->chal.nonce, EV_NONCE_HEX + 1);
    if (a->screen != NULL) {
        screen_challenge_issued(a->screen);
    }
    return true;
}

static void reach(authority_t *a, authority_decision_t *d, int64_t t0, auth_stage_t s)
{
    d->stage_us[s] = a->p.now_us(a->p.ctx) - t0;
    if (a->p.trace != NULL) {
        a->p.trace(a->p.ctx, s);
    }
}

static ev_reason_t commit(authority_t *a, authority_decision_t *d, uint64_t cmd_ctr, uint64_t ev_ctr,
                          uint32_t pulse_ms)
{
    const bool has_ev = a->cfg.arch == ARCH_SIGNED_NODE;
    if (a->cfg.fresh == FRESH_CHALLENGE) {
        fresh_challenge_clear(&a->chal); /* single use, even if the store below fails */
    }
    if (a->cfg.fresh == FRESH_STORED || a->cfg.journal) {
        state_record_t r = a->stored;
        r.cmd_ctr = cmd_ctr;
        if (has_ev) {
            r.ev_ctr = ev_ctr;
        }
        r.pulse_ms = pulse_ms;
        r.phase = a->cfg.journal ? STATE_PENDING : STATE_NONE;
        const int64_t t0 = a->p.now_us(a->p.ctx);
        if (!store_record(a, &r)) {
            return EV_STORE_FAIL;
        }
        d->store_us = a->p.now_us(a->p.ctx) - t0;
    }
    if (a->cfg.fresh == FRESH_RAM) {
        a->ram_cmd = cmd_ctr;
        if (has_ev) {
            a->ram_ev = ev_ctr;
        }
    }
    return EV_OK;
}

/* A command the screen refuses is used up like an executed one, so that restarting the authority does
 * not bring it back. No pulse follows, so nothing is marked pending. Only stored freshness needs a write,
 * and at most one per genuine command, because the next delivery fails the freshness check. The refusal
 * stands even if the write fails. */
static void consume(authority_t *a, authority_decision_t *d, uint64_t cmd_ctr, uint64_t ev_ctr, uint32_t pulse_ms)
{
    const bool has_ev = a->cfg.arch == ARCH_SIGNED_NODE;
    if (a->cfg.fresh == FRESH_CHALLENGE) {
        fresh_challenge_clear(&a->chal);
    }
    if (a->cfg.fresh == FRESH_RAM) {
        a->ram_cmd = cmd_ctr;
        if (has_ev) {
            a->ram_ev = ev_ctr;
        }
    }
    if (a->cfg.fresh == FRESH_STORED) {
        state_record_t r = a->stored;
        r.cmd_ctr = cmd_ctr;
        if (has_ev) {
            r.ev_ctr = ev_ctr;
        }
        r.pulse_ms = pulse_ms;
        r.phase = STATE_NONE;
        const int64_t t0 = a->p.now_us(a->p.ctx);
        if (store_record(a, &r)) {
            d->store_us = a->p.now_us(a->p.ctx) - t0;
        }
    }
}

static ev_reason_t start_pulse(authority_t *a, uint32_t pulse_ms)
{
    a->pulse_finished = false;
    a->pulsing = true;
    if (!a->p.actuate(a->p.ctx, pulse_ms)) {
        a->pulsing = false;
        return EV_ACT_FAIL;
    }
    return EV_OK;
}

/* Writes the latch to storage if it is set and not yet there. Retried until it succeeds. */
static void save_latch(authority_t *a)
{
    if (a->latched && !a->stored.latched) {
        state_record_t r = a->stored;
        r.latched = 1;
        (void)store_record(a, &r);
    }
}

/* PERSIST: keeps the largest rate the monitor has needed, rounded up to a multiple of 16, in storage.
 * Written only when it grows, and retried (from authority_poll) until it succeeds. */
static void save_learned(authority_t *a)
{
    if (a->cfg.watch.mode != WATCH_PERSIST) {
        return;
    }
    const uint32_t need = a->watch.need_fall;
    const uint32_t units = need / 16u + (need % 16u != 0u);
    const uint8_t u8 = units > 255u ? 255u : (uint8_t)units;
    if (u8 > a->stored.learned16) {
        state_record_t r = a->stored;
        r.learned16 = u8;
        (void)store_record(a, &r);
    }
}

/* Offers an authenticated reading of the expected node to the rate monitor, whether or not any later
 * rule accepts the request that carried it: it is evidence either way. */
static void watch(authority_t *a, const msg_evidence_t *ev)
{
    const certify_config_t *g = &a->cfg.guard;
    if (a->cfg.watch.mode == WATCH_OFF || !g->on || !ev->has_ms) {
        return;
    }
    const ratemon_bounds_t b = { g->fall_per_s, g->rise_per_s, g->noise, g->drift_ppm, a->cfg.watch.sample_ms };
    a->watched = ratemon_observe(&a->watch, &b, (uint32_t)(ev->ctr >> 32), (uint32_t)ev->ctr, ev->ms, ev->value);
    save_learned(a);
    const bool broken = a->watched == RATEMON_VIOLATION || a->watched == RATEMON_CLOCK;
    if (broken && (a->cfg.watch.mode == WATCH_FAILSAFE ||
                   ((a->cfg.watch.mode == WATCH_ADAPTIVE || a->cfg.watch.mode == WATCH_PERSIST) && a->watched == RATEMON_CLOCK))) {
        a->latched = true;
        save_latch(a);
    }
}

static uint32_t raised(uint32_t configured, uint32_t needed)
{
    return needed > configured ? needed : configured;
}

uint32_t authority_working_fall(const authority_t *a)
{
    if (a->cfg.watch.mode == WATCH_ADAPTIVE) {
        return raised(a->cfg.guard.fall_per_s, a->watch.need_fall);
    }
    if (a->cfg.watch.mode == WATCH_PERSIST) {
        const uint32_t kept = (uint32_t)a->stored.learned16 * 16u;
        const uint64_t learned = a->watch.need_fall > kept ? a->watch.need_fall : kept;
        const uint64_t pct = a->cfg.watch.headroom_pct != 0 ? a->cfg.watch.headroom_pct : 100u;
        const uint64_t scaled = (learned * pct + 99u) / 100u;
        return raised(a->cfg.guard.fall_per_s, scaled > 0xffffffffu ? 0xffffffffu : (uint32_t)scaled);
    }
    return a->cfg.guard.fall_per_s;
}

bool authority_monitor_reset(authority_t *a)
{
    if (!a->ready) {
        return false;
    }
    if (a->stored.latched || a->stored.learned16) {
        state_record_t r = a->stored;
        r.latched = 0;
        r.learned16 = 0;
        if (!store_record(a, &r)) {
            return false;
        }
    }
    a->latched = false;
    a->watched = RATEMON_NONE;
    ratemon_reset(&a->watch);
    return true;
}

/* A verified reading that answers the outstanding challenge was taken after it: remember what that
 * proves. */
static void anchor(authority_t *a, const msg_evidence_t *ev)
{
    if (ev->has_ms && a->chal.valid && strcmp(ev->nonce, a->chal.nonce) == 0) {
        certify_anchor(&a->cert, a->cfg.guard.drift_ppm, (uint32_t)(ev->ctr >> 32), ev->ms, a->chal.issued_us,
                       a->p.now_us(a->p.ctx));
    }
}

ev_reason_t authority_anchor(authority_t *a, const char *ev_body, const char *ev_tag)
{
    if (!a->ready) {
        return EV_NOT_READY;
    }
    if (strlen(ev_body) > EV_BODY_MAX || strlen(ev_tag) > EV_TAG_MAX || !a->p.verify_ev(a->p.ctx, ev_body, ev_tag)) {
        return EV_BAD_EV_TAG;
    }
    msg_evidence_t ev;
    if (!msg_parse_evidence(ev_body, &ev) || !ev.has_ms) {
        return EV_BAD_EV_FIELDS;
    }
    if (strcmp(ev.node, a->cfg.node_id) != 0) {
        return EV_WRONG_NODE;
    }
    a->watched = RATEMON_NONE;
    watch(a, &ev);
    if (!a->chal.valid) {
        return EV_NO_CHAL;
    }
    if (strcmp(ev.nonce, a->chal.nonce) != 0) {
        return EV_STALE_EV;
    }
    anchor(a, &ev);
    return EV_OK;
}

/* The guard: with the reading's age certified, the commanded condition must still hold after the
 * quantity has moved as fast as it can for that long. */
static ev_reason_t guard_check(const authority_t *a, authority_decision_t *d, bool has_ms, uint64_t ev_ctr,
                               uint64_t ev_ms, uint16_t value, uint16_t lo, uint16_t hi)
{
    const certify_config_t *g = &a->cfg.guard;
    const int64_t age = has_ms ? certify_age_ms(&a->cert, g->drift_ppm, (uint32_t)(ev_ctr >> 32), ev_ms,
                                                a->p.now_us(a->p.ctx))
                               : -1;
    if (age < 0) {
        return EV_NO_BOUND;
    }
    d->age_ms = age;
    if (g->max_age_ms != 0 && age > (int64_t)g->max_age_ms) {
        return EV_TOO_OLD;
    }
    /* The margin is sized for the proven age, or for the oldest age that the fixed rule lets through. */
    const int64_t until_output = (g->max_age_ms != 0 ? (int64_t)g->max_age_ms : age) + (int64_t)g->tail_ms;
    if (value < lo || (uint64_t)(value - lo) < certify_margin(authority_working_fall(a), g->noise, until_output)) {
        return EV_MARGIN;
    }
    const uint32_t rise = (a->cfg.watch.mode == WATCH_ADAPTIVE || a->cfg.watch.mode == WATCH_PERSIST) && g->rise_per_s != 0
                              ? raised(g->rise_per_s, a->watch.need_rise)
                              : g->rise_per_s;
    if (rise != 0 && (value > hi || (uint64_t)(hi - value) < certify_margin(rise, g->noise, until_output))) {
        return EV_MARGIN;
    }
    return EV_OK;
}

static bool screening(const authority_t *a)
{
    return a->screen != NULL && a->screen->mode != SCREEN_OFF;
}

static ev_reason_t decide(authority_t *a, const authority_request_t *q, authority_decision_t *d, int64_t t0,
                          screen_obs_t *obs)
{
    const auth_arch_t arch = a->cfg.arch;
    if (!a->ready) {
        return EV_NOT_READY;
    }
    if (q->cmd_body == NULL || q->cmd_tag == NULL || (q->value != NULL) != (arch == ARCH_GATEWAY) ||
        (q->ev_body != NULL) != (arch == ARCH_SIGNED_NODE) || (q->ev_tag != NULL) != (q->ev_body != NULL)) {
        return EV_BAD_FORM;
    }

    /* 1. Operator command: authenticate first, parse second. */
    if (strlen(q->cmd_body) > EV_BODY_MAX || strlen(q->cmd_tag) > EV_TAG_MAX ||
        !a->p.verify_cmd(a->p.ctx, q->cmd_body, q->cmd_tag)) {
        return EV_BAD_CMD_TAG;
    }
    msg_command_t cmd;
    if (!msg_parse_command(q->cmd_body, &cmd)) {
        return EV_BAD_CMD_FIELDS;
    }
    obs->cmd_auth = true;
    obs->cmd_ctr = cmd.ctr;
    obs->pulse_ms = cmd.pulse_ms;
    if (strcmp(cmd.device, a->cfg.device_id) != 0) {
        return EV_WRONG_DEVICE;
    }
    ev_reason_t why = fresh_check(a->cfg.fresh, &a->chal, a->p.now_us(a->p.ctx), a->cfg.window_ms, cmd.ctr,
                                  cmd.nonce, a->ram_cmd, a->stored.cmd_ctr, EV_STALE_CMD);
    if (why != EV_OK) {
        return why;
    }
    reach(a, d, t0, STAGE_CMD_AUTH);

    /* 2. Sensor value, according to the architecture. */
    uint16_t value = 0;
    uint64_t ev_ctr = 0, ev_ms = 0;
    bool ev_has_ms = false;
    if (arch == ARCH_GATEWAY) {
        uint64_t v;
        if (!codec_parse_u64(q->value, EV_ADC_MAX, &v)) {
            return EV_BAD_VALUE;
        }
        value = (uint16_t)v;
    } else if (arch == ARCH_DIRECT) {
        const int v = policy_median(a->p.read_sensor, a->p.ctx, a->cfg.sensor_samples);
        if (v < 0 || v > EV_ADC_MAX) {
            return EV_SENSOR_FAIL;
        }
        value = (uint16_t)v;
    } else {
        msg_evidence_t ev;
        obs->ev_present = true;
        if (strlen(q->ev_body) > EV_BODY_MAX || strlen(q->ev_tag) > EV_TAG_MAX ||
            !a->p.verify_ev(a->p.ctx, q->ev_body, q->ev_tag)) {
            return EV_BAD_EV_TAG;
        }
        if (!msg_parse_evidence(q->ev_body, &ev)) {
            return EV_BAD_EV_FIELDS;
        }
        if (strcmp(ev.node, a->cfg.node_id) != 0) {
            return EV_WRONG_NODE;
        }
        if (a->cfg.guard.on) {
            watch(a, &ev);
            anchor(a, &ev);
        }
        ev_has_ms = ev.has_ms;
        ev_ms = ev.ms;
        obs->ev_auth = true;
        obs->ev_ctr = ev.ctr;
        obs->ev_has_ms = ev.has_ms;
        obs->ev_ms = ev.ms;
        obs->value = ev.value;
        why = fresh_check(a->cfg.fresh, &a->chal, a->p.now_us(a->p.ctx), a->cfg.window_ms, ev.ctr, ev.nonce,
                          a->ram_ev, a->stored.ev_ctr, EV_STALE_EV);
        if (why != EV_OK) {
            return why;
        }
        value = ev.value;
        ev_ctr = ev.ctr;
    }
    d->value = value;
    obs->value = value;
    reach(a, d, t0, STAGE_SENSOR);

    /* 3. Policy. */
    why = policy_check(&a->cfg.limits, value, cmd.lo, cmd.hi, cmd.pulse_ms, a->pulsing, a->p.now_us(a->p.ctx),
                       a->last_end_us);
    if (why != EV_OK) {
        return why;
    }
    reach(a, d, t0, STAGE_POLICY);

    if (a->latched) { /* no bound can be relied on: refuse, whatever else is configured */
        return EV_BOUND_VIOLATED;
    }

    if (a->cfg.guard.on && arch == ARCH_SIGNED_NODE) {
        why = guard_check(a, d, ev_has_ms, ev_ctr, ev_ms, value, cmd.lo, cmd.hi);
        if (why != EV_OK) {
            return why;
        }
    }

    /* 3b. Optional screen. It can only refuse what the rules above would accept. */
    if (screening(a)) {
        screen_score(a->screen, obs);
        if (a->screen->last.vetoed) {
            consume(a, d, cmd.ctr, ev_ctr, cmd.pulse_ms);
            return EV_SCREENED;
        }
    }

    /* 4. Record and act. Commit-first (default): a reset can lose a command but not repeat it. */
    if (a->cfg.order == ORDER_COMMIT_FIRST) {
        reach(a, d, t0, STAGE_COMMIT);
        why = commit(a, d, cmd.ctr, ev_ctr, cmd.pulse_ms);
        if (why != EV_OK) {
            return why;
        }
        reach(a, d, t0, STAGE_COMMITTED);
    }
    reach(a, d, t0, STAGE_ACT);
    why = start_pulse(a, cmd.pulse_ms);
    if (why != EV_OK) {
        return why;
    }
    reach(a, d, t0, STAGE_ACTED);
    if (a->cfg.order == ORDER_ACT_FIRST) { /* experimental comparison only */
        reach(a, d, t0, STAGE_COMMIT);
        why = commit(a, d, cmd.ctr, ev_ctr, cmd.pulse_ms);
        if (why != EV_OK) {
            return why; /* the pulse has already started and cannot be taken back */
        }
        reach(a, d, t0, STAGE_COMMITTED);
    }
    reach(a, d, t0, STAGE_DONE);
    return EV_OK;
}

authority_decision_t authority_request(authority_t *a, const authority_request_t *r)
{
    authority_decision_t d;
    memset(&d, 0, sizeof(d));
    d.value = -1;
    d.age_ms = -1;
    for (int i = 0; i < STAGE_COUNT; i++) {
        d.stage_us[i] = -1;
    }
    authority_poll(a); /* do not overwrite a finished pulse's record before saving it */
    const int64_t t0 = a->p.now_us(a->p.ctx);
    reach(a, &d, t0, STAGE_START);
    screen_obs_t obs;
    memset(&obs, 0, sizeof(obs));
    obs.t_us = t0;
    obs.value = -1;
    obs.chal_valid = a->chal.valid;
    obs.chal_issued_us = a->chal.issued_us;
    a->watched = RATEMON_NONE;
    d.reason = decide(a, r, &d, t0, &obs);
    d.total_us = a->p.now_us(a->p.ctx) - t0;
    if (screening(a)) {
        /* the screen's models have no input for the monitor's refusal: it counts as a margin refusal */
        screen_finish(a->screen, &obs, d.reason == EV_BOUND_VIOLATED ? EV_MARGIN : d.reason);
    }
    return d;
}

void authority_pulse_ended(authority_t *a)
{
    a->last_end_us = a->p.now_us(a->p.ctx);
    a->pulse_finished = true;
    a->pulsing = false;
}

void authority_poll(authority_t *a)
{
    if (a->ready) {
        save_latch(a);
        save_learned(a);
    }
    if (!a->pulse_finished) {
        return;
    }
    a->pulse_finished = false;
    if (a->cfg.journal && a->stored.phase == STATE_PENDING) {
        state_record_t r = a->stored;
        r.phase = STATE_DONE;
        if (!store_record(a, &r)) {
            a->pulse_finished = true; /* try again; a reset before success reports INTERRUPTED */
        }
    }
}

bool authority_receipt(authority_t *a, const char *nonce, char *body, size_t body_cap, char *tag, size_t tag_cap)
{
    if (!a->ready || !a->cfg.journal || !codec_is_hex(nonce, EV_NONCE_HEX)) {
        return false;
    }
    authority_poll(a);
    msg_receipt_t r;
    memset(&r, 0, sizeof(r));
    memcpy(r.device, a->cfg.device_id, sizeof(r.device));
    memcpy(r.nonce, nonce, EV_NONCE_HEX + 1);
    r.boot = a->boot;
    r.ctr = a->stored.cmd_ctr;
    r.state = a->stored.phase;
    return msg_format_receipt(&r, body, body_cap) && a->p.sign_receipt(a->p.ctx, body, tag, tag_cap);
}

bool authority_clear(authority_t *a)
{
    if (!a->p.erase(a->p.ctx)) {
        return false;
    }
    if (a->screen != NULL) {
        screen_reset(a->screen);
    }
    certify_reset(&a->cert);
    ratemon_reset(&a->watch);
    a->latched = false;
    a->watched = RATEMON_NONE;
    a->ram_cmd = a->ram_ev = 0;
    memset(&a->stored, 0, sizeof(a->stored));
    fresh_challenge_clear(&a->chal);
    a->pulse_finished = false;
    a->ready = true;
    return true;
}

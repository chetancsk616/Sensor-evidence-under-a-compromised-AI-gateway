/* The screen: scoring arithmetic, feature history, and the properties claimed in SPEC_ML.md. */
#include "helpers.h"

static sim_t s;
static char line[EV_LINE_MAX];
static uint32_t seed = 12345;

static uint32_t rnd(void)
{
    seed = seed * 1103515245u + 12345u;
    return seed >> 8;
}

/* A model with random non-decreasing steps on every feature. */
static void random_model(screen_model_t *m)
{
    memset(m, 0, sizeof(*m));
    for (int j = 0; j < SCREEN_FEATURES; j++) {
        m->upper[j].n = 1 + rnd() % SCREEN_BINS;
        float at = 0.0f, v = 0.0f;
        for (uint32_t k = 0; k < m->upper[j].n; k++) {
            at += (float)(1 + rnd() % 50);
            v += (float)(rnd() % 100) / 100.0f;
            m->upper[j].at[k] = at;
            m->upper[j].s[k] = v;
        }
        m->tail_beta[j] = (rnd() & 1) ? (float)(1 + rnd() % 100) : 0.0f;
    }
    m->top_k = 2;
    m->tau = 3.0f;
}

static void steps(void)
{
    screen_model_t m;
    memset(&m, 0, sizeof(m));
    m.upper[0].n = 3;
    const float at[] = { 1.0f, 5.0f, 9.0f }, val[] = { 0.5f, 1.5f, 4.0f };
    memcpy(m.upper[0].at, at, sizeof(at));
    memcpy(m.upper[0].s, val, sizeof(val));
    CHECK(screen_surprisal(&m, 0, 0.0f) == 0.0f);
    CHECK(screen_surprisal(&m, 0, 1.0f) == 0.5f);
    CHECK(screen_surprisal(&m, 0, 4.9f) == 0.5f);
    CHECK(screen_surprisal(&m, 0, 5.0f) == 1.5f);
    CHECK(screen_surprisal(&m, 0, 9.0f) == 4.0f);
    CHECK(screen_surprisal(&m, 0, 19.0f) == 4.0f); /* no tail */
    m.tail_beta[0] = 5.0f;
    CHECK(screen_surprisal(&m, 0, 19.0f) == 6.0f); /* 4 + (19 - 9) / 5 */
    CHECK(screen_surprisal(&m, 1, 100.0f) == 0.0f); /* empty table */
    /* two-sided: the lower table is indexed with -u */
    m.two_sided = 1u << 10;
    m.lower[10].n = 1;
    m.lower[10].at[0] = -3.0f;
    m.lower[10].s[0] = 2.0f;
    CHECK(screen_surprisal(&m, 10, 3.0f) == 2.0f);
    CHECK(screen_surprisal(&m, 10, 1.0f) == 2.0f);
    CHECK(screen_surprisal(&m, 10, 4.0f) == 0.0f);
}

static void top_sum(void)
{
    float v[SCREEN_FEATURES] = { 1, 7, 3, 0, 9, 2, 0, 0, 0, 0, 0, 4 };
    CHECK(screen_top_sum(v, 1) == 9.0f);
    CHECK(screen_top_sum(v, 2) == 16.0f);
    CHECK(screen_top_sum(v, 3) == 20.0f);
    CHECK(screen_top_sum(v, 99) == 26.0f);
    CHECK(screen_top_sum(v, 0) == 0.0f);
}

/* P-mono: raising any gateway-controlled feature never lowers the score. */
static void monotone(void)
{
    screen_model_t m;
    for (int round = 0; round < 300; round++) {
        random_model(&m);
        float f[SCREEN_FEATURES], s0[SCREEN_FEATURES];
        for (int j = 0; j < SCREEN_FEATURES; j++) {
            f[j] = (float)(rnd() % 2000);
            s0[j] = screen_surprisal(&m, j, f[j]);
        }
        const float base = screen_top_sum(s0, m.top_k);
        for (int j = 0; j < SCREEN_UP; j++) {
            float s1[SCREEN_FEATURES];
            memcpy(s1, s0, sizeof(s1));
            s1[j] = screen_surprisal(&m, j, f[j] + (float)(rnd() % 5000));
            CHECK(s1[j] >= s0[j]);
            CHECK(screen_top_sum(s1, m.top_k) >= base);
        }
    }
}

static const char *field(const char *prefix, int index)
{
    static char out[32];
    const char *p = strstr(s.out, prefix);
    CHECK(p != NULL);
    out[0] = '\0';
    for (int i = 0; p != NULL && i < index; i++) {
        p = strchr(p + 1, ',');
    }
    if (p != NULL) {
        snprintf(out, sizeof(out), "%.*s", (int)strcspn(p + 1, ",;\n"), p + 1);
    }
    return out;
}

/* Features of the last request, as printed on the SCR line. */
static void last_features(float f[SCREEN_FEATURES])
{
    memcpy(f, s.screen.last.f, SCREEN_FEATURES * sizeof(f[0]));
}

static void send_timed(sim_t *sim, uint32_t command_delay_us, uint32_t read_delay_us)
{
    char nonce[EV_NONCE_HEX + 1];
    challenge(sim, nonce);
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
    snprintf(body, sizeof(body), "C1|auth01|%" PRId64 "|%s|50|2000|4095", sim->now_us / 1000, nonce);
    suite_hmac_sign(sim->akeys.op_hmac, body, tag, sizeof(tag));
    sim_advance(sim, read_delay_us);
    const signed_t ev = sensor_evidence(sim, nonce);
    sim_advance(sim, command_delay_us);
    snprintf(line, sizeof(line), "req %s %s %s %s", body, tag, ev.body, ev.tag);
    send(sim, line);
}

static void timed_setup(int fresh, screen_mode_t mode)
{
    setup(&s, 'C', fresh);
    sim_sensor_command(&s, "timed 1");
    CHECK_STR(s.out, "#OK\n");
    char cmd[16];
    snprintf(cmd, sizeof(cmd), "screen %d", (int)mode);
    sim_authority_command(&s, cmd);
    CHECK_STR(s.out, "#OK\n");
}

static void history_features(void)
{
    float f[SCREEN_FEATURES];
    timed_setup(2, SCREEN_OBSERVE);
    send_timed(&s, 10000, 5000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
    CHECK_STR(field("SCR,", 3), "-1"); /* no model: features only */
    last_features(f);
    CHECK(f[F_CMD_LATE] == 0.0f);
    CHECK(f[F_YOUNG] == 8.0f);
    sim_advance(&s, 1000000);
    send_timed(&s, 10000, 5000);
    last_features(f);
    CHECK(f[F_CMD_LATE] == 0.0f);
    CHECK(f[F_EV_LATE] == 0.0f);
    CHECK(f[F_EV_GAP] == 0.0f);
    CHECK(f[F_YOUNG] == 7.0f);
    sim_advance(&s, 1000000);
    send_timed(&s, 700000, 5000); /* the gateway holds both for 0.7 s */
    last_features(f);
    /* lateness is measured above the smallest delay seen, here 15 ms and 10 ms */
    CHECK(f[F_CMD_LATE] == 690.0f);
    CHECK(f[F_EV_LATE] == 690.0f);
    /* delaying both messages leaves the signing order unchanged: reading 5 ms after the command */
    CHECK(f[F_LEAD] == 0.0f);
    /* a replay: duplicate command and one more refusal on record; the evidence is never reached */
    send(&s, line);
    send(&s, line);
    last_features(f);
    CHECK(f[F_DUP_CMD] == 2.0f);
    CHECK(f[F_EV_BACK] == 0.0f);
    CHECK(f[F_BAD_RECENT] == 1.0f);
    CHECK(f[F_RATE] >= 2.0f);
    /* the same reading offered with a new command */
    sim_advance(&s, 1000000);
    const char *ev = strstr(line, " E2|");
    CHECK(ev != NULL);
    signed_t again;
    snprintf(again.body, sizeof(again.body), "C1|auth01|%" PRId64 "|%s|50|2000|4095", s.now_us / 1000, ZERO_NONCE);
    suite_hmac_sign(s.akeys.op_hmac, again.body, again.tag, sizeof(again.tag));
    static char reused[EV_LINE_MAX];
    snprintf(reused, sizeof(reused), "req %s %s%s", again.body, again.tag, ev != NULL ? ev : "");
    send(&s, reused);
    CHECK(strstr(s.out, "RES,REJECT,STALE_EV") != NULL);
    last_features(f);
    CHECK(f[F_EV_BACK] == 1.0f);
    /* two unused readings: a gap in the node's sequence */
    sim_advance(&s, 20000000);
    sensor_evidence(&s, ZERO_NONCE);
    sensor_evidence(&s, ZERO_NONCE);
    send_timed(&s, 1000, 1000);
    last_features(f);
    CHECK(f[F_EV_GAP] == 2.0f);
    CHECK(f[F_BAD_RECENT] == 0.0f);
}

/* A reading taken before the command was signed shows up in the lead, however fast it is relayed. */
static void saved_reading_lead(void)
{
    float f[SCREEN_FEATURES];
    timed_setup(2, SCREEN_OBSERVE);
    for (int i = 0; i < 3; i++) {
        send_timed(&s, 10000, 5000);
        sim_advance(&s, 1000000);
    }
    const signed_t saved = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 400000);
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
    snprintf(body, sizeof(body), "C1|auth01|%" PRId64 "|%s|50|2000|4095", s.now_us / 1000, ZERO_NONCE);
    suite_hmac_sign(s.akeys.op_hmac, body, tag, sizeof(tag));
    sim_advance(&s, 15000);
    snprintf(line, sizeof(line), "req %s %s %s %s", body, tag, saved.body, saved.tag);
    send(&s, line);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL); /* the base rules accept it */
    last_features(f);
    /* 400 ms before signing, plus the 5 ms by which honest readings follow their command */
    CHECK(f[F_LEAD] == 405.0f);
}

static void challenge_features(void)
{
    float f[SCREEN_FEATURES];
    timed_setup(3, SCREEN_OBSERVE);
    sim_authority_command(&s, "chal");
    sim_authority_command(&s, "chal");
    send_timed(&s, 300000, 100000);
    last_features(f);
    CHECK(f[F_CHALS] == 3.0f);
    CHECK(f[F_CHAL_AGE] == 400.0f);
}

/* A veto comes after the base checks, uses the command up and causes no pulse. */
static void veto_only(void)
{
    timed_setup(2, SCREEN_ENFORCE);
    screen_model_t *m = &s.model;
    memset(m, 0, sizeof(*m));
    m->upper[F_CMD_LATE].n = 1;
    m->upper[F_CMD_LATE].at[0] = 500.0f;
    m->upper[F_CMD_LATE].s[0] = 10.0f;
    m->top_k = 2;
    m->tau = 5.0f;
    m->bias[2] = 1.0f;
    m->mask[EV_SCREENED] = 1u << 2;
    m->mask[EV_OK] = 1u << 0;
    s.screen.model = m;
    send_timed(&s, 1000, 1000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
    CHECK_STR(field("SCR,", 3), "0");
    sim_advance(&s, 1000000);
    const uint64_t stored = s.auth.stored.cmd_ctr;
    const int pulses = s.pulses_total;
    send_timed(&s, 900000, 1000);
    CHECK(strstr(s.out, "RES,REJECT,SCREENED") != NULL);
    CHECK_STR(field("SCR,", 3), "2");
    CHECK_EQ(s.pulses_total, pulses);
    CHECK(s.auth.stored.cmd_ctr > stored);
    CHECK_EQ(s.auth.stored.phase, STATE_NONE);
    /* observe mode never vetoes */
    sim_authority_command(&s, "screen 1");
    sim_advance(&s, 1000000);
    send_timed(&s, 1000, 1000);
    sim_advance(&s, 1000000);
    send_timed(&s, 900000, 1000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
}

/* P-safe: with random models and random gateway behaviour, whatever the screened authority accepts,
 * an unscreened copy in the same base state accepts too. */
static void never_accepts_more(void)
{
    static sim_t plain;
    long vetoes = 0, accepts = 0;
    for (int round = 0; round < 40; round++) {
        timed_setup((int)(rnd() % 4), SCREEN_ENFORCE);
        random_model(&s.model);
        s.model.tau = (float)(rnd() % 80) / 10.0f;
        s.screen.model = &s.model;
        for (int step = 0; step < 30; step++) {
            if (rnd() % 4 != 0) {
                char nonce[EV_NONCE_HEX + 1];
                challenge(&s, nonce);
                const signed_t cmd = op_command(&s, nonce, rnd() % 8 == 0 ? 500 : 20);
                const signed_t ev = sensor_evidence(&s, nonce);
                build_line(&s, line, sizeof(line), &cmd, &ev, s.phys);
            } /* otherwise repeat the previous line */
            sim_advance(&s, rnd() % 3000000);
            s.phys = (rnd() % 5 == 0) ? 100 : 3000;
            memcpy(&plain, &s, sizeof(s));
            plain.auth.p.ctx = &plain;
            plain.auth.screen = NULL;
            plain.sensor.p.ctx = &plain;
            const reply_t with = send(&s, line);
            const reply_t without = send(&plain, line);
            accepts += with.accepted;
            vetoes += strcmp(with.reason, "SCREENED") == 0;
            CHECK(!with.accepted || without.accepted);
            CHECK(with.accepted == without.accepted || strcmp(with.reason, "SCREENED") == 0);
            if (strcmp(with.reason, "SCREENED") == 0) {
                CHECK(without.accepted);
            }
        }
    }
    CHECK(vetoes > 0);
    CHECK(accepts > 0);
}

static void timed_evidence_message(void)
{
    msg_evidence_t e;
    CHECK(msg_parse_evidence("E2|sens01|5|0123456789abcdef0123456789abcdef|7|12345", &e));
    CHECK(e.has_ms && e.ms == 12345 && e.value == 7);
    CHECK(msg_parse_evidence("E1|sens01|5|0123456789abcdef0123456789abcdef|7", &e));
    CHECK(!e.has_ms);
    CHECK(!msg_parse_evidence("E1|sens01|5|0123456789abcdef0123456789abcdef|7|1", &e));
    CHECK(!msg_parse_evidence("E2|sens01|5|0123456789abcdef0123456789abcdef|7", &e));
    CHECK(!msg_parse_evidence("E2|sens01|5|0123456789abcdef0123456789abcdef|7|01", &e));
    CHECK(!msg_parse_evidence("E3|sens01|5|0123456789abcdef0123456789abcdef|7|1", &e));
    char out[EV_BODY_MAX + 1];
    e.has_ms = true;
    e.ms = 99;
    CHECK(msg_format_evidence(&e, out, sizeof(out)));
    CHECK_STR(out, "E2|sens01|5|0123456789abcdef0123456789abcdef|7|99");
    CHECK(!msg_format_evidence(&e, out, strlen(out)));
}

/* A name-only feature is shown to the classifier but cannot raise the score. */
static void name_only_never_scores(void)
{
    static screen_t sc;
    static screen_model_t m;
    for (int round = 0; round < 300; round++) {
        random_model(&m);
        m.name_only = rnd() & ((1u << SCREEN_FEATURES) - 1u);
        memset(&sc, 0, sizeof(sc));
        sc.mode = SCREEN_ENFORCE;
        sc.model = &m;
        sc.chals = rnd() % 2000;
        sc.requests = rnd() % 12;
        const screen_obs_t o = { .t_us = 5000000, .cmd_auth = true, .cmd_ctr = 1, .pulse_ms = rnd() % 200,
                                 .value = -1 };
        screen_score(&sc, &o);
        float counted[SCREEN_FEATURES];
        for (int j = 0; j < SCREEN_FEATURES; j++) {
            CHECK(sc.last.s[j] == screen_surprisal(&m, j, sc.last.f[j]));
            counted[j] = (m.name_only & (1u << j)) ? 0.0f : sc.last.s[j];
        }
        CHECK(sc.last.score == screen_top_sum(counted, m.top_k));
    }
}

/* P-isolate: with the deployed name-only features, neither requests in which nothing authenticates nor
 * extra challenges change the score of a later request, however many there are. */
static void unauthenticated_cannot_interfere(void)
{
    static screen_t clean, flooded;
    static screen_model_t m;
    for (int round = 0; round < 200; round++) {
        random_model(&m);
        m.name_only = (1u << F_CHALS) | (1u << F_BAD_RECENT) | (1u << F_RATE) | (1u << F_YOUNG) |
                      (1u << F_EV_GAP) | (1u << F_VALUE_JUMP);
        memset(&clean, 0, sizeof(clean));
        clean.mode = SCREEN_ENFORCE;
        clean.model = &m;
        screen_obs_t good = { .t_us = 2000000, .cmd_auth = true, .cmd_ctr = 1000, .pulse_ms = 50,
                              .ev_present = true, .ev_auth = true, .ev_ctr = (1ull << 32) | 1,
                              .ev_has_ms = true, .ev_ms = 500, .value = 3000 };
        screen_score(&clean, &good);
        screen_finish(&clean, &good, EV_OK);
        memcpy(&flooded, &clean, sizeof(clean));
        int64_t t = 2000000;
        for (uint32_t i = 0, n = 1 + rnd() % 60; i < n; i++) {
            t += rnd() % 100000;
            const screen_obs_t junk = { .t_us = t, .cmd_ctr = rnd(), .pulse_ms = rnd(), .ev_present = true,
                                        .ev_ctr = (uint64_t)rnd() << 32, .ev_has_ms = true, .ev_ms = rnd(),
                                        .value = -1 };
            screen_score(&flooded, &junk);
            screen_finish(&flooded, &junk, EV_BAD_CMD_TAG);
            screen_challenge_issued(&flooded);
        }
        good.t_us = t + rnd() % 2000000;
        good.cmd_ctr += (uint64_t)(good.t_us / 1000);
        good.ev_ctr += 1 + rnd() % 3;
        good.ev_ms += (uint64_t)(good.t_us / 1000);
        screen_score(&clean, &good);
        screen_score(&flooded, &good);
        CHECK(clean.last.score == flooded.last.score);
    }
}

/* A genuine reading saved from an earlier node boot leaves the node clock estimate alone. */
static void old_boot_reading(void)
{
    static screen_t sc;
    memset(&sc, 0, sizeof(sc));
    const screen_obs_t now = { .t_us = 9000000, .cmd_auth = true, .cmd_ctr = 100, .ev_present = true,
                               .ev_auth = true, .ev_ctr = (5ull << 32) | 1, .ev_has_ms = true, .ev_ms = 8000,
                               .value = 3000 };
    screen_finish(&sc, &now, EV_OK);
    screen_obs_t saved = now;
    saved.ev_ctr = (4ull << 32) | 9;
    saved.ev_ms = 100;
    screen_finish(&sc, &saved, EV_STALE_EV);
    CHECK(sc.ev_off_boot == 5 && sc.ev_off_ms == 1000);
    screen_obs_t late = now;
    late.t_us = 20000000;
    late.ev_ctr += 1;
    late.ev_ms = 12000;
    screen_score(&sc, &late);
    CHECK(sc.last.f[F_EV_LATE] == 6999.0f); /* 7 s, less 1 ms of drift allowance for 11 s */
    /* a newer boot does replace it */
    late.ev_ctr = (6ull << 32) | 1;
    late.ev_ms = 50;
    screen_finish(&sc, &late, EV_OK);
    CHECK(sc.ev_off_boot == 6 && sc.ev_off_ms == 19950);
}

/* Clocks drifting apart by 40 ppm for a day leave a prompt command looking prompt. */
static void clock_drift(void)
{
    static screen_t sc;
    memset(&sc, 0, sizeof(sc));
    for (int64_t k = 0; k <= 24 * 360; k++) { /* one command every 10 s */
        const int64_t t_us = 1000000 + k * 10000000;
        /* the operator's clock runs 40 ppm slow; each command takes 50 ms */
        const screen_obs_t o = { .t_us = t_us, .cmd_auth = true,
                                 .cmd_ctr = (uint64_t)((t_us - t_us / 25000) / 1000 - 50), .value = -1 };
        screen_score(&sc, &o);
        CHECK(sc.last.f[F_CMD_LATE] <= 2.0f);
        screen_finish(&sc, &o, EV_OK);
    }
}

/* A vetoed command stays refused, and one veto does not bring on the next. Without freshness checks the
 * screen's own memory refuses it; with a stored counter the base rules do. */
static void no_lockout_in(int fresh)
{
    float f[SCREEN_FEATURES];
    timed_setup(fresh, SCREEN_ENFORCE);
    screen_model_t *m = &s.model;
    memset(m, 0, sizeof(*m));
    m->upper[F_EV_GAP].n = 1;
    m->upper[F_EV_GAP].at[0] = 5.0f;
    m->upper[F_EV_GAP].s[0] = 10.0f;
    m->top_k = 2;
    m->tau = 5.0f;
    s.screen.model = m;
    send_timed(&s, 1000, 1000);
    for (int i = 0; i < 20; i++) {
        sensor_evidence(&s, ZERO_NONCE); /* readings nobody delivers */
    }
    sim_advance(&s, 1000000);
    send_timed(&s, 1000, 1000);
    CHECK(strstr(s.out, "RES,REJECT,SCREENED") != NULL);
    static char vetoed[EV_LINE_MAX];
    memcpy(vetoed, line, sizeof(vetoed));
    send(&s, vetoed); /* the same message again: its gap is now zero, but it stays refused */
    if (fresh == 2) {
        CHECK(strstr(s.out, "RES,REJECT,STALE_CMD") != NULL);
    } else {
        CHECK(strstr(s.out, "RES,REJECT,SCREENED") != NULL);
        last_features(f);
        CHECK(f[F_EV_GAP] == 0.0f);
    }
    sim_advance(&s, 1000000);
    send_timed(&s, 1000, 1000); /* the next good command is carried out */
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
}

static void veto_no_lockout(void)
{
    no_lockout_in(0);
    no_lockout_in(2);
}

/* A model that vetoes a command arriving 0.5 s later than usual. */
static void late_model(void)
{
    screen_model_t *m = &s.model;
    memset(m, 0, sizeof(*m));
    m->upper[F_CMD_LATE].n = 1;
    m->upper[F_CMD_LATE].at[0] = 500.0f;
    m->upper[F_CMD_LATE].s[0] = 10.0f;
    m->top_k = 2;
    m->tau = 5.0f;
    s.screen.model = m;
}

/* With a stored counter a veto survives a restart: neither the command nor its reading can be used
 * again, although the screen has forgotten everything. Nothing is left pending in the journal. */
static void veto_survives_reset(void)
{
    static char vetoed[EV_LINE_MAX];
    for (int journal = 0; journal <= 1; journal++) {
        timed_setup(2, SCREEN_ENFORCE);
        if (journal) {
            sim_authority_command(&s, "journal 1");
            CHECK_STR(s.out, "#OK\n");
        }
        late_model();
        send_timed(&s, 1000, 1000);
        sim_advance(&s, 1000000);
        send_timed(&s, 900000, 1000);
        CHECK(strstr(s.out, "RES,REJECT,SCREENED") != NULL);
        memcpy(vetoed, line, sizeof(vetoed));
        const int pulses = s.pulses_total;
        sim_reset_authority(&s);
        CHECK_EQ(s.auth.stored.phase, STATE_NONE);
        sim_advance(&s, 1000000);
        send(&s, vetoed);
        CHECK(strstr(s.out, "RES,REJECT,STALE_CMD") != NULL);
        const char *ev = strstr(vetoed, " E2|");
        CHECK(ev != NULL);
        signed_t again;
        snprintf(again.body, sizeof(again.body), "C1|auth01|%" PRId64 "|%s|50|2000|4095", s.now_us / 1000,
                 ZERO_NONCE);
        suite_hmac_sign(s.akeys.op_hmac, again.body, again.tag, sizeof(again.tag));
        snprintf(line, sizeof(line), "req %s %s%s", again.body, again.tag, ev != NULL ? ev : "");
        send(&s, line);
        CHECK(strstr(s.out, "RES,REJECT,STALE_EV") != NULL);
        CHECK_EQ(s.pulses_total, pulses);
    }
}

/* The limit of that, stated so that nobody assumes otherwise: a command held back and first delivered
 * just after a restart meets a screen with no clock estimate, and is accepted. */
static void delay_after_reset_is_not_seen(void)
{
    timed_setup(2, SCREEN_ENFORCE);
    late_model();
    send_timed(&s, 1000, 1000);
    sim_advance(&s, 1000000);
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
    snprintf(body, sizeof(body), "C1|auth01|%" PRId64 "|%s|50|2000|4095", s.now_us / 1000, ZERO_NONCE);
    suite_hmac_sign(s.akeys.op_hmac, body, tag, sizeof(tag));
    const signed_t ev = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 30000000); /* held for 30 s */
    sim_reset_authority(&s);
    sim_advance(&s, 1000000);
    snprintf(line, sizeof(line), "req %s %s %s %s", body, tag, ev.body, ev.tag);
    send(&s, line);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
}

static void off_by_default(void)
{
    setup(&s, 'C', 2);
    fresh_request(&s, line, sizeof(line), 50);
    send(&s, line);
    CHECK(strstr(s.out, "SCR,") == NULL);
}

int main(void)
{
    RUN(steps);
    RUN(top_sum);
    RUN(monotone);
    RUN(history_features);
    RUN(challenge_features);
    RUN(saved_reading_lead);
    RUN(veto_only);
    RUN(never_accepts_more);
    RUN(name_only_never_scores);
    RUN(unauthenticated_cannot_interfere);
    RUN(old_boot_reading);
    RUN(clock_drift);
    RUN(veto_no_lockout);
    RUN(veto_survives_reset);
    RUN(delay_after_reset_is_not_seen);
    RUN(timed_evidence_message);
    RUN(off_by_default);
    return check_report("screen");
}

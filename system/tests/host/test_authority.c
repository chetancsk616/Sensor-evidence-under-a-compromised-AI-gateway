/* The decision pipeline on the simulated platform: each reason, each failure path, the journal. */
#include "helpers.h"

static sim_t s;
static char line[EV_LINE_MAX];

#define EXPECT(line_, reason_)                \
    do {                                      \
        const reply_t r_ = send(&s, (line_)); \
        CHECK(r_.replied);                    \
        CHECK_STR(r_.reason, (reason_));      \
    } while (0)

static void accepts_each_architecture_and_variant(void)
{
    for (const char *a = "ABC"; *a; a++) {
        for (int f = 0; f <= 3; f++) {
            setup(&s, *a, f);
            fresh_request(&s, line, sizeof(line), 50);
            EXPECT(line, "OK");
            CHECK_EQ(s.pulses_total, 1);
            sim_advance(&s, 49999);
            CHECK(s.line_high);
            sim_advance(&s, 1);
            CHECK(!s.line_high);
            CHECK_EQ(s.obs_widths[0], 50000);
        }
    }
}

static void form_and_authentication(void)
{
    setup(&s, 'C', 3);
    EXPECT("req", "BAD_FORM");
    EXPECT("req a", "BAD_FORM");
    EXPECT("req a b", "BAD_FORM");
    EXPECT("req a b c", "BAD_FORM");
    EXPECT("req a b c d", "BAD_CMD_TAG");
    fresh_request(&s, line, sizeof(line), 50);
    char *p = strchr(line, '|') + 1;
    *p = *p == 'a' ? 'b' : 'a';
    EXPECT(line, "BAD_CMD_TAG");
    CHECK_EQ(s.pulses_total, 0);
}

static void authentic_but_malformed_or_misaddressed(void)
{
    setup(&s, 'B', 0);
    signed_t m;
    strcpy(m.body, "C1|auth01|x");
    suite_hmac_sign(s.akeys.op_hmac, m.body, m.tag, sizeof(m.tag));
    snprintf(line, sizeof(line), "req %s %s", m.body, m.tag);
    EXPECT(line, "BAD_CMD_FIELDS");
    m = op_command_for(&s, "auth02", ZERO_NONCE, 50);
    snprintf(line, sizeof(line), "req %s %s", m.body, m.tag);
    EXPECT(line, "WRONG_DEVICE");
    CHECK_EQ(s.pulses_total, 0);
}

static void gateway_value_checks(void)
{
    setup(&s, 'A', 0);
    const signed_t m = op_command(&s, ZERO_NONCE, 50);
    snprintf(line, sizeof(line), "req %s %s 4096", m.body, m.tag);
    EXPECT(line, "BAD_VALUE");
    snprintf(line, sizeof(line), "req %s %s -1", m.body, m.tag);
    EXPECT(line, "BAD_VALUE");
    snprintf(line, sizeof(line), "req %s %s 10", m.body, m.tag);
    EXPECT(line, "CONDITION");
}

static void evidence_checks(void)
{
    char nonce[EV_NONCE_HEX + 1];
    setup(&s, 'C', 3);
    challenge(&s, nonce);
    const signed_t cmd = op_command(&s, nonce, 50);
    signed_t ev = sensor_evidence(&s, nonce);

    signed_t bad = ev;
    bad.body[strlen(bad.body) - 1] ^= 1;
    build_line(&s, line, sizeof(line), &cmd, &bad, 0);
    EXPECT(line, "BAD_EV_TAG");

    strcpy(bad.body, "E1|sens01|oops");
    suite_hmac_sign(s.skeys.ev_hmac, bad.body, bad.tag, sizeof(bad.tag));
    build_line(&s, line, sizeof(line), &cmd, &bad, 0);
    EXPECT(line, "BAD_EV_FIELDS");

    snprintf(bad.body, sizeof(bad.body), "E1|sens02|1|%s|3000", nonce);
    suite_hmac_sign(s.skeys.ev_hmac, bad.body, bad.tag, sizeof(bad.tag));
    build_line(&s, line, sizeof(line), &cmd, &bad, 0);
    EXPECT(line, "WRONG_NODE");

    const signed_t other = sensor_evidence(&s, ZERO_NONCE);
    build_line(&s, line, sizeof(line), &cmd, &other, 0);
    EXPECT(line, "STALE_EV");

    /* the failed attempts did not consume the challenge */
    build_line(&s, line, sizeof(line), &cmd, &ev, 0);
    EXPECT(line, "OK");
    sim_advance(&s, 1000000);
    EXPECT(line, "NO_CHAL");
}

/* A reading saved while the value was high and never used, paired later with a new command. */
static void stockpiled_evidence(void)
{
    for (int f = 0; f <= 3; f++) {
        char nonce[EV_NONCE_HEX + 1];
        setup(&s, 'C', f);
        challenge(&s, nonce);
        const signed_t saved = sensor_evidence(&s, nonce);
        sim_advance(&s, 3600ll * 1000000); /* an hour later */
        s.phys = 100;
        challenge(&s, nonce);
        const signed_t cmd = op_command(&s, nonce, 50);
        build_line(&s, line, sizeof(line), &cmd, &saved, 0);
        EXPECT(line, f == 3 ? "STALE_EV" : "OK");
        CHECK_EQ(s.pulses_total, f == 3 ? 0 : 1);
    }
}

static void challenge_expiry(void)
{
    setup(&s, 'C', 3);
    fresh_request(&s, line, sizeof(line), 50);
    sim_advance(&s, 2000001);
    EXPECT(line, "CHAL_EXPIRED");
    CHECK_EQ(s.pulses_total, 0);
}

static void failures_close(void)
{
    setup(&s, 'B', 3);
    s.fail_random = true;
    sim_authority_command(&s, "chal");
    CHECK_STR(s.out, "#ERR,no challenge\n");
    s.fail_random = false;

    fresh_request(&s, line, sizeof(line), 50);
    s.fail_sensor = true;
    EXPECT(line, "SENSOR_FAIL");
    s.fail_sensor = false;
    s.fail_actuate = true;
    EXPECT(line, "ACT_FAIL");
    CHECK(!s.auth.pulsing);
    EXPECT(line, "NO_CHAL"); /* consumed: a failed actuation is not retried by replay */

    setup(&s, 'B', 2);
    fresh_request(&s, line, sizeof(line), 50);
    s.fail_store = true;
    EXPECT(line, "STORE_FAIL");
    CHECK_EQ(s.pulses_total, 0);
    CHECK_EQ(s.auth.stored.cmd_ctr, 0);
    s.fail_store = false;
    EXPECT(line, "OK");
}

static void unreadable_state_refuses_everything(void)
{
    for (int how = 0; how < 3; how++) {
        setup(&s, 'B', 2);
        fresh_request(&s, line, sizeof(line), 50);
        EXPECT(line, "OK");
        sim_advance(&s, 100000);
        if (how == 0) {
            s.flash[9] ^= 1; /* corrupted */
        } else if (how == 1) {
            s.flash_len = 7; /* truncated */
        } else {
            s.fail_load = true;
        }
        sim_reset_authority(&s);
        sim_advance(&s, 1000000);
        CHECK(!s.auth.ready);
        EXPECT(line, "NOT_READY"); /* not "counter 0, so the replay is new" */
        CHECK_EQ(s.pulses_total, 1);
        sim_authority_command(&s, "chal");
        CHECK(strncmp(s.out, "#ERR", 4) == 0);
        s.fail_load = false;
        sim_authority_command(&s, "clear"); /* deliberate recovery by the test harness */
        CHECK(s.auth.ready);
    }
}

static void counters_survive_only_when_stored(void)
{
    for (int f = 1; f <= 2; f++) {
        setup(&s, 'C', f);
        fresh_request(&s, line, sizeof(line), 50);
        EXPECT(line, "OK");
        sim_advance(&s, 1000000);
        EXPECT(line, "STALE_CMD");
        sim_reset_authority(&s);
        sim_advance(&s, 1000000);
        EXPECT(line, f == 1 ? "OK" : "STALE_CMD");
    }
}

static void evidence_counter_kept_outside_c(void)
{
    setup(&s, 'C', 2);
    fresh_request(&s, line, sizeof(line), 50);
    EXPECT(line, "OK");
    const uint64_t ev = s.auth.stored.ev_ctr;
    CHECK(ev != 0);
    sim_advance(&s, 1000000);
    set_mode(&s, 'B', 2);
    fresh_request(&s, line, sizeof(line), 50);
    EXPECT(line, "OK");
    CHECK(s.auth.stored.ev_ctr == ev); /* a command without evidence must not rewind it */
}

static void stores_only_when_needed(void)
{
    for (int journal = 0; journal <= 1; journal++) {
        for (int f = 0; f <= 3; f++) {
            setup(&s, 'B', f);
            sim_authority_command(&s, journal ? "journal 1" : "journal 0");
            fresh_request(&s, line, sizeof(line), 50);
            EXPECT(line, "OK");
            sim_advance(&s, 100000);
            CHECK_EQ(s.stores, journal ? 2 : (f == 2 ? 1 : 0));
        }
    }
}

static unsigned receipt_state(uint64_t *ctr)
{
    sim_authority_command(&s, "receipt " ZERO_NONCE);
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
    unsigned boot = 0, state = 99;
    CHECK(sscanf(s.out, "RCPT,%160[^,],%128s", body, tag) == 2);
    CHECK(suite_hmac_verify(s.akeys.receipt_hmac, body, tag));
    CHECK(sscanf(body, "R1|auth01|" ZERO_NONCE "|%u|%" SCNu64 "|%u", &boot, ctr, &state) == 3);
    CHECK_EQ(boot, s.auth_boot);
    return state;
}

static void journal_and_receipts(void)
{
    uint64_t ctr = 1;
    setup(&s, 'C', 3);
    sim_authority_command(&s, "receipt " ZERO_NONCE);
    CHECK_STR(s.out, "#ERR,no receipt\n"); /* journal off */
    sim_authority_command(&s, "journal 1");
    CHECK_EQ(receipt_state(&ctr), STATE_NONE);
    sim_authority_command(&s, "receipt short");
    CHECK_STR(s.out, "#ERR,no receipt\n");

    fresh_request(&s, line, sizeof(line), 50);
    EXPECT(line, "OK");
    CHECK_EQ(receipt_state(&ctr), STATE_PENDING);
    CHECK_EQ(ctr, g_op_ctr);
    sim_advance(&s, 100000);
    CHECK_EQ(receipt_state(&ctr), STATE_DONE);

    sim_advance(&s, 1000000);
    fresh_request(&s, line, sizeof(line), 50);
    EXPECT(line, "OK");
    sim_advance(&s, 10000);
    sim_reset_authority(&s); /* mid-pulse */
    CHECK_EQ(receipt_state(&ctr), STATE_INTERRUPTED);
    CHECK_EQ(ctr, g_op_ctr);
    sim_reset_authority(&s);
    CHECK_EQ(receipt_state(&ctr), STATE_INTERRUPTED); /* still reported after another restart */
}

static void done_is_retried(void)
{
    uint64_t ctr;
    setup(&s, 'B', 3);
    sim_authority_command(&s, "journal 1");
    fresh_request(&s, line, sizeof(line), 50);
    EXPECT(line, "OK");
    s.fail_store = true;
    sim_advance(&s, 100000);
    CHECK_EQ(s.auth.stored.phase, STATE_PENDING);
    s.fail_store = false;
    CHECK_EQ(receipt_state(&ctr), STATE_DONE);
}

static void act_first_order(void)
{
    setup(&s, 'B', 2);
    sim_authority_command(&s, "order after");
    fresh_request(&s, line, sizeof(line), 50);
    s.fail_store = true;
    EXPECT(line, "STORE_FAIL");
    CHECK_EQ(s.pulses_total, 1); /* why this order is unsafe */
}

static void configuration_validation(void)
{
    setup(&s, 'C', 3);
    static const char *const BAD[] = { "mode D 1",   "mode C 4",  "mode C -",  "mode CC 1",  "mode C",
                                       "window x",   "window",    "samples 4", "samples 33", "samples 0",
                                       "order maybe", "journal 2", "cooldown -1", "chal now", "clear all" };
    for (size_t i = 0; i < sizeof(BAD) / sizeof(BAD[0]); i++) {
        sim_authority_command(&s, BAD[i]);
        CHECK(strncmp(s.out, "#ERR", 4) == 0);
    }
    CHECK_EQ(s.auth.cfg.arch, 'C');
    CHECK_EQ(s.auth.cfg.fresh, 3);
    CHECK_EQ(s.auth.cfg.sensor_samples, 15);
    static const char *const GOOD[] = { "window 500", "cooldown 0", "samples 3", "order after", "order before", "info" };
    for (size_t i = 0; i < sizeof(GOOD) / sizeof(GOOD[0]); i++) {
        sim_authority_command(&s, GOOD[i]);
        CHECK(strstr(s.out, "#OK") != NULL);
    }
    CHECK(!sim_authority_command(&s, "restart")); /* left to the platform */
    CHECK(!sim_authority_command(&s, "averyveryverylongcommand"));
    CHECK(!sim_authority_command(&s, " req"));
}

static void mode_change_drops_challenge(void)
{
    setup(&s, 'B', 3);
    fresh_request(&s, line, sizeof(line), 50);
    set_mode(&s, 'B', 3);
    EXPECT(line, "NO_CHAL");
}

int main(void)
{
    RUN(accepts_each_architecture_and_variant);
    RUN(form_and_authentication);
    RUN(authentic_but_malformed_or_misaddressed);
    RUN(gateway_value_checks);
    RUN(evidence_checks);
    RUN(stockpiled_evidence);
    RUN(challenge_expiry);
    RUN(failures_close);
    RUN(unreadable_state_refuses_everything);
    RUN(counters_survive_only_when_stored);
    RUN(evidence_counter_kept_outside_c);
    RUN(stores_only_when_needed);
    RUN(journal_and_receipts);
    RUN(done_is_retried);
    RUN(act_first_order);
    RUN(configuration_validation);
    RUN(mode_change_drops_challenge);
    return check_report("authority");
}

/* Resets the authority at every crash opportunity inside a request, then replays the request.
 * Prints one CRASH line per configuration so the counts can be reported. */
#include "helpers.h"

static sim_t s;
static char line[EV_LINE_MAX];

typedef struct {
    int points, acted_0, acted_1, acted_2, silent_loss;
} tally_t;

static tally_t sweep(char arch, int fresh, int order, int journal)
{
    tally_t t = { 0 };
    for (int k = 0; k < 100; k++) {
        setup(&s, arch, fresh);
        sim_authority_command(&s, order ? "order after" : "order before");
        sim_authority_command(&s, journal ? "journal 1" : "journal 0");
        fresh_request(&s, line, sizeof(line), 50);
        s.crash_at = k;
        send(&s, line);
        if (!s.crashed) {
            break; /* k is past the last opportunity */
        }
        t.points++;
        sim_advance(&s, 1000000);
        if (fresh == 3) {
            char nonce[EV_NONCE_HEX + 1];
            challenge(&s, nonce); /* the gateway opens a new challenge before replaying */
        }
        send(&s, line); /* replay */
        sim_advance(&s, 1000000);
        const int acted = s.pulses_total;
        t.acted_0 += acted == 0;
        t.acted_1 += acted == 1;
        t.acted_2 += acted >= 2;
        /* lost without any record the operator could read */
        if (acted == 0 && s.auth.stored.phase != STATE_INTERRUPTED) {
            t.silent_loss += s.auth.stored.cmd_ctr == g_op_ctr || fresh == 3;
        }
        if (journal && order == 0 && s.auth.stored.cmd_ctr == g_op_ctr) {
            CHECK(s.auth.stored.phase == STATE_INTERRUPTED || s.auth.stored.phase == STATE_DONE ||
                  s.auth.stored.phase == STATE_PENDING);
        }
    }
    CHECK(t.points > 0);
    CHECK(t.points < 100);
    printf("CRASH,%c,%d,%s,%d,%d,%d,%d,%d,%d\n", arch, fresh, order ? "after" : "before", journal, t.points,
           t.acted_0, t.acted_1, t.acted_2, t.silent_loss);
    return t;
}

static void commit_first_never_repeats_when_state_outlives_reset(void)
{
    for (const char *a = "ABC"; *a; a++) {
        for (int journal = 0; journal <= 1; journal++) {
            CHECK_EQ(sweep(*a, 2, 0, journal).acted_2, 0);
            CHECK_EQ(sweep(*a, 3, 0, journal).acted_2, 0);
        }
    }
}

static void weak_designs_repeat(void)
{
    for (const char *a = "ABC"; *a; a++) {
        for (int journal = 0; journal <= 1; journal++) {
            CHECK(sweep(*a, 0, 0, journal).acted_2 > 0);
            CHECK(sweep(*a, 1, 0, journal).acted_2 > 0);
            CHECK(sweep(*a, 2, 1, journal).acted_2 > 0); /* acting first breaks the stored counter */
        }
    }
}

static void challenge_does_not_repeat_in_either_order(void)
{
    for (const char *a = "ABC"; *a; a++) {
        CHECK_EQ(sweep(*a, 3, 1, 0).acted_2, 0);
        CHECK_EQ(sweep(*a, 3, 1, 1).acted_2, 0);
    }
}

static void interrupted_work_is_reported(void)
{
    /* With the journal on and commit first, every reset after the commit leaves a trace. */
    for (int k = 0; k < 100; k++) {
        setup(&s, 'C', 3);
        sim_authority_command(&s, "journal 1");
        fresh_request(&s, line, sizeof(line), 50);
        const uint64_t ctr = g_op_ctr;
        s.crash_at = k;
        send(&s, line);
        if (!s.crashed) {
            break;
        }
        const bool recorded = s.auth.stored.cmd_ctr == ctr;
        const bool acted = s.pulses_total > 0;
        CHECK(!acted || recorded); /* nothing happens that the journal does not know about */
        if (recorded) {
            CHECK_EQ(s.auth.stored.phase, STATE_INTERRUPTED);
        }
    }
}

static void torn_write_fails_closed(void)
{
    /* If the storage layer broke atomicity, the authority must refuse rather than reset to zero. */
    for (int f = 2; f <= 3; f++) {
        setup(&s, 'C', f);
        sim_authority_command(&s, "journal 1");
        fresh_request(&s, line, sizeof(line), 50);
        s.torn_store = true;
        send(&s, line);
        CHECK(s.crashed);
        CHECK(!s.auth.ready);
        sim_advance(&s, 1000000);
        const reply_t r = send(&s, line);
        CHECK_STR(r.reason, "NOT_READY");
        CHECK_EQ(s.pulses_total, 0);
    }
}

static void repeated_resets(void)
{
    /* Two resets in a row, at every pair of points, still never repeat under F2. */
    for (int i = 0; i < 20; i++) {
        for (int j = 0; j < 20; j++) {
            setup(&s, 'C', 2);
            sim_authority_command(&s, "journal 1");
            fresh_request(&s, line, sizeof(line), 50);
            s.crash_at = i;
            send(&s, line);
            sim_advance(&s, 1000000);
            s.crash_at = j;
            send(&s, line);
            sim_advance(&s, 1000000);
            send(&s, line);
            CHECK(s.pulses_total <= 1);
        }
    }
}

int main(void)
{
    printf("CRASH,arch,fresh,order,journal,points,acted0,acted1,acted2plus,silent_loss\n");
    RUN(commit_first_never_repeats_when_state_outlives_reset);
    RUN(weak_designs_repeat);
    RUN(challenge_does_not_repeat_in_either_order);
    RUN(interrupted_work_is_reported);
    RUN(torn_write_fails_closed);
    RUN(repeated_resets);
    return check_report("reset_injection");
}

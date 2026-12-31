/* The rate-bound monitor: the pair rule, the history, its soundness under its assumptions, the
 * authority's responses, and the cases that show what it cannot see. */
#include <math.h>
#include <time.h>

#include "helpers.h"
#include "ratemon.h"

static sim_t s;
static char line[EV_LINE_MAX];
static uint32_t seed = 9191;

static uint32_t rnd(void)
{
    seed = seed * 1103515245u + 12345u;
    return seed >> 8;
}

/* ------------------------------------------------------------------------------- the pair rule */
static void pair_limits(void)
{
    ratemon_bounds_t b = { 100, 0, 5, 0, 0 }; /* 100 counts/s, error 5 */
    /* 1000 ms apart: at most 1001 ms of true time, so 2*5 + 100.1 counts */
    CHECK(!ratemon_exceeds(&b, 100, 110, 1000));
    CHECK(ratemon_exceeds(&b, 100, 111, 1000));
    b.sample_ms = 99; /* 1100 ms */
    CHECK(!ratemon_exceeds(&b, 100, 120, 1000));
    CHECK(ratemon_exceeds(&b, 100, 121, 1000));
    b.sample_ms = 0;
    b.drift_ppm = 100000; /* 10%: 1001 + ceil(111.2) = 1113 ms */
    CHECK(!ratemon_exceeds(&b, 100, 121, 1000));
    CHECK(ratemon_exceeds(&b, 100, 122, 1000));
    b.drift_ppm = 0;
    CHECK(!ratemon_exceeds(&b, 100, 10, 0)); /* the error alone explains 2e */
    CHECK(ratemon_exceeds(&b, 100, 11, 0));
    CHECK(!ratemon_exceeds(&b, 100, -3000, 5)); /* a change the other way is not a fall */
    CHECK_EQ(ratemon_required(&b, 111, 1000), 101);
    CHECK_EQ(ratemon_required(&b, 10, 1000), 0);
    /* a bound of zero: any change beyond the error, however far apart */
    CHECK(ratemon_exceeds(&b, 0, 11, UINT64_MAX));
    CHECK(!ratemon_exceeds(&b, 0, 10, UINT64_MAX));
    /* extremes: no overflow (run under sanitizers too) */
    ratemon_bounds_t x = { 1, 1, 0, 100000, 1000000 };
    CHECK(!ratemon_exceeds(&x, 1, EV_ADC_MAX, UINT64_MAX));
    CHECK(!ratemon_exceeds(&x, 1000000, EV_ADC_MAX, UINT64_MAX));
    CHECK(ratemon_exceeds(&x, 0, EV_ADC_MAX, UINT64_MAX));
    CHECK(ratemon_required(&x, EV_ADC_MAX, UINT64_MAX) <= 1);
    x.noise = 1000000;
    CHECK(!ratemon_exceeds(&x, 0, EV_ADC_MAX, 0));
    x.noise = 0;
    x.sample_ms = 0;
    CHECK_EQ(ratemon_required(&x, EV_ADC_MAX, 0), RATEMON_RATE_MAX);
}

/* exceeds(rate) is the same statement as required > rate */
static void exceeds_matches_required(void)
{
    long both = 0;
    for (int i = 0; i < 300000; i++) {
        const ratemon_bounds_t b = { 0, 0, rnd() % 60, rnd() % 4 ? rnd() % 2000 : 0, rnd() % 50 };
        const uint32_t rate = rnd() % 5 == 0 ? 0 : rnd() % 3000;
        const int32_t delta = (int32_t)(rnd() % 8192) - 4095;
        const uint64_t dt = rnd() % 3 == 0 ? rnd() % 20000000 : rnd() % 20000;
        const uint32_t need = ratemon_required(&b, delta, dt);
        if (need == RATEMON_RATE_MAX) {
            continue;
        }
        const bool over = ratemon_exceeds(&b, rate, delta, dt);
        CHECK(over == (need > rate || (rate == 0 && (int64_t)delta > 2 * (int64_t)b.noise)));
        both += over;
    }
    CHECK(both > 1000);
}

/* ------------------------------------------------------------------------------- the history */
static ratemon_t m;
static const ratemon_bounds_t B = { 100, 0, 5, 0, 0 };

static ratemon_result_t offer(uint32_t boot, uint32_t seq, uint64_t ms, uint16_t value)
{
    return ratemon_observe(&m, &B, boot, seq, ms, value);
}

static void history_rules(void)
{
    ratemon_reset(&m);
    CHECK_EQ(offer(3, 10, 5000, 3000), RATEMON_FIRST);
    CHECK_EQ(offer(3, 10, 5000, 3000), RATEMON_DUPLICATE);
    CHECK_EQ(offer(3, 11, 6000, 2890), RATEMON_CONSISTENT); /* 110 in 1 s: on the limit */
    CHECK_EQ(offer(3, 12, 7000, 2778), RATEMON_VIOLATION);  /* 112 in 1 s */
    CHECK(m.need_fall >= 101);
    /* one sequence number with two contents, and times that run against the sequence */
    CHECK_EQ(offer(3, 10, 5000, 2999), RATEMON_CLOCK);
    CHECK_EQ(offer(3, 20, 4000, 3000), RATEMON_CLOCK);
    CHECK_EQ(offer(3, 5, 8000, 3000), RATEMON_CLOCK);
    /* an older boot is never compared, whatever it says */
    const uint32_t pairs = m.pairs;
    CHECK_EQ(offer(2, 999, 9000, 0), RATEMON_NOT_USED);
    CHECK_EQ(m.pairs, pairs);
    /* a newer boot starts again: nothing is compared across the restart */
    CHECK_EQ(offer(4, 1, 10, 100), RATEMON_FIRST);
    CHECK_EQ(offer(3, 13, 8000, 3000), RATEMON_NOT_USED);
    CHECK_EQ(offer(4, 2, 1010, 95), RATEMON_CONSISTENT);
    /* delivery out of order is judged by the node's order */
    ratemon_reset(&m);
    CHECK_EQ(offer(1, 8, 3000, 2000), RATEMON_FIRST);
    CHECK_EQ(offer(1, 7, 2000, 2500), RATEMON_VIOLATION);
    /* two readings in the same millisecond */
    ratemon_reset(&m);
    offer(1, 1, 100, 2000);
    CHECK_EQ(offer(1, 2, 100, 1990), RATEMON_CONSISTENT);
    CHECK_EQ(offer(1, 3, 100, 1979), RATEMON_VIOLATION);
    /* rising proves nothing without a rise bound, and is checked with one */
    ratemon_reset(&m);
    offer(1, 1, 0, 1000);
    CHECK_EQ(offer(1, 2, 1000, 4000), RATEMON_CONSISTENT);
    const ratemon_bounds_t both = { 100, 100, 5, 0, 0 };
    ratemon_reset(&m);
    ratemon_observe(&m, &both, 1, 1, 0, 1000);
    CHECK_EQ(ratemon_observe(&m, &both, 1, 2, 1000, 1111), RATEMON_VIOLATION);
    CHECK(m.need_rise >= 101 && m.need_fall == 0);
    /* time stamps at the top of the range */
    ratemon_reset(&m);
    offer(1, 1, 0, 4000);
    CHECK_EQ(offer(1, 2, UINT64_MAX, 100), RATEMON_CONSISTENT);
    CHECK_EQ(offer(1, UINT32_MAX, UINT64_MAX, 89), RATEMON_VIOLATION);
    /* a reading too close to a retained one to be kept is still compared with the next delivered */
    ratemon_reset(&m);
    offer(1, 1, 0, 3000);
    CHECK_EQ(offer(1, 2, 400, 3040), RATEMON_CONSISTENT);
    CHECK_EQ(m.n, 1);
    CHECK_EQ(offer(1, 2, 400, 3040), RATEMON_DUPLICATE);
    CHECK_EQ(offer(1, 2, 400, 3041), RATEMON_CLOCK);
    CHECK_EQ(offer(1, 3, 401, 3029), RATEMON_VIOLATION); /* only against the one at 400 */
}

static void retention(void)
{
    ratemon_reset(&m);
    for (uint32_t i = 1; i <= 2000; i++) { /* a relay delivering 100 readings per second of node time */
        offer(1, i, (uint64_t)i * 10, 3000);
    }
    CHECK_EQ(m.n, RATEMON_SLOTS);
    uint64_t lo = UINT64_MAX, hi = 0;
    for (uint32_t i = 0; i < m.n; i++) {
        lo = m.held[i].ms < lo ? m.held[i].ms : lo;
        hi = m.held[i].ms > hi ? m.held[i].ms : hi;
    }
    CHECK(hi - lo >= (RATEMON_SLOTS - 1) * (uint64_t)RATEMON_SPACING_MS);
    /* older readings than all held do not push newer ones out */
    offer(1, 1, 10, 3000);
    for (uint32_t i = 0; i < m.n; i++) {
        CHECK(m.held[i].ms >= lo);
    }
}

/* Soundness: whatever the order, repetition, drift, sampling delay and restarts, a quantity that obeys
 * the bounds never produces a contradiction; one that does not is reported only for pairs that truly
 * contradict them. Counts what the bounded history misses compared with keeping everything. */
#define KEPT 80
static void sound_and_how_often_blind(void)
{
    long honest = 0, broken = 0, flagged = 0, seen_by_all = 0, runs_all = 0, runs_mon = 0;
    for (int round = 0; round < 6000; round++) {
        const bool violating = round % 2 == 1;
        const bool bounded_rise = rnd() % 2;
        const ratemon_bounds_t b = { 50 + rnd() % 200, 0, 1 + rnd() % 30, rnd() % 2 ? 1 + rnd() % 2000 : 0, rnd() % 20 };
        ratemon_bounds_t bb = b;
        bb.rise_per_s = bounded_rise ? 50 + rnd() % 200 : 0;
        const double drift = ((double)(rnd() % 2001) - 1000.0) / 1000.0 * bb.drift_ppm * 1e-6;
        const double speed = violating ? 1.5 + (rnd() % 100) / 50.0 : 1.0; /* times the bound */
        static struct { uint32_t boot, seq; uint64_t ms; uint16_t value; } r[KEPT];
        double t = 0, level = 2000, node0 = rnd() % 100000, direction = -1;
        uint32_t boot = 1, seq = 0;
        for (int i = 0; i < KEPT; i++) {
            const double gap = (double)(rnd() % 1500000) / 1000.0; /* ms to the next sample */
            for (double left = gap; left > 0;) {                   /* move the quantity */
                const double step = left < 100 ? left : 100;
                const double up = bb.rise_per_s != 0 ? bb.rise_per_s : 3000.0;
                level += direction * (direction < 0 ? bb.fall_per_s : up) * speed * (rnd() % 1001) / 1000.0 *
                         step / 1000.0;
                if (level < 100 || (rnd() % 20 == 0)) {
                    direction = 1;
                }
                if (level > 3900 || (rnd() % 10 == 0)) {
                    direction = -1;
                }
                level = level < 0 ? 0 : level > 4095 ? 4095 : level;
                left -= step;
            }
            t += gap;
            if (rnd() % 60 == 0) {
                boot++;
                seq = 0;
                node0 = -t * (1.0 + drift) + rnd() % 1000; /* the node's clock starts again */
            }
            const double stamp = t + (bb.sample_ms ? (double)(rnd() % (bb.sample_ms * 1000)) / 1000.0 : 0.0);
            double v = floor(level + 0.5) + (double)((int)(rnd() % (2 * bb.noise + 1)) - (int)bb.noise);
            if (fabs(v - level) > bb.noise) { /* rounding must not break the error bound */
                v = bb.noise == 0 ? floor(level) : v + (v < level ? 1 : -1);
            }
            r[i].boot = boot;
            r[i].seq = ++seq;
            r[i].ms = (uint64_t)(node0 + stamp * (1.0 + drift));
            r[i].value = (uint16_t)(v < 0 ? 0 : v > 4095 ? 4095 : v);
            t = stamp; /* the next sample is taken after this one was stamped */
        }
        bool all = false, mine = false;
        ratemon_reset(&m);
        static bool delivered[KEPT];
        memset(delivered, 0, sizeof(delivered));
        uint32_t newest = 0;
        for (int k = 0; k < 2 * KEPT; k++) { /* any order, with repeats; most in order */
            const int i = rnd() % 4 == 0 ? (int)(rnd() % KEPT) : k / 2;
            const bool usable = r[i].boot >= newest;
            const ratemon_result_t got = ratemon_observe(&m, &bb, r[i].boot, r[i].seq, r[i].ms, r[i].value);
            CHECK(got != RATEMON_CLOCK);
            newest = r[i].boot > newest ? r[i].boot : newest;
            if (got == RATEMON_VIOLATION) {
                CHECK(violating);
                bool real = false; /* some delivered reading of the boot truly contradicts this one */
                for (int j = 0; j < KEPT; j++) {
                    if (delivered[j] && r[j].boot == r[i].boot && j != i) {
                        const int e = j < i ? j : i, l = j < i ? i : j;
                        const int32_t fall = (int32_t)r[e].value - r[l].value;
                        real = real || ratemon_exceeds(&bb, bb.fall_per_s, fall, r[l].ms - r[e].ms) ||
                               (bb.rise_per_s && ratemon_exceeds(&bb, bb.rise_per_s, -fall, r[l].ms - r[e].ms));
                    }
                }
                CHECK(real);
                mine = true;
            }
            if (usable) {
                for (int j = 0; j < KEPT; j++) {
                    if (delivered[j] && r[j].boot == r[i].boot && j != i) {
                        const int e = j < i ? j : i, l = j < i ? i : j;
                        const int32_t fall = (int32_t)r[e].value - r[l].value;
                        all = all || ratemon_exceeds(&bb, bb.fall_per_s, fall, r[l].ms - r[e].ms) ||
                              (bb.rise_per_s && ratemon_exceeds(&bb, bb.rise_per_s, -fall, r[l].ms - r[e].ms));
                    }
                }
                delivered[i] = true;
            }
        }
        if (violating) {
            broken++;
            runs_all += all;
            runs_mon += mine;
        } else {
            honest++;
            CHECK(!all);
            CHECK_EQ(m.contradictions, 0);
        }
        flagged += mine;
        seen_by_all += all;
    }
    printf("monitor soundness: %ld histories within the bounds, no contradiction; %ld histories faster than "
           "the bounds: keeping everything saw a contradiction in %ld, the monitor in %ld\n",
           honest, broken, runs_all, runs_mon);
    CHECK(runs_mon <= runs_all);
    CHECK(runs_mon > broken / 4);
    CHECK_EQ(flagged, runs_mon);
}

/* ------------------------------------------------------------------------------- the authority */
static uint64_t op_ctr = 5000;

static void command_line(const signed_t *ev)
{
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
    snprintf(body, sizeof(body), "C1|auth01|%" PRIu64 "|%s|20|2000|4095", ++op_ctr, ZERO_NONCE);
    suite_hmac_sign(s.akeys.op_hmac, body, tag, sizeof(tag));
    snprintf(line, sizeof(line), "req %s %s %s %s", body, tag, ev->body, ev->tag);
}

static reply_t request(const signed_t *ev)
{
    command_line(ev);
    return send(&s, line);
}

static bool anchor_now(void)
{
    char nonce[EV_NONCE_HEX + 1], l[EV_LINE_MAX];
    sim_authority_command(&s, "chal");
    memcpy(nonce, s.out + 5, EV_NONCE_HEX);
    nonce[EV_NONCE_HEX] = '\0';
    sim_advance(&s, 20000);
    const signed_t ev = sensor_evidence(&s, nonce);
    snprintf(l, sizeof(l), "anchor %s %s", ev.body, ev.tag);
    sim_authority_command(&s, l);
    return strstr(s.out, "ANC,ACCEPT") != NULL;
}

/* Counter freshness, guard "falls at most 100 per second, error 5", past the cooldown. */
static void guarded(const char *monitor)
{
    setup(&s, 'C', 2);
    sim_sensor_command(&s, "timed 1");
    sim_authority_command(&s, "guard 100 0 5 0 100");
    CHECK_STR(s.out, "#OK\n");
    sim_authority_command(&s, monitor);
    CHECK_STR(s.out, "#OK\n");
}

/* A reading at 3500, then two seconds later one 600 lower: three times the bound. */
static signed_t contradicting_pair(void)
{
    s.phys = 3500;
    CHECK(anchor_now());
    sim_advance(&s, 2000000);
    s.phys = 2900;
    return sensor_evidence(&s, ZERO_NONCE);
}

static void failsafe_latches_and_survives_resets(void)
{
    guarded("monitor failsafe 5");
    const signed_t low = contradicting_pair();
    const int pulses = s.pulses_total;
    reply_t r = request(&low);
    CHECK(strstr(s.out, "MON,VIOLATION,1,") != NULL);
    CHECK_STR(r.reason, "BOUND_VIOLATED");
    CHECK_EQ(s.pulses_total, pulses);
    /* consistent readings afterwards change nothing */
    sim_advance(&s, 1000000);
    CHECK(anchor_now());
    const signed_t later = sensor_evidence(&s, ZERO_NONCE);
    r = request(&later);
    CHECK_STR(r.reason, "BOUND_VIOLATED");
    /* nor does restarting either board, a new bound, another mode of the monitor, or another path */
    sim_reset_authority(&s);
    sim_reset_sensor(&s);
    sim_sensor_command(&s, "timed 1");
    sim_advance(&s, 1000000);
    CHECK(anchor_now());
    const signed_t fresh = sensor_evidence(&s, ZERO_NONCE);
    CHECK_STR(request(&fresh).reason, "BOUND_VIOLATED");
    sim_authority_command(&s, "guard 4000 0 5 0 100");
    sim_authority_command(&s, "monitor off");
    CHECK_STR(request(&fresh).reason, "BOUND_VIOLATED");
    CHECK(strstr(s.out, "MON,") != NULL); /* the latch stays visible */
    sim_authority_command(&s, "mode B 2");
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
    snprintf(body, sizeof(body), "C1|auth01|%" PRIu64 "|%s|20|0|4095", ++op_ctr, ZERO_NONCE);
    suite_hmac_sign(s.akeys.op_hmac, body, tag, sizeof(tag));
    snprintf(line, sizeof(line), "req %s %s", body, tag);
    sim_advance(&s, 1000000);
    CHECK_STR(send(&s, line).reason, "BOUND_VIOLATED");
    CHECK_EQ(s.pulses_total, pulses);
    /* only the explicit reset releases it, and a reset that cannot be saved does not */
    sim_authority_command(&s, "mode C 2");
    sim_authority_command(&s, "guard 400 0 5 0 100");
    sim_authority_command(&s, "monitor failsafe 5");
    s.fail_store = true;
    sim_authority_command(&s, "monitor reset");
    CHECK(strncmp(s.out, "#ERR", 4) == 0);
    s.fail_store = false;
    CHECK(s.auth.latched);
    sim_authority_command(&s, "monitor reset");
    CHECK_STR(s.out, "#OK\n");
    sim_advance(&s, 1000000);
    CHECK(anchor_now());
    const signed_t ok = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 1000);
    CHECK(request(&ok).accepted);
    sim_reset_authority(&s);
    CHECK(!s.auth.latched);
}

static void observe_and_adaptive(void)
{
    guarded("monitor observe 5");
    signed_t low = contradicting_pair();
    CHECK(request(&low).accepted); /* 900 counts of headroom cover the margin at the stale bound */
    CHECK(strstr(s.out, "MON,VIOLATION,0,") != NULL);
    CHECK_EQ(authority_working_fall(&s.auth), 100);

    guarded("monitor adaptive 5");
    s.phys = 3500;
    CHECK(anchor_now());
    sim_advance(&s, 1000000);
    s.phys = 2400; /* 1100 in about a second */
    low = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 400000);
    CHECK_STR(request(&low).reason, "MARGIN"); /* 400 counts no longer cover 0.5 s at the raised rate */
    CHECK(authority_working_fall(&s.auth) > 900 && authority_working_fall(&s.auth) < 1100);
    CHECK(!s.auth.latched);
    /* the raised rate is a lower limit on the truth, and a restart forgets it */
    sim_reset_authority(&s);
    CHECK_EQ(authority_working_fall(&s.auth), 100);
    /* a clock contradiction latches even here */
    guarded("monitor adaptive 5");
    s.phys = 3000;
    CHECK(anchor_now());
    const signed_t a = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 1000000);
    CHECK(request(&a).accepted);
    msg_evidence_t forged;
    CHECK(msg_parse_evidence(a.body, &forged)); /* what a faulty node could sign: same number, new value */
    forged.value = 2999;
    signed_t twice;
    CHECK(msg_format_evidence(&forged, twice.body, sizeof(twice.body)));
    suite_hmac_sign(s.skeys.ev_hmac, twice.body, twice.tag, sizeof(twice.tag));
    sim_advance(&s, 1000000);
    CHECK_STR(request(&twice).reason, "STALE_EV");
    CHECK(strstr(s.out, "MON,CLOCK,1,") != NULL);
    sim_advance(&s, 1000000);
    const signed_t next = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 1000);
    CHECK_STR(request(&next).reason, "BOUND_VIOLATED");
}

static void persistent_monitor(void)
{
    guarded("monitor persist 5");
    s.phys = 3500;
    CHECK(anchor_now());
    sim_advance(&s, 1000000);
    s.phys = 2400; /* 1100 in about a second */
    signed_t low = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 400000);
    CHECK_STR(request(&low).reason, "MARGIN");
    const uint32_t raised_to = authority_working_fall(&s.auth);
    CHECK(raised_to > 900 && raised_to < 1100);
    CHECK(s.auth.stored.learned16 != 0);
    CHECK((uint32_t)s.auth.stored.learned16 * 16u >= s.auth.watch.need_fall); /* rounded up, never down */
    /* unlike the adaptive mode, a restart keeps it */
    sim_reset_authority(&s);
    CHECK(authority_working_fall(&s.auth) >= raised_to);
    CHECK(authority_working_fall(&s.auth) <= raised_to + 16);
    /* a new configuration of the guard does not forget it either */
    sim_authority_command(&s, "monitor persist 5");
    CHECK(authority_working_fall(&s.auth) >= raised_to);
    /* headroom scales the learned part, rounded up */
    sim_authority_command(&s, "monitor persist 5 125");
    CHECK(authority_working_fall(&s.auth) >= raised_to * 125 / 100);
    CHECK(authority_working_fall(&s.auth) <= (raised_to + 16) * 125 / 100 + 1);
    sim_authority_command(&s, "monitor persist 5 2000");
    CHECK(strncmp(s.out, "#ERR", 4) == 0); /* only up to 1000 percent */
    /* a rate configured above what was learned is not lowered */
    sim_authority_command(&s, "monitor persist 5");
    sim_authority_command(&s, "guard 4000 0 5 0 100");
    CHECK(authority_working_fall(&s.auth) == 4000);
    sim_authority_command(&s, "guard 100 0 5 0 100");
    /* only the explicit reset forgets it, and a reset that cannot be saved does not */
    s.fail_store = true;
    sim_authority_command(&s, "monitor reset");
    CHECK(strncmp(s.out, "#ERR", 4) == 0);
    s.fail_store = false;
    CHECK(authority_working_fall(&s.auth) >= raised_to);
    sim_authority_command(&s, "monitor reset");
    CHECK_STR(s.out, "#OK\n");
    CHECK_EQ(authority_working_fall(&s.auth), 100);
    sim_reset_authority(&s);
    CHECK_EQ(authority_working_fall(&s.auth), 100);
    /* a failed write is retried and does not lose the rate for the running session */
    s.phys = 3500;
    CHECK(anchor_now());
    sim_advance(&s, 1000000);
    s.phys = 2400;
    low = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 400000);
    s.fail_store = true;
    (void)request(&low);
    CHECK(authority_working_fall(&s.auth) > 900);
    s.fail_store = false;
    authority_poll(&s.auth);
    CHECK(s.auth.stored.learned16 != 0);
}

static void what_the_relay_can_and_cannot_do(void)
{
    /* replay of the same reading: nothing new */
    guarded("monitor failsafe 5");
    s.phys = 3000;
    CHECK(anchor_now());
    const signed_t a = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 1000);
    CHECK(request(&a).accepted);
    sim_advance(&s, 1000000);
    CHECK_STR(request(&a).reason, "STALE_EV");
    CHECK(strstr(s.out, "MON,DUPLICATE,0,") != NULL);
    /* a forged or altered reading is not evidence */
    const uint32_t seen = s.auth.watch.observed;
    signed_t bad = a;
    bad.body[strlen(bad.body) - 1] ^= 1;
    CHECK_STR(request(&bad).reason, "BAD_EV_TAG");
    snprintf(line, sizeof(line), "anchor %s %s", bad.body, bad.tag);
    sim_authority_command(&s, line);
    CHECK_EQ(s.auth.watch.observed, seen);
    CHECK(!s.auth.latched);
    /* a reading refused as stale is still evidence, however late it comes (delay and reordering) */
    guarded("monitor failsafe 5");
    s.phys = 3000;
    CHECK(anchor_now());
    sim_advance(&s, 100000);
    s.phys = 3500; /* a refill: rising is allowed */
    const signed_t high = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 2000000);
    s.phys = 2900; /* 600 in two seconds */
    const signed_t low = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 1000);
    CHECK(request(&low).accepted); /* consistent with everything delivered so far */
    CHECK(!s.auth.latched);
    sim_advance(&s, 8000000);
    CHECK_STR(request(&high).reason, "STALE_EV");
    CHECK(strstr(s.out, "MON,VIOLATION,1,") != NULL);
    CHECK(s.auth.latched);
    /* readings of the node's earlier boot are never compared with later ones */
    guarded("monitor failsafe 5");
    s.phys = 3500;
    const signed_t before = sensor_evidence(&s, ZERO_NONCE);
    sim_reset_sensor(&s);
    sim_sensor_command(&s, "timed 1");
    s.phys = 2100;
    sim_advance(&s, 100000);
    const signed_t after = sensor_evidence(&s, ZERO_NONCE);
    request(&after);
    request(&before);
    CHECK(!s.auth.latched);
    CHECK(strstr(s.out, "MON,NOT_USED,0,") != NULL);
    /* an untimed reading gives the monitor nothing */
    sim_sensor_command(&s, "timed 0");
    const uint32_t count = s.auth.watch.observed;
    const signed_t untimed = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 1000000);
    request(&untimed);
    CHECK_EQ(s.auth.watch.observed, count);
    /* with the guard off the monitor does nothing */
    setup(&s, 'C', 2);
    sim_sensor_command(&s, "timed 1");
    sim_authority_command(&s, "monitor failsafe 5");
    const signed_t g1 = sensor_evidence(&s, ZERO_NONCE);
    request(&g1);
    CHECK_EQ(s.auth.watch.observed, 0);
    /* commands */
    sim_authority_command(&s, "monitor failsafe");
    CHECK(strncmp(s.out, "#ERR", 4) == 0);
    sim_authority_command(&s, "monitor strict 5");
    CHECK(strncmp(s.out, "#ERR", 4) == 0);
    sim_authority_command(&s, "monitor off 5");
    CHECK(strncmp(s.out, "#ERR", 4) == 0);
}

/* The limits of observation. Each case ends with the output risen while the quantity was below the
 * limit, and no latch: this is what the monitor does not give. */
static void blind_spots(void)
{
    /* 1. A dip between samples: the reading taken before it is used during it. */
    guarded("monitor failsafe 5");
    s.phys = 2600;
    CHECK(anchor_now());
    const signed_t before = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, 500000);
    s.phys = 1500; /* about 2,200 counts per second */
    CHECK(request(&before).accepted);
    CHECK(s.phys < 2000);
    sim_advance(&s, 500000);
    s.phys = 2600; /* recovered before the next sample */
    sim_advance(&s, 1000000);
    const signed_t next = sensor_evidence(&s, ZERO_NONCE);
    request(&next);
    CHECK(!s.auth.latched);
    CHECK(strstr(s.out, "MON,CONSISTENT,0,") != NULL);
    /* 2. Withholding: the relay never delivers the readings that would show the fall. */
    guarded("monitor failsafe 5");
    s.phys = 3500;
    CHECK(anchor_now());
    for (int i = 0; i < 5; i++) {
        const signed_t high = sensor_evidence(&s, ZERO_NONCE);
        sim_advance(&s, 2000000);
        s.phys = 1200; /* 1,150 per second, never shown */
        const int fired = s.pulses_total;
        CHECK(request(&high).accepted);
        CHECK_EQ(s.pulses_total, fired + 1);
        s.phys = 3500;
        sim_advance(&s, 1000000);
    }
    CHECK(!s.auth.latched);
    /* 3. Restarting the authority empties the history: the second of a contradicting pair is "first". */
    guarded("monitor failsafe 5");
    s.phys = 3500;
    CHECK(anchor_now());
    sim_advance(&s, 2000000);
    s.phys = 2900;
    sim_reset_authority(&s);
    sim_advance(&s, 1000000);
    const signed_t low = sensor_evidence(&s, ZERO_NONCE);
    request(&low);
    CHECK(strstr(s.out, "MON,FIRST,0,") != NULL);
    CHECK(!s.auth.latched);
}

/* A reset during the request that finds the contradiction, at every opportunity: no pulse starts in that
 * request, and once the record is written the latch holds. Before the write it is lost. */
static void reset_while_latching(void)
{
    int kept = 0, lost = 0;
    for (int k = 0; k < 40; k++) {
        guarded("monitor failsafe 5");
        const signed_t low = contradicting_pair();
        command_line(&low);
        const int pulses = s.pulses_total;
        s.crash_at = k;
        sim_authority_command(&s, line);
        if (!s.crashed) {
            break;
        }
        CHECK_EQ(s.pulses_total, pulses);
        const bool stored = s.flash_len == STATE_BLOB_LEN && s.flash[6] == 1;
        CHECK(s.auth.latched == stored);
        kept += stored;
        lost += !stored;
    }
    CHECK(kept > 0 && lost > 0);
    /* a write that fails is retried; until it succeeds the latch holds only while powered */
    guarded("monitor failsafe 5");
    signed_t low = contradicting_pair();
    s.fail_store = true;
    CHECK_STR(request(&low).reason, "BOUND_VIOLATED");
    CHECK(s.auth.latched && s.auth.stored.latched == 0);
    s.fail_store = false;
    sim_advance(&s, 1000); /* the next poll writes it */
    CHECK_EQ(s.auth.stored.latched, 1);
    sim_reset_authority(&s);
    CHECK(s.auth.latched);
    sim_authority_command(&s, "clear");
    CHECK(!s.auth.latched);
}

/* ------------------------------------------------------------------------------- cost */
static void cost(void)
{
    ratemon_reset(&m);
    const ratemon_bounds_t b = { 100, 100, 20, 100, 5 };
    for (uint32_t i = 1; i <= RATEMON_SLOTS; i++) {
        ratemon_observe(&m, &b, 1, i, i * 1000ull, 3000);
    }
    struct timespec t0, t1;
    const int n = 200000;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    for (int i = 0; i < n; i++) {
        ratemon_observe(&m, &b, 1, 100u + i, 20000ull + i * 600ull, (uint16_t)(3000 + i % 7));
    }
    clock_gettime(CLOCK_MONOTONIC, &t1);
    const double ns = ((t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec)) / n;
    CHECK_EQ(m.n, RATEMON_SLOTS);
    printf("monitor cost on this computer (not the ESP32): %.0f ns per reading with a full history; "
           "%zu bytes of state\n", ns, sizeof(ratemon_t));
}

int main(void)
{
    RUN(pair_limits);
    RUN(exceeds_matches_required);
    RUN(history_rules);
    RUN(retention);
    RUN(sound_and_how_often_blind);
    RUN(failsafe_latches_and_survives_resets);
    RUN(observe_and_adaptive);
    RUN(persistent_monitor);
    RUN(what_the_relay_can_and_cannot_do);
    RUN(blind_spots);
    RUN(reset_while_latching);
    RUN(cost);
    return check_report("ratemon");
}

/* The certified age of a reading and the guard built on it. */
#include <math.h>

#include "certify.h"
#include "helpers.h"

static sim_t s;
static char line[EV_LINE_MAX];
static uint32_t seed = 4242;

static uint32_t rnd(void)
{
    seed = seed * 1103515245u + 12345u;
    return seed >> 8;
}

static void basics(void)
{
    certify_t c;
    certify_reset(&c);
    CHECK(certify_age_ms(&c, 100, 1, 0, 1000000) == -1);
    /* challenge at 1.000 s, answer arrives at 1.040 s with node time 500 ms */
    certify_anchor(&c, 0, 3, 500, 1000000, 1040000);
    CHECK(c.have && c.age_ms == 40 && c.offset_ms == 540);
    /* a reading stamped 100 ms later that arrives 100 ms later is as old as the anchor, plus rounding */
    CHECK_EQ(certify_age_ms(&c, 0, 3, 600, 1140000), 42);
    /* the same reading arriving 2 s late */
    CHECK_EQ(certify_age_ms(&c, 0, 3, 600, 3140000), 2042);
    /* drift counts against the time since the challenge: 1000 s at 100 ppm is 100 ms */
    CHECK(certify_age_ms(&c, 100, 3, 1000600, 1001140000) >= 142);
    CHECK(certify_age_ms(&c, 0, 2, 600, 1140000) == -1); /* another boot */
    CHECK(certify_age_ms(&c, 0, 4, 600, 1140000) == -1);
    CHECK(certify_age_ms(&c, 0, 3, 600, 999999) == -1); /* before the challenge */
    /* a slower answer does not replace a quicker one; an older boot is ignored; a newer one replaces.
     * The node clock reads 500 ms less than the authority's. */
    certify_anchor(&c, 0, 3, 5300, 5000000, 5900000); /* sampled at 5.8 s, delivered 100 ms later */
    CHECK_EQ(c.age_ms, 40);
    certify_anchor(&c, 0, 3, 6500, 7000000, 7010000);
    CHECK_EQ(c.age_ms, 10);
    certify_anchor(&c, 0, 2, 9000, 9000000, 9001000);
    CHECK_EQ(c.boot, 3);
    certify_anchor(&c, 0, 4, 20, 9500000, 9990000);
    CHECK(c.boot == 4 && c.age_ms == 490);
    CHECK(certify_margin(100, 5, 0) == 5);
    CHECK(certify_margin(100, 5, 1) == 6);
    CHECK(certify_margin(100, 0, 1000) == 100);
    CHECK(certify_margin(0, 7, 1000000) == 7);
    CHECK(certify_margin(3, 0, 1001) == 4);
    CHECK(certify_margin(1, 0, -1) == UINT64_MAX);
}

#define READINGS 64

/* Soundness: whatever the delays, the drift (within the assumed bound), the restarts and the order of
 * delivery, the certified age is never below the true age. */
static void never_below_true_age(void)
{
    static struct { double taken_us; uint64_t node_ms; uint32_t boot; } r[READINGS];
    long checked = 0, refused = 0;
    double closest = 1e18;
    for (int round = 0; round < 4000; round++) {
        certify_t c;
        certify_reset(&c);
        const uint32_t ppm = rnd() % 4 == 0 ? 0 : 1 + rnd() % 2000;
        double now = 1000000.0 + rnd() % 1000000, node = (double)(rnd() % 1000000000), last = now;
        double rate = ((double)(rnd() % 2001) - 1000.0) / 1000.0 * ppm * 1e-6;
        uint32_t boot = 1;
        int n = 0;
        for (int step = 0; step < 200; step++) {
            now += rnd() % 6 == 0 ? (double)(rnd() % 4000) * 1e6 : (double)(rnd() % 3000000);
            node += (now - last) * (1.0 + rate); /* the node's clock runs at 1 + rate */
            last = now;
            if (rnd() % 20 == 0) {
                rate = ((double)(rnd() % 2001) - 1000.0) / 1000.0 * ppm * 1e-6;
            }
            if (rnd() % 60 == 0) { /* the node restarts */
                boot++;
                node = (double)(rnd() % 100000);
            }
            if (rnd() % 80 == 0) { /* the authority restarts */
                certify_reset(&c);
            }
            if (rnd() % 8 == 0) { /* an anchor: challenge, then the reading, then its arrival */
                const double issued = now;
                const double wait = rnd() % 5 == 0 ? (double)(rnd() % 20000000) : (double)(rnd() % 100000);
                const double taken = issued + wait * (rnd() % 1000) / 1000.0;
                const double at_node = node + (taken - last) * (1.0 + rate);
                now = issued + wait;
                node += (now - last) * (1.0 + rate);
                last = now;
                certify_anchor(&c, ppm, boot, (uint64_t)(at_node / 1000.0), (int64_t)issued, (int64_t)ceil(now));
            }
            r[n % READINGS].taken_us = now;
            r[n % READINGS].node_ms = (uint64_t)(node / 1000.0);
            r[n % READINGS].boot = boot;
            n++;
            const int k = (int)(rnd() % (uint32_t)(n < READINGS ? n : READINGS)); /* any earlier reading */
            const double arrive = now + (double)(rnd() % 50000);
            const int64_t age = certify_age_ms(&c, ppm, r[k].boot, r[k].node_ms, (int64_t)ceil(arrive));
            if (age < 0) {
                refused++;
                continue;
            }
            const double truth = (arrive - r[k].taken_us) / 1000.0;
            CHECK((double)age >= truth - 0.01); /* 10 us of slack for the double arithmetic */
            if ((double)age - truth < closest) {
                closest = (double)age - truth;
            }
            checked++;
        }
    }
    printf("certified age: %ld checked, %ld without a bound, closest %.3f ms\n", checked, refused, closest);
    CHECK(checked > 200000);
    CHECK(refused > 1000);
    CHECK(closest < 3.0);
}

static bool anchor_now(sim_t *sim, uint32_t answer_us)
{
    char out[EV_NONCE_HEX + 1];
    sim_authority_command(sim, "chal");
    CHECK(strncmp(sim->out, "CHAL,", 5) == 0);
    memcpy(out, sim->out + 5, EV_NONCE_HEX);
    out[EV_NONCE_HEX] = '\0';
    sim_advance(sim, answer_us);
    const signed_t ev = sensor_evidence(sim, out);
    char l[EV_LINE_MAX];
    snprintf(l, sizeof(l), "anchor %s %s", ev.body, ev.tag);
    sim_authority_command(sim, l);
    return strstr(sim->out, "ANC,ACCEPT,OK") != NULL;
}

static void guarded_setup(const char *guard)
{
    setup(&s, 'C', 2);
    sim_sensor_command(&s, "timed 1");
    sim_authority_command(&s, guard);
    CHECK_STR(s.out, "#OK\n");
}

/* Reading, then `held_us` later a command and the saved reading reach the authority. */
static void request_after(uint32_t held_us)
{
    const signed_t ev = sensor_evidence(&s, ZERO_NONCE);
    sim_advance(&s, held_us);
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
    static uint64_t ctr = 1000000;
    snprintf(body, sizeof(body), "C1|auth01|%" PRIu64 "|%s|50|2000|4095", ++ctr, ZERO_NONCE);
    suite_hmac_sign(s.akeys.op_hmac, body, tag, sizeof(tag));
    snprintf(line, sizeof(line), "req %s %s %s %s", body, tag, ev.body, ev.tag);
    send(&s, line);
}

static void guard_through_authority(void)
{
    guarded_setup("guard 100 0 0 0 0"); /* the quantity falls by at most 100 counts per second */
    s.phys = 2600;
    sim_advance(&s, 1000000);
    request_after(1000);
    CHECK(strstr(s.out, "RES,REJECT,NO_BOUND") != NULL); /* nothing proven yet */
    CHECK(anchor_now(&s, 20000));
    sim_advance(&s, 1000000);
    request_after(1000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
    CHECK(strstr(s.out, "CERT,") != NULL);
    /* 600 counts of headroom are six seconds at 100 counts per second */
    sim_advance(&s, 1000000);
    request_after(5900000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
    sim_advance(&s, 1000000);
    request_after(6100000);
    CHECK(strstr(s.out, "RES,REJECT,MARGIN") != NULL);
    CHECK(strstr(line, "req ") != NULL);
    /* a restart of the authority leaves nothing proven until a new anchor */
    sim_reset_authority(&s);
    sim_authority_command(&s, "guard 100 0 0 0 0");
    sim_advance(&s, 1000000);
    request_after(1000);
    CHECK(strstr(s.out, "RES,REJECT,NO_BOUND") != NULL);
    CHECK(anchor_now(&s, 20000));
    sim_advance(&s, 1000000);
    request_after(1000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
    /* so does a restart of the node, for its new readings and for those saved before */
    const signed_t saved = sensor_evidence(&s, ZERO_NONCE);
    sim_reset_sensor(&s);
    sim_sensor_command(&s, "timed 1");
    sim_advance(&s, 1000000);
    request_after(1000);
    CHECK(strstr(s.out, "RES,REJECT,NO_BOUND") != NULL);
    CHECK(anchor_now(&s, 20000));
    sim_advance(&s, 1000000);
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
    snprintf(body, sizeof(body), "C1|auth01|99000000|%s|50|2000|4095", ZERO_NONCE);
    suite_hmac_sign(s.akeys.op_hmac, body, tag, sizeof(tag));
    snprintf(line, sizeof(line), "req %s %s %s %s", body, tag, saved.body, saved.tag);
    send(&s, line);
    CHECK(strstr(s.out, "RES,REJECT,NO_BOUND") != NULL);
    /* an anchor needs the outstanding challenge and a genuine reading */
    sim_authority_command(&s, "chal");
    const signed_t other = sensor_evidence(&s, ZERO_NONCE);
    char l[EV_LINE_MAX];
    snprintf(l, sizeof(l), "anchor %s %s", other.body, other.tag);
    sim_authority_command(&s, l);
    CHECK(strstr(s.out, "ANC,REJECT,STALE_EV") != NULL);
    snprintf(l, sizeof(l), "anchor %s %s0", other.body, other.tag);
    sim_authority_command(&s, l);
    CHECK(strstr(s.out, "ANC,REJECT,BAD_EV_TAG") != NULL);
    /* a rising bound protects the upper limit */
    guarded_setup("guard 0 100 0 0 0");
    CHECK(anchor_now(&s, 1000));
    s.phys = 4000;
    sim_advance(&s, 1000000);
    request_after(2000000);
    CHECK(strstr(s.out, "RES,REJECT,MARGIN") != NULL);
    sim_authority_command(&s, "guard off");
    sim_advance(&s, 1000000);
    request_after(2000000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
    sim_authority_command(&s, "guard 1 2 3");
    CHECK(strstr(s.out, "#ERR") != NULL);
}

/* The comparison rule: a fixed largest age, with the margin sized for it. Whatever it accepts, the
 * margin that grows with the proven age accepts too. */
static void fixed_maximum_age(void)
{
    guarded_setup("guard 100 0 0 0 0 1000"); /* refuse beyond 1 s; margin 100 counts */
    CHECK(anchor_now(&s, 20000));
    s.phys = 2600;
    sim_advance(&s, 1000000);
    request_after(500000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
    sim_advance(&s, 1000000);
    request_after(1100000);
    CHECK(strstr(s.out, "RES,REJECT,TOO_OLD") != NULL);
    s.phys = 2080; /* 80 counts of headroom: enough for a fresh reading, not for the fixed margin */
    sim_advance(&s, 1000000);
    request_after(1000);
    CHECK(strstr(s.out, "RES,REJECT,MARGIN") != NULL);
    sim_authority_command(&s, "guard 100 0 0 0 0");
    CHECK(anchor_now(&s, 20000));
    sim_advance(&s, 1000000);
    request_after(1000);
    CHECK(strstr(s.out, "RES,ACCEPT") != NULL);
    sim_authority_command(&s, "guard 100 0 0 0 0 1000 7");
    CHECK(strstr(s.out, "#ERR") != NULL);
}

/* The safety claim against a random relay: a quantity falling no faster than the stated rate, read with
 * bounded error; readings held, saved and resent; restarts of both boards. Guarded, the output never
 * rises while the quantity is below the limit. Unguarded, the same relay manages it. */
static void never_fires_below_limit(void)
{
    enum { SAVED = 16 };
    const int limit = 2000, rate = 150, noise = 20;
    static const char *const GUARDS[3] = { "guard off", "guard 150 0 20 0 0", "guard 150 0 20 0 0 3000" };
    long fired[3] = { 0, 0, 0 }, unsafe[3] = { 0, 0, 0 };
    for (int guarded = 0; guarded <= 2; guarded++) {
        seed = 777;
        for (int round = 0; round < 60; round++) {
            static signed_t saved[SAVED];
            int n = 0;
            guarded_setup(GUARDS[guarded]);
            double level = 3800.0;
            int64_t last = s.now_us;
            uint64_t ctr = 5000;
            for (int step = 0; step < 150; step++) {
                sim_advance(&s, 100000 + rnd() % 2000000);
                if (rnd() % 40 == 0) {
                    sim_reset_authority(&s);
                    sim_authority_command(&s, GUARDS[guarded]);
                    sim_advance(&s, 600000);
                }
                if (rnd() % 50 == 0) {
                    sim_reset_sensor(&s);
                    sim_sensor_command(&s, "timed 1");
                }
                /* the quantity: falls at any speed up to the rate, sometimes refills */
#define MOVE()                                                                                          \
    do {                                                                                                \
        level -= (double)(s.now_us - last) / 1e6 * rate * (double)(rnd() % 1001) / 1000.0;              \
        last = s.now_us;                                                                                \
        if (level < 300.0 || rnd() % 30 == 0) {                                                         \
            level = 3800.0;                                                                             \
        }                                                                                               \
    } while (0)
                MOVE();
                s.phys = (int)level + (int)(rnd() % (uint32_t)(2 * noise + 1)) - noise;
                if (rnd() % 4 == 0) {
                    anchor_now(&s, rnd() % 300000);
                    MOVE();
                    s.phys = (int)level + (int)(rnd() % (uint32_t)(2 * noise + 1)) - noise;
                }
                saved[n % SAVED] = sensor_evidence(&s, ZERO_NONCE);
                n++;
                if (rnd() % 3 == 0) {
                    sim_advance(&s, rnd() % 8000000); /* held back */
                }
                MOVE();
                /* the relay offers the newest reading or any saved one */
                const int k = rnd() % 2 == 0 ? (n - 1) % SAVED : (int)(rnd() % (uint32_t)(n < SAVED ? n : SAVED));
                char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1];
                snprintf(body, sizeof(body), "C1|auth01|%" PRIu64 "|%s|20|%d|4095", ++ctr, ZERO_NONCE, limit);
                suite_hmac_sign(s.akeys.op_hmac, body, tag, sizeof(tag));
                snprintf(line, sizeof(line), "req %s %s %s %s", body, tag, saved[k].body, saved[k].tag);
                const reply_t reply = send(&s, line);
                if (reply.accepted) {
                    fired[guarded]++;
                    /* the quantity cannot have risen unseen here, and has not been moved since MOVE */
                    unsafe[guarded] += level < (double)limit;
                }
            }
        }
    }
    printf("random relay: unguarded %ld of %ld pulses below the limit; guarded %ld of %ld\n", unsafe[0], fired[0],
           unsafe[1], fired[1]);
    printf("random relay, maximum age 3 s: %ld of %ld pulses below the limit\n", unsafe[2], fired[2]);
    CHECK_EQ(unsafe[2], 0);
    CHECK(fired[2] > 100);
    CHECK(unsafe[0] > 20);
    CHECK_EQ(unsafe[1], 0);
    CHECK(fired[1] > 200);
}

int main(void)
{
    RUN(basics);
    RUN(never_below_true_age);
    RUN(guard_through_authority);
    RUN(fixed_maximum_age);
    RUN(never_fires_below_limit);
    return check_report("certify");
}

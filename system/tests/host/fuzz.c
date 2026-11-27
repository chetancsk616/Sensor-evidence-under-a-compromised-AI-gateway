/* Mutation fuzzer, built with address and undefined-behaviour sanitizers.
 * Starting from valid requests it flips, inserts, deletes, truncates and splices bytes.
 * Invariant: a line that differs from the valid one in anything but spacing never starts a pulse,
 * except for the recombinations of authentic parts listed at recombination(), which are counted.
 * Usage: fuzz [iterations per configuration] [seed] */
#include <stdint.h>

#include "helpers.h"

static sim_t s, saved;
static uint64_t rs;

static uint64_t rnd(void)
{
    rs ^= rs << 13;
    rs ^= rs >> 7;
    rs ^= rs << 17;
    return rs;
}

/* Same argument list after splitting on spaces. */
static bool same_tokens(const char *a, const char *b)
{
    char x[EV_LINE_MAX * 2], y[EV_LINE_MAX * 2], *u[32], *v[32];
    snprintf(x, sizeof(x), "%s", a);
    snprintf(y, sizeof(y), "%s", b);
    const int n = codec_split_args(x, u, 32), m = codec_split_args(y, v, 32);
    if (n != m || n < 0) {
        return false;
    }
    for (int i = 0; i < n; i++) {
        if (strcmp(u[i], v[i]) != 0) {
            return false;
        }
    }
    return true;
}

/* True if tokens [from, to) of the two split lines are equal. */
static bool same_range(char **u, char **v, int from, int to)
{
    for (int i = from; i < to; i++) {
        if (strcmp(u[i], v[i]) != 0) {
            return false;
        }
    }
    return true;
}

/* Lines built only from authentic parts that some design deliberately does not tie together:
 *   A  an untouched signed command with any value (the gateway supplies the value);
 *   C  an untouched signed command with untouched signed evidence from a different request. */
static bool recombination(char arch, const char *buf, const char *good, const char *old)
{
    char x[EV_LINE_MAX * 2], y[EV_LINE_MAX * 2], z[EV_LINE_MAX * 2], *u[8], *g[8], *o[8];
    snprintf(x, sizeof(x), "%s", buf);
    snprintf(y, sizeof(y), "%s", good);
    snprintf(z, sizeof(z), "%s", old);
    const int want = arch == 'A' ? 4 : 5;
    if (arch == 'B' || codec_split_args(x, u, 8) != want || codec_split_args(y, g, 8) != want ||
        codec_split_args(z, o, 8) != want) {
        return false;
    }
    if (!same_range(u, g, 0, 3) && !same_range(u, o, 0, 3)) {
        return false;
    }
    return arch == 'A' || same_range(u, g, 3, 5) || same_range(u, o, 3, 5);
}

static void mutate(char *buf, size_t cap, const char *other)
{
    const int ops = 1 + (int)(rnd() % 4);
    for (int k = 0; k < ops; k++) {
        size_t n = strlen(buf);
        const size_t at = n ? rnd() % n : 0;
        static const char INTERESTING[] = " |0123456789abcdefABCDEF-+.\t\x7f\x01\xff";
        const char c = (rnd() & 1) ? INTERESTING[rnd() % (sizeof(INTERESTING) - 1)] : (char)(1 + rnd() % 255);
        switch (rnd() % 7) {
        case 0:
            if (n) {
                buf[at] = c;
            }
            break;
        case 1:
            if (n + 1 < cap) {
                memmove(buf + at + 1, buf + at, n - at + 1);
                buf[at] = c;
            }
            break;
        case 2:
            if (n) {
                memmove(buf + at, buf + at + 1, n - at);
            }
            break;
        case 3:
            buf[at] = '\0';
            break;
        case 4: /* repeat a run of characters: long fields and over-long lines */
            while (n + 64 < cap && rnd() % 8 != 0) {
                memmove(buf + at + 64, buf + at, n - at + 1);
                memset(buf + at, c, 64);
                n += 64;
            }
            break;
        case 5: /* splice in part of another valid request */
            snprintf(buf + at, cap - at, "%s", other + rnd() % (strlen(other) + 1));
            break;
        default: /* swap two characters */
            if (n > 1) {
                const size_t j = rnd() % n;
                const char t = buf[at];
                buf[at] = buf[j];
                buf[j] = t;
            }
            break;
        }
    }
}

int main(int argc, char **argv)
{
    const long iters = argc > 1 ? atol(argv[1]) : 20000;
    rs = argc > 2 ? strtoull(argv[2], NULL, 10) : 20261126u;
    long total = 0, replied = 0, skipped = 0;
    long mixed[3][4] = { { 0 } }, mixed_accepted[3][4] = { { 0 } };
    static char good[EV_LINE_MAX], old[EV_LINE_MAX], buf[EV_LINE_MAX * 2];
    for (const char *a = "ABC"; *a; a++) {
        for (int f = 0; f <= 3; f++) {
            setup(&s, *a, f);
            fresh_request(&s, old, sizeof(old), 50); /* never delivered: splice material */
            fresh_request(&s, good, sizeof(good), 50);
            memcpy(&saved, &s, sizeof(s));
            for (long i = 0; i < iters; i++) {
                snprintf(buf, sizeof(buf), "%s", good);
                mutate(buf, sizeof(buf), old);
                /* The old request is itself valid in F0 to F2; a splice that rebuilds it is not a mutation. */
                if (same_tokens(buf, good) || same_tokens(buf, old)) {
                    skipped++;
                    continue;
                }
                const bool recombined = recombination(*a, buf, good, old);
                memcpy(&s, &saved, sizeof(s));
                const reply_t r = send(&s, buf);
                /* Design C with a challenge is the one case that must also refuse a recombination. */
                if (recombined && !(*a == 'C' && f == 3)) {
                    mixed[*a - 'A'][f]++;
                    mixed_accepted[*a - 'A'][f] += r.accepted;
                    continue;
                }
                total++;
                replied += r.replied;
                CHECK_EQ(s.pulses_total, 0);
                CHECK(!r.accepted);
                if (s.pulses_total != 0) {
                    printf("  actuating input (%c F%d): %s\n", *a, f, buf);
                    return check_report("fuzz");
                }
            }
            /* the board still works after the whole campaign */
            memcpy(&s, &saved, sizeof(s));
            check_cases++;
            CHECK(send(&s, good).accepted);
        }
    }
    /* Raw bytes through the line assembler, as a serial port would deliver them. */
    static codec_line_t l;
    codec_line_reset(&l);
    setup(&s, 'C', 3);
    long lines = 0;
    for (long i = 0; i < iters * 200; i++) {
        const uint64_t r = rnd();
        const char c = (r % 41 == 0) ? '\n' : ((r & 3) ? " |reqchalmodereceipt0123456789"[(r >> 8) % 30] : (char)(r >> 16));
        if (codec_line_feed(&l, c) == CODEC_LINE_READY) {
            sim_authority_command(&s, l.buf);
            sim_sensor_command(&s, l.buf);
            lines++;
        }
    }
    CHECK_EQ(s.pulses_total, 0);
    printf("FUZZ,mutated_requests,%ld,answered_with_decision,%ld,identical_skipped,%ld,random_lines,%ld\n", total,
           replied, skipped, lines);
    for (const char *a = "AC"; *a; a++) {
        for (int f = 0; f <= 3; f++) {
            if (mixed[*a - 'A'][f] != 0) {
                printf("FUZZ,recombined_authentic_parts,%c,F%d,generated,%ld,accepted,%ld\n", *a, f,
                       mixed[*a - 'A'][f], mixed_accepted[*a - 'A'][f]);
            }
        }
    }
    return check_report("fuzz");
}

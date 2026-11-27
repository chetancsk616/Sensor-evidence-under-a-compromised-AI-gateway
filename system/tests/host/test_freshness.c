#include "check.h"
#include "freshness.h"

#define N "00112233445566778899aabbccddeeff"

static ev_reason_t judge(fresh_mode_t m, const fresh_challenge_t *c, int64_t now, uint64_t ctr, const char *nonce,
                         uint64_t ram, uint64_t stored)
{
    return fresh_check(m, c, now, 2000, ctr, nonce, ram, stored, EV_STALE_CMD);
}

static void none_accepts_anything(void)
{
    fresh_challenge_t c;
    fresh_challenge_clear(&c);
    CHECK_EQ(judge(FRESH_NONE, &c, 0, 0, N, 100, 100), EV_OK);
}

static void counters_strictly_increase(void)
{
    fresh_challenge_t c;
    fresh_challenge_clear(&c);
    CHECK_EQ(judge(FRESH_RAM, &c, 0, 5, N, 4, 100), EV_OK); /* looks only at RAM */
    CHECK_EQ(judge(FRESH_RAM, &c, 0, 5, N, 5, 0), EV_STALE_CMD);
    CHECK_EQ(judge(FRESH_RAM, &c, 0, 5, N, 6, 0), EV_STALE_CMD);
    CHECK_EQ(judge(FRESH_STORED, &c, 0, 5, N, 100, 4), EV_OK); /* looks only at storage */
    CHECK_EQ(judge(FRESH_STORED, &c, 0, 5, N, 0, 5), EV_STALE_CMD);
    CHECK_EQ(judge(FRESH_RAM, &c, 0, UINT64_MAX, N, UINT64_MAX, 0), EV_STALE_CMD); /* no wrap-around */
    CHECK_EQ(judge(FRESH_RAM, &c, 0, 0, N, 0, 0), EV_STALE_CMD);
}

static void challenge_rules(void)
{
    fresh_challenge_t c;
    fresh_challenge_clear(&c);
    CHECK_EQ(judge(FRESH_CHALLENGE, &c, 0, 1, N, 0, 0), EV_NO_CHAL);
    uint8_t r[16];
    for (int i = 0; i < 16; i++) {
        r[i] = (uint8_t)(i * 17);
    }
    fresh_challenge_set(&c, r, 1000);
    CHECK_STR(c.nonce, N);
    CHECK_EQ(judge(FRESH_CHALLENGE, &c, 1000, 1, N, 0, 0), EV_OK);
    CHECK_EQ(judge(FRESH_CHALLENGE, &c, 1000 + 2000000, 1, N, 0, 0), EV_OK); /* exactly at the limit */
    CHECK_EQ(judge(FRESH_CHALLENGE, &c, 1000 + 2000001, 1, N, 0, 0), EV_CHAL_EXPIRED);
    CHECK_EQ(judge(FRESH_CHALLENGE, &c, 1000, 1, "00112233445566778899aabbccddeef0", 0, 0), EV_STALE_CMD);
    fresh_challenge_clear(&c);
    CHECK_EQ(judge(FRESH_CHALLENGE, &c, 1000, 1, N, 0, 0), EV_NO_CHAL);
}

static void unknown_mode_refuses(void)
{
    fresh_challenge_t c;
    fresh_challenge_clear(&c);
    CHECK_EQ(judge((fresh_mode_t)9, &c, 0, 1, N, 0, 0), EV_STALE_CMD);
}

int main(void)
{
    RUN(none_accepts_anything);
    RUN(counters_strictly_increase);
    RUN(challenge_rules);
    RUN(unknown_mode_refuses);
    return check_report("freshness");
}

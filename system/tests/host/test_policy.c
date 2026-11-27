#include "check.h"
#include "policy.h"

static const policy_limits_t LIM = { 200, 500 };

static ev_reason_t judge(uint16_t v, uint32_t pulse, bool busy, int64_t since_us)
{
    return policy_check(&LIM, v, 2000, 3000, pulse, busy, 10000000 + since_us, 10000000);
}

static void condition_bounds(void)
{
    CHECK_EQ(judge(1999, 50, false, 1000000), EV_CONDITION);
    CHECK_EQ(judge(2000, 50, false, 1000000), EV_OK);
    CHECK_EQ(judge(3000, 50, false, 1000000), EV_OK);
    CHECK_EQ(judge(3001, 50, false, 1000000), EV_CONDITION);
    CHECK_EQ(policy_check(&LIM, 2500, 3000, 2000, 50, false, 10000000, 0), EV_CONDITION); /* empty range */
}

static void pulse_bounds(void)
{
    CHECK_EQ(judge(2500, 0, false, 1000000), EV_OVER_LIMIT);
    CHECK_EQ(judge(2500, 1, false, 1000000), EV_OK);
    CHECK_EQ(judge(2500, 200, false, 1000000), EV_OK);
    CHECK_EQ(judge(2500, 201, false, 1000000), EV_OVER_LIMIT);
    CHECK_EQ(judge(2500, UINT32_MAX, false, 1000000), EV_OVER_LIMIT);
}

static void rate_limit(void)
{
    CHECK_EQ(judge(2500, 50, false, 499999), EV_RATE);
    CHECK_EQ(judge(2500, 50, false, 500000), EV_OK);
    CHECK_EQ(judge(2500, 50, true, 1000000), EV_RATE); /* busy, however long ago */
}

typedef struct {
    const int *v;
    int i, fail_at;
} feed_t;

static int next(void *ctx)
{
    feed_t *f = ctx;
    const int k = f->i++;
    return k == f->fail_at ? -1 : f->v[k];
}

static void median(void)
{
    static const int v[7] = { 9, 1, 8, 2, 4000, 3, 7 };
    feed_t f = { v, 0, -1 };
    CHECK_EQ(policy_median(next, &f, 7), 7); /* one outlier has no effect */
    feed_t one = { v, 0, -1 };
    CHECK_EQ(policy_median(next, &one, 1), 9);
    feed_t bad = { v, 0, 3 };
    CHECK_EQ(policy_median(next, &bad, 7), -1);
    feed_t unused = { v, 0, -1 };
    CHECK_EQ(policy_median(next, &unused, 0), -1);
    CHECK_EQ(policy_median(next, &unused, 4), -1);
    CHECK_EQ(policy_median(next, &unused, 33), -1);
    CHECK_EQ(unused.i, 0);
}

int main(void)
{
    RUN(condition_bounds);
    RUN(pulse_bounds);
    RUN(rate_limit);
    RUN(median);
    return check_report("policy");
}

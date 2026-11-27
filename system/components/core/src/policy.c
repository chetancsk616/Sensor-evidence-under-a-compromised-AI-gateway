#include "policy.h"

ev_reason_t policy_check(const policy_limits_t *lim, uint16_t value, uint16_t lo, uint16_t hi, uint32_t pulse_ms,
                         bool actuator_busy, int64_t now_us, int64_t last_end_us)
{
    if (value < lo || value > hi) {
        return EV_CONDITION;
    }
    if (pulse_ms < 1 || pulse_ms > lim->hard_max_pulse_ms) {
        return EV_OVER_LIMIT;
    }
    if (actuator_busy || now_us - last_end_us < (int64_t)lim->cooldown_ms * 1000) {
        return EV_RATE;
    }
    return EV_OK;
}

int policy_median(int (*read_one)(void *ctx), void *ctx, int n)
{
    int v[31];
    if (n < 1 || n > 31 || (n & 1) == 0) {
        return -1;
    }
    for (int i = 0; i < n; i++) {
        const int x = read_one(ctx);
        if (x < 0) {
            return -1;
        }
        int j = i;
        while (j > 0 && v[j - 1] > x) {
            v[j] = v[j - 1];
            j--;
        }
        v[j] = x;
    }
    return v[n / 2];
}

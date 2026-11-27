/* What an authentic, fresh request is still not allowed to do. */
#pragma once
#include "ev_types.h"

typedef struct {
    uint32_t hard_max_pulse_ms; /* the device's own limit; a signed command cannot raise it */
    uint32_t cooldown_ms;       /* minimum gap after a pulse ends, also counted from boot */
} policy_limits_t;

/* Order of checks: sensor condition, pulse bound, rate. */
ev_reason_t policy_check(const policy_limits_t *lim, uint16_t value, uint16_t lo, uint16_t hi, uint32_t pulse_ms,
                         bool actuator_busy, int64_t now_us, int64_t last_end_us);

/* Median of the readings; returns -1 if any reading is negative. n must be odd and <= 31. */
int policy_median(int (*read_one)(void *ctx), void *ctx, int n);

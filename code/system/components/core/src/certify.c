#include "certify.h"

#include <string.h>

void certify_reset(certify_t *c)
{
    memset(c, 0, sizeof(*c));
}

/* ceil(a / b) for a >= 0 and b > 0 */
static int64_t up(int64_t a, int64_t b)
{
    return a / b + (a % b != 0);
}

/* The part of an anchor that decides which of two gives the smaller limit for any later reading:
 * its age bound less its offset, less the drift already counted from its challenge. In microseconds. */
static int64_t merit(uint32_t ppm, int64_t age_ms, int64_t offset_ms, int64_t issued_us)
{
    return (age_ms - offset_ms) * 1000 - issued_us / 1000000 * ppm - issued_us % 1000000 * ppm / 1000000;
}

void certify_anchor(certify_t *c, uint32_t drift_ppm, uint32_t boot, uint64_t node_ms, int64_t issued_us,
                    int64_t t_us)
{
    if (t_us < issued_us || drift_ppm > CERTIFY_MAX_PPM || node_ms > (uint64_t)INT64_MAX / 4) {
        return;
    }
    const int64_t age_ms = up(t_us - issued_us, 1000);
    const int64_t offset_ms = t_us / 1000 - (int64_t)node_ms;
    if (c->have && (boot < c->boot || (boot == c->boot && merit(drift_ppm, age_ms, offset_ms, issued_us) >
                                                             merit(drift_ppm, c->age_ms, c->offset_ms,
                                                                   c->issued_us)))) {
        return; /* the anchor held already proves at least as much */
    }
    c->have = true;
    c->boot = boot;
    c->offset_ms = offset_ms;
    c->age_ms = age_ms;
    c->issued_us = issued_us;
}

int64_t certify_age_ms(const certify_t *c, uint32_t drift_ppm, uint32_t boot, uint64_t node_ms, int64_t t_us)
{
    if (!c->have || boot != c->boot || t_us < c->issued_us || drift_ppm > CERTIFY_MAX_PPM ||
        node_ms > (uint64_t)INT64_MAX / 4) {
        return -1;
    }
    /* age < anchor age + difference of offsets + 2 ms of clock rounding, before drift */
    int64_t base = c->age_ms + (t_us / 1000 - (int64_t)node_ms - c->offset_ms) + 2;
    if (base < 0) {
        base = 0;
    }
    const int64_t elapsed_ms = up(t_us - c->issued_us, 1000);
    /* The two readings were stamped at most max(elapsed, age) apart. */
    return base + up(elapsed_ms * drift_ppm, 1000000) + up(base * drift_ppm, 1000000 - drift_ppm);
}

uint64_t certify_margin(uint32_t rate_per_s, uint32_t noise, int64_t age_ms)
{
    if (age_ms < 0 || (rate_per_s != 0 && (uint64_t)age_ms > (UINT64_MAX / 2) / rate_per_s)) {
        return UINT64_MAX;
    }
    const uint64_t moved = (uint64_t)age_ms * rate_per_s;
    return moved / 1000 + (moved % 1000 != 0) + noise;
}

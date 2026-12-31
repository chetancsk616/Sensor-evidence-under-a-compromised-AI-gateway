#include "ratemon.h"

#include <string.h>

/* Node-time differences beyond this are treated as this: about 30 years. It can only make a check
 * stricter, and only matters for a rate bound of zero, where time plays no part. */
#define DT_LIMIT_MS 1000000000000u

void ratemon_reset(ratemon_t *m)
{
    memset(m, 0, sizeof(*m));
}

/* The longest true time, in milliseconds, between two samples whose node stamps differ by dt_ms. */
static uint64_t longest_ms(const ratemon_bounds_t *b, uint64_t dt_ms)
{
    const uint64_t d = (dt_ms < DT_LIMIT_MS ? dt_ms : DT_LIMIT_MS) + 1u + b->sample_ms;
    const uint32_t ppm = b->drift_ppm < 500000u ? b->drift_ppm : 500000u;
    /* a node clock slow by ppm shows less than the true time: add d * ppm / (1e6 - ppm), rounded up */
    const uint64_t whole = d / (1000000u - ppm), rest = d % (1000000u - ppm);
    return d + whole * ppm + (rest * ppm + (1000000u - ppm) - 1u) / (1000000u - ppm);
}

/* The change left over after the error of two readings, in thousandths of a count; <= 0 if explained. */
static int64_t excess_milli(const ratemon_bounds_t *b, int32_t delta)
{
    return ((int64_t)delta - 2 * (int64_t)b->noise) * 1000;
}

bool ratemon_exceeds(const ratemon_bounds_t *b, uint32_t rate, int32_t delta, uint64_t dt_ms)
{
    const int64_t excess = excess_milli(b, delta);
    if (excess <= 0) {
        return false;
    }
    if (rate == 0) {
        return true;
    }
    /* Beyond this difference the rate alone covers more than the whole converter range: no overflow
     * below, since rate * time stays small. */
    if (dt_ms > (uint64_t)(EV_ADC_MAX + 1) * 1000u / rate) {
        return false;
    }
    return (uint64_t)excess > (uint64_t)rate * longest_ms(b, dt_ms);
}

uint32_t ratemon_required(const ratemon_bounds_t *b, int32_t delta, uint64_t dt_ms)
{
    const int64_t excess = excess_milli(b, delta);
    if (excess <= 0) {
        return 0;
    }
    const uint64_t t = longest_ms(b, dt_ms); /* at least 1 */
    const uint64_t rate = (uint64_t)excess / t + ((uint64_t)excess % t != 0);
    return rate < RATEMON_RATE_MAX ? (uint32_t)rate : RATEMON_RATE_MAX;
}

static void raise_to(uint32_t *v, uint32_t x)
{
    if (x > *v) {
        *v = x;
    }
}

static void retain(ratemon_t *m, const ratemon_sample_t *s)
{
    uint32_t oldest = 0;
    for (uint32_t i = 0; i < m->n; i++) {
        const uint64_t gap = m->held[i].ms > s->ms ? m->held[i].ms - s->ms : s->ms - m->held[i].ms;
        if (gap < RATEMON_SPACING_MS) {
            return;
        }
        if (m->held[i].ms < m->held[oldest].ms) {
            oldest = i;
        }
    }
    if (m->n < RATEMON_SLOTS) {
        m->held[m->n++] = *s;
    } else if (s->ms > m->held[oldest].ms) {
        m->held[oldest] = *s;
    }
}

/* Compares the new reading with one seen before, of the same boot. */
static ratemon_result_t compare(ratemon_t *m, const ratemon_bounds_t *b, const ratemon_sample_t *h,
                                const ratemon_sample_t *s)
{
    if (h->seq == s->seq) {
        return h->ms == s->ms && h->value == s->value ? RATEMON_DUPLICATE : RATEMON_CLOCK;
    }
    const ratemon_sample_t *early = h->seq < s->seq ? h : s, *late = h->seq < s->seq ? s : h;
    if (early->ms > late->ms) { /* a later reading of one boot may not carry an earlier time */
        return RATEMON_CLOCK;
    }
    const uint64_t dt = late->ms - early->ms;
    const int32_t fall = (int32_t)early->value - (int32_t)late->value;
    m->pairs++;
    raise_to(&m->need_fall, ratemon_required(b, fall, dt));
    bool violation = ratemon_exceeds(b, b->fall_per_s, fall, dt);
    if (b->rise_per_s != 0) {
        raise_to(&m->need_rise, ratemon_required(b, -fall, dt));
        violation = violation || ratemon_exceeds(b, b->rise_per_s, -fall, dt);
    }
    return violation ? RATEMON_VIOLATION : RATEMON_CONSISTENT;
}

ratemon_result_t ratemon_observe(ratemon_t *m, const ratemon_bounds_t *b, uint32_t boot, uint32_t seq,
                                 uint64_t node_ms, uint16_t value)
{
    const ratemon_sample_t s = { node_ms, seq, value };
    m->observed++;
    if (m->have && boot < m->boot) {
        m->old_boot++;
        return RATEMON_NOT_USED;
    }
    if (!m->have || boot > m->boot || m->n == 0) { /* a new boot's clock shares nothing with the one before */
        m->have = true;
        m->boot = boot;
        m->n = 1;
        m->held[0] = m->last = s;
        return RATEMON_FIRST;
    }
    bool violation = false, last_held = false;
    for (uint32_t i = 0; i <= m->n; i++) { /* the retained readings, then the last one if not among them */
        if (i == m->n && last_held) {
            break;
        }
        const ratemon_sample_t *h = i < m->n ? &m->held[i] : &m->last;
        last_held = last_held || (i < m->n && h->seq == m->last.seq);
        const ratemon_result_t r = compare(m, b, h, &s);
        if (r == RATEMON_DUPLICATE) {
            m->duplicates++;
            m->last = s;
            return r;
        }
        if (r == RATEMON_CLOCK) {
            m->contradictions++;
            return r;
        }
        violation = violation || r == RATEMON_VIOLATION;
    }
    m->last = s;
    retain(m, &s);
    if (violation) {
        m->contradictions++;
        return RATEMON_VIOLATION;
    }
    return RATEMON_CONSISTENT;
}

const char *ratemon_result_name(ratemon_result_t r)
{
    static const char *const N[] = { "NONE", "NOT_USED", "FIRST", "DUPLICATE", "CONSISTENT", "VIOLATION", "CLOCK" };
    return (unsigned)r < sizeof(N) / sizeof(N[0]) ? N[r] : "UNKNOWN";
}

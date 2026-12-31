/* Certified age of sensor readings, and the safety margin that follows from it.
 *
 * An ANCHOR is a reading signed over a challenge this authority issued: it was taken after the
 * challenge, so its age on arrival is at most the time since the challenge. For any later or earlier
 * reading of the same node boot, the difference between the two readings' (arrival - node time),
 * plus an assumed bound on the drift between the clocks, bounds that reading's age. A relay can only
 * delay, which raises the bound; without an anchor there is no bound. Derivation in the supplement.
 * Up to rounding and the form of the drift term, this is the bound that TESLA uses for loose time
 * synchronisation (RFC 4082, section 3.3.1).
 *
 * With the quantity changing no faster than a stated rate, an actuation condition raised by
 * rate x (certified age + time to the output), plus the sensor's error, still holds when the output
 * rises. */
#pragma once
#include "ev_types.h"

typedef struct {
    bool on;
    uint32_t fall_per_s; /* the quantity falls no faster than this, in sensor counts per second */
    uint32_t rise_per_s; /* and rises no faster than this; 0 leaves the upper limit as commanded */
    uint32_t noise;      /* a reading differs from the quantity by no more than this */
    uint32_t drift_ppm;  /* the two clocks drift apart no faster than this */
    uint32_t tail_ms;    /* bounds sample to stamp PLUS check to output; the margin has no other timing term */
    uint32_t max_age_ms; /* 0: the margin grows with the proven age. Otherwise, for comparison, a reading
                            not proven this recent is refused and the margin is sized for this age. */
} certify_config_t;

typedef struct {
    bool have;
    uint32_t boot;      /* node boot the anchor belongs to */
    int64_t offset_ms;  /* anchor arrival time minus its node time */
    int64_t age_ms;     /* proven upper limit on the anchor reading's age on arrival */
    int64_t issued_us;  /* when the challenge it answers was issued */
} certify_t;

#define CERTIFY_MAX_PPM 100000u

void certify_reset(certify_t *c);

/* A reading of node boot `boot`, stamped `node_ms` by the node, answers the challenge issued at
 * `issued_us` and arrived at `t_us`. The caller has verified its tag and the challenge. */
void certify_anchor(certify_t *c, uint32_t drift_ppm, uint32_t boot, uint64_t node_ms, int64_t issued_us,
                    int64_t t_us);

/* An upper limit, in milliseconds, on the age at `t_us` of a reading that has arrived by then; -1 if
 * nothing proves one. */
int64_t certify_age_ms(const certify_t *c, uint32_t drift_ppm, uint32_t boot, uint64_t node_ms, int64_t t_us);

/* How far the quantity may have moved from a reading `age_ms` old, rounded up, plus the noise. */
uint64_t certify_margin(uint32_t rate_per_s, uint32_t noise, int64_t age_ms);

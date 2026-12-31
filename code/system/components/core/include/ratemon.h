/* Rate-bound monitor: do authenticated readings of one sensor-node boot contradict the configured
 * bound on how fast the quantity can change?
 *
 * Two readings (t_i, r_i) and (t_j, r_j), t_i earlier, are consistent with a fall bound v and a
 * reading error e only if
 *
 *     r_i - r_j <= v * dt_max + 2e
 *
 * where dt_max is the LONGEST true time that may separate the two samples: the difference of the node's
 * own time stamps, plus 1 ms of rounding, plus the longest time by which a sample may precede its stamp,
 * plus the clock drift. A rise bound, when one is configured, is checked the same way; without one the
 * quantity may rise at any speed and a rise proves nothing. With equal bounds this is
 * |r_i - r_j| <= v |t_i - t_j| + 2e.
 *
 * Only fields signed by the sensor node enter: boot number, sequence number, time and value. The
 * caller verifies the tag and the node identifier first. Readings of different boots are never compared.
 *
 * What a result means. A contradiction shows that at least one assumption is false: the rate bound,
 * the error bound, the node's honesty or its time stamps, or the drift bound. The absence of one proves
 * NOTHING about the bound: motion between two samples is not seen, and a relay chooses which readings
 * arrive and when. The largest rate that the observed pairs require (need_*) is a LOWER limit on the
 * true largest rate, never an upper one.
 *
 * Memory is bounded. A new reading is compared with every retained one and with the one delivered just
 * before it. It is retained only if no retained reading is within RATEMON_SPACING_MS of its node time,
 * and the one with the oldest node time is dropped when the history is full, so that the history spans
 * real node time however many readings a relay delivers. Two readings that were not delivered one after
 * the other, and neither of which is retained, are not compared. */
#pragma once
#include "ev_types.h"

#define RATEMON_SLOTS 16
#define RATEMON_SPACING_MS 500
#define RATEMON_RATE_MAX 1000000u /* largest rate reported or used, counts per second */

typedef enum {
    RATEMON_NONE = 0,   /* no reading offered */
    RATEMON_NOT_USED,   /* a reading of an older node boot than the one being watched */
    RATEMON_FIRST,      /* nothing to compare with: first of a boot, or first since the history was cleared */
    RATEMON_DUPLICATE,  /* a retained or the last reading delivered again */
    RATEMON_CONSISTENT, /* no retained reading contradicts it */
    RATEMON_VIOLATION,  /* a pair contradicts the rate or error bound */
    RATEMON_CLOCK       /* one boot's sequence numbers and times disagree, or one number has two contents */
} ratemon_result_t;

typedef struct {
    uint32_t fall_per_s; /* the quantity falls no faster than this */
    uint32_t rise_per_s; /* and rises no faster than this; 0: no bound on rising, not checked */
    uint32_t noise;      /* a reading differs from the quantity by no more than this */
    uint32_t drift_ppm;  /* the node clock drifts from true time no faster than this */
    uint32_t sample_ms;  /* a sample precedes its node time stamp by no more than this */
} ratemon_bounds_t;

typedef struct {
    uint64_t ms;
    uint32_t seq;
    uint16_t value;
} ratemon_sample_t;

typedef struct {
    bool have;
    uint32_t boot; /* the node boot being watched */
    uint32_t n;
    ratemon_sample_t held[RATEMON_SLOTS];
    ratemon_sample_t last; /* delivered most recently; meaningful while n > 0 */
    uint32_t need_fall, need_rise; /* largest rate any compared pair requires; a lower limit only */
    uint32_t observed, pairs, contradictions, old_boot, duplicates;
} ratemon_t;

void ratemon_reset(ratemon_t *m);

/* Offers one authenticated, timed reading. */
ratemon_result_t ratemon_observe(ratemon_t *m, const ratemon_bounds_t *b, uint32_t boot, uint32_t seq,
                                 uint64_t node_ms, uint16_t value);

/* Does a change of `delta` counts over node-time difference `dt_ms` exceed what a rate of `rate` allows? */
bool ratemon_exceeds(const ratemon_bounds_t *b, uint32_t rate, int32_t delta, uint64_t dt_ms);

/* The smallest whole rate that allows that change; 0 if the error bound alone explains it. */
uint32_t ratemon_required(const ratemon_bounds_t *b, int32_t delta, uint64_t dt_ms);

const char *ratemon_result_name(ratemon_result_t r);

/* The one record the authority keeps in non-volatile storage.
 * Both counters and the journal phase live in a single blob so they change together: a reset can
 * leave the old record or the new one, never a mix (this relies on the storage layer replacing a
 * blob atomically). A record that fails to decode means "refuse to act", never "start from zero". */
#pragma once
#include "ev_types.h"

#define STATE_BLOB_LEN 32

typedef enum {
    STATE_NONE = 0,        /* nothing accepted yet */
    STATE_PENDING = 1,     /* committed; actuation not yet known to have finished */
    STATE_DONE = 2,        /* the pulse finished */
    STATE_INTERRUPTED = 3, /* found PENDING after a restart: the pulse may or may not have happened */
} state_phase_t;

typedef struct {
    uint64_t cmd_ctr;
    uint64_t ev_ctr;
    uint32_t pulse_ms;
    uint8_t phase;
    uint8_t latched; /* 1: the rate monitor found a contradiction; refuse until explicitly reset */
    uint8_t learned16; /* fall rate the monitor has needed, units of 16 counts/s, rounded up; 0: none */
} state_record_t;

void state_encode(const state_record_t *r, uint8_t out[STATE_BLOB_LEN]);
bool state_decode(const uint8_t *in, size_t len, state_record_t *out);
uint32_t state_crc32(const uint8_t *p, size_t n);

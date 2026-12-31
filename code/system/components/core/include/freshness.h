/* Freshness variants, the experimental variable.
 *   F0 none
 *   F1 strictly increasing counter held in RAM (lost on reset)
 *   F2 the same counter held in non-volatile storage
 *   F3 single-use random challenge from the authority with a time limit */
#pragma once
#include "ev_types.h"

typedef enum { FRESH_NONE = 0, FRESH_RAM = 1, FRESH_STORED = 2, FRESH_CHALLENGE = 3 } fresh_mode_t;

typedef struct {
    char nonce[EV_NONCE_HEX + 1];
    int64_t issued_us;
    bool valid;
} fresh_challenge_t;

void fresh_challenge_clear(fresh_challenge_t *c);

/* Replaces any outstanding challenge with one made from 16 random bytes. */
void fresh_challenge_set(fresh_challenge_t *c, const uint8_t random[EV_NONCE_HEX / 2], int64_t now_us);

/* Judges one counter/nonce pair.
 * ram_last / stored_last: the highest counter already used, in RAM and in storage.
 * stale: the reason to report if the item is old (EV_STALE_CMD or EV_STALE_EV). */
ev_reason_t fresh_check(fresh_mode_t mode, const fresh_challenge_t *c, int64_t now_us, uint32_t window_ms,
                        uint64_t ctr, const char *nonce, uint64_t ram_last, uint64_t stored_last,
                        ev_reason_t stale);

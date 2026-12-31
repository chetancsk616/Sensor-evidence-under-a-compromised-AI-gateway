#include "freshness.h"

#include <string.h>

#include "codec.h"

void fresh_challenge_clear(fresh_challenge_t *c)
{
    memset(c, 0, sizeof(*c));
}

void fresh_challenge_set(fresh_challenge_t *c, const uint8_t random[EV_NONCE_HEX / 2], int64_t now_us)
{
    codec_to_hex(random, EV_NONCE_HEX / 2, c->nonce);
    c->issued_us = now_us;
    c->valid = true;
}

ev_reason_t fresh_check(fresh_mode_t mode, const fresh_challenge_t *c, int64_t now_us, uint32_t window_ms,
                        uint64_t ctr, const char *nonce, uint64_t ram_last, uint64_t stored_last,
                        ev_reason_t stale)
{
    switch (mode) {
    case FRESH_NONE:
        return EV_OK;
    case FRESH_RAM:
        return ctr > ram_last ? EV_OK : stale;
    case FRESH_STORED:
        return ctr > stored_last ? EV_OK : stale;
    case FRESH_CHALLENGE:
        if (!c->valid) {
            return EV_NO_CHAL;
        }
        if (now_us - c->issued_us > (int64_t)window_ms * 1000) {
            return EV_CHAL_EXPIRED;
        }
        return strcmp(nonce, c->nonce) == 0 ? EV_OK : stale;
    default:
        return stale; /* unknown mode: refuse */
    }
}

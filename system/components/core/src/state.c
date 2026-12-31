#include "state.h"

#include <string.h>

/* Layout (little-endian): magic[4] version phase latched learned16 cmd_ctr[8] ev_ctr[8] pulse_ms[4]
 * crc32[4]. Byte 6 was zero before the latch existed, so older records still decode; older firmware
 * rejects a record with the latch set and therefore refuses to act. Byte 7 was zero too and now holds the
 * learned fall rate; older firmware refuses a record where it is set. */
static const uint8_t MAGIC[4] = { 'A', 'U', 'S', 'T' };
#define VERSION 1

uint32_t state_crc32(const uint8_t *p, size_t n)
{
    uint32_t c = 0xffffffffu;
    for (size_t i = 0; i < n; i++) {
        c ^= p[i];
        for (int k = 0; k < 8; k++) {
            c = (c >> 1) ^ (0xedb88320u & (uint32_t)(-(int32_t)(c & 1u)));
        }
    }
    return ~c;
}

static void put(uint8_t *p, uint64_t v, int n)
{
    for (int i = 0; i < n; i++) {
        p[i] = (uint8_t)(v >> (8 * i));
    }
}

static uint64_t get(const uint8_t *p, int n)
{
    uint64_t v = 0;
    for (int i = 0; i < n; i++) {
        v |= (uint64_t)p[i] << (8 * i);
    }
    return v;
}

void state_encode(const state_record_t *r, uint8_t out[STATE_BLOB_LEN])
{
    memset(out, 0, STATE_BLOB_LEN);
    memcpy(out, MAGIC, 4);
    out[4] = VERSION;
    out[5] = r->phase;
    out[6] = r->latched;
    out[7] = r->learned16;
    put(out + 8, r->cmd_ctr, 8);
    put(out + 16, r->ev_ctr, 8);
    put(out + 24, r->pulse_ms, 4);
    put(out + 28, state_crc32(out, 28), 4);
}

bool state_decode(const uint8_t *in, size_t len, state_record_t *out)
{
    if (len != STATE_BLOB_LEN || memcmp(in, MAGIC, 4) != 0 || in[4] != VERSION || in[5] > STATE_INTERRUPTED ||
        in[6] > 1 || (uint32_t)get(in + 28, 4) != state_crc32(in, 28)) {
        return false;
    }
    out->phase = in[5];
    out->latched = in[6];
    out->learned16 = in[7];
    out->cmd_ctr = get(in + 8, 8);
    out->ev_ctr = get(in + 16, 8);
    out->pulse_ms = (uint32_t)get(in + 24, 4);
    return true;
}

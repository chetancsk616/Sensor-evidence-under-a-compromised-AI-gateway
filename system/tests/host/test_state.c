#include "check.h"
#include "state.h"

static void crc_known(void)
{
    CHECK_EQ(state_crc32((const uint8_t *)"123456789", 9), 0xcbf43926u); /* CRC-32 check value */
}

static void round_trip(void)
{
    const state_record_t in = { UINT64_MAX - 5, (9ull << 32) | 77, 200, STATE_PENDING, 0 };
    uint8_t b[STATE_BLOB_LEN];
    state_record_t out;
    state_encode(&in, b);
    CHECK(state_decode(b, sizeof(b), &out));
    CHECK(out.cmd_ctr == in.cmd_ctr && out.ev_ctr == in.ev_ctr);
    CHECK_EQ(out.pulse_ms, 200);
    CHECK_EQ(out.phase, STATE_PENDING);
}

static void every_bit_flip_detected(void)
{
    const state_record_t in = { 1234, 5678, 50, STATE_DONE, 0 };
    uint8_t b[STATE_BLOB_LEN];
    state_record_t out;
    state_encode(&in, b);
    for (int i = 0; i < STATE_BLOB_LEN * 8; i++) {
        b[i / 8] ^= (uint8_t)(1u << (i % 8));
        CHECK(!state_decode(b, sizeof(b), &out));
        b[i / 8] ^= (uint8_t)(1u << (i % 8));
    }
}

static void bad_length_and_content(void)
{
    const state_record_t in = { 1, 2, 3, STATE_DONE, 0 };
    uint8_t b[STATE_BLOB_LEN + 1] = { 0 };
    state_record_t out;
    state_encode(&in, b);
    for (size_t n = 0; n < STATE_BLOB_LEN; n++) {
        CHECK(!state_decode(b, n, &out));
    }
    CHECK(!state_decode(b, STATE_BLOB_LEN + 1, &out));
    state_record_t bad = in;
    bad.phase = 4; /* valid checksum, impossible phase */
    state_encode(&bad, b);
    CHECK(!state_decode(b, STATE_BLOB_LEN, &out));
    memset(b, 0xff, sizeof(b)); /* erased flash */
    CHECK(!state_decode(b, STATE_BLOB_LEN, &out));
    memset(b, 0, sizeof(b));
    CHECK(!state_decode(b, STATE_BLOB_LEN, &out));
}

static void monitor_latch(void)
{
    state_record_t in = { 1234, 5678, 50, STATE_DONE, 1 };
    uint8_t b[STATE_BLOB_LEN];
    state_record_t out;
    state_encode(&in, b);
    CHECK_EQ(b[6], 1);
    CHECK(state_decode(b, sizeof(b), &out));
    CHECK_EQ(out.latched, 1);
    CHECK(out.cmd_ctr == in.cmd_ctr && out.ev_ctr == in.ev_ctr && out.phase == in.phase);
    in.latched = 0; /* the layout of records written before the latch existed */
    state_encode(&in, b);
    CHECK_EQ(b[6], 0);
    CHECK(state_decode(b, sizeof(b), &out));
    CHECK_EQ(out.latched, 0);
    in.latched = 0;
    in.learned16 = 200; /* byte 7 held zero before the learned rate was stored */
    state_encode(&in, b);
    CHECK_EQ(b[7], 200);
    CHECK(state_decode(b, sizeof(b), &out));
    CHECK_EQ(out.learned16, 200);
    in.learned16 = 0;
    state_encode(&in, b);
    CHECK_EQ(b[7], 0);
    CHECK(state_decode(b, sizeof(b), &out));
    CHECK_EQ(out.learned16, 0);
    in.latched = 2; /* valid checksum, impossible value */
    state_encode(&in, b);
    CHECK(!state_decode(b, sizeof(b), &out));
}

int main(void)
{
    RUN(crc_known);
    RUN(round_trip);
    RUN(every_bit_flip_detected);
    RUN(bad_length_and_content);
    RUN(monitor_latch);
    return check_report("state");
}

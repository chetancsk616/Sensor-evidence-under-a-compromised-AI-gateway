/* Wrapper (ours) around ResiliLoop's sg_proto_check, for ctypes. MAC is taken as valid for genuine frames: the relay in these
 * experiments cannot forge, only delay. */
#include "sg_proto.h"
static sg_proto_state_t st;
static sg_proto_opts_t opts = { true, true, true };
static bool mac_ok(const uint8_t *d, size_t n, const uint8_t *m) { (void)d; (void)n; (void)m; return true; }
void shim_reset(void) { sg_proto_reset(&st); }
int shim_feed(long long now_us, unsigned seq, unsigned long long ts_ms, float value)
{
    sg_msg_t m = { SG_MSG_VERSION, SG_MSG_SENSOR, SG_FLAG_MAC, seq, ts_ms, value, {0} }, d;
    uint8_t buf[SG_MSG_LEN];
    sg_msg_encode(&m, buf);
    return (int)sg_proto_check(&st, &opts, buf, SG_MSG_LEN, now_us, mac_ok, &d);
}
long long shim_min_offset_ms(void) { return st.min_offset_ms; }
long long shim_min_offset_at_ms(void) { return st.min_offset_at_ms; }

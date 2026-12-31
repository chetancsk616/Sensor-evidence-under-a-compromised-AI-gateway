#include "helpers.h"
#include "msg.h"

static sim_t s;

static void signs_current_reading(void)
{
    sim_init(&s);
    s.phys = 1234;
    const signed_t e = sensor_evidence(&s, ZERO_NONCE);
    msg_evidence_t m;
    CHECK(msg_parse_evidence(e.body, &m));
    CHECK_EQ(m.value, 1234);
    CHECK_STR(m.node, "sens01");
    CHECK_STR(m.nonce, ZERO_NONCE);
    CHECK(suite_hmac_verify(s.skeys.ev_hmac, e.body, e.tag));
}

static uint64_t counter(void)
{
    const signed_t e = sensor_evidence(&s, ZERO_NONCE);
    msg_evidence_t m;
    memset(&m, 0, sizeof(m));
    CHECK(msg_parse_evidence(e.body, &m));
    return m.ctr;
}

static void counter_increases_across_restarts(void)
{
    sim_init(&s);
    uint64_t last = 0;
    for (int boot = 0; boot < 5; boot++) {
        for (int i = 0; i < 5; i++) {
            const uint64_t c = counter();
            CHECK(c > last);
            last = c;
        }
        sim_reset_sensor(&s);
    }
}

static void refuses(void)
{
    sim_init(&s);
    static const char *const BAD[] = { "read", "read 00", "read zz112233445566778899aabbccddeeff",
                                       "read " ZERO_NONCE " extra" };
    for (size_t i = 0; i < sizeof(BAD) / sizeof(BAD[0]); i++) {
        CHECK(sim_sensor_command(&s, BAD[i]));
        CHECK(strncmp(s.out, "#ERR", 4) == 0);
    }
    s.fail_sensor = true;
    sim_sensor_command(&s, "read " ZERO_NONCE);
    CHECK_STR(s.out, "#ERR,sensor read failed\n");
    s.fail_sensor = false;
    s.sensor.seq = UINT32_MAX; /* would repeat a counter */
    sim_sensor_command(&s, "read " ZERO_NONCE);
    CHECK_STR(s.out, "#ERR,counter exhausted\n");
    s.sensor.seq = 0;
    s.skeys.suite = (suite_id_t)7;
    sim_sensor_command(&s, "read " ZERO_NONCE);
    CHECK_STR(s.out, "#ERR,signing failed\n");
    CHECK(!sim_sensor_command(&s, "reader"));
    CHECK(!sim_sensor_command(&s, "stim 1"));
}

static void init_rules(void)
{
    sensor_node_t n;
    const sensor_platform_t p = { 0 };
    CHECK(!sensor_init(&n, "sens01", &p, 0));
    CHECK(!sensor_init(&n, "", &p, 1));
    CHECK(!sensor_init(&n, "abcdefghijklmnop", &p, 1));
    CHECK(sensor_init(&n, "sens01", &p, 1));
    CHECK_STR(sensor_status_text(SENSOR_OK), "ok");
    CHECK_STR(sensor_status_text((sensor_status_t)99), "unknown");
}

int main(void)
{
    RUN(signs_current_reading);
    RUN(counter_increases_across_restarts);
    RUN(refuses);
    RUN(init_rules);
    return check_report("sensor_node");
}

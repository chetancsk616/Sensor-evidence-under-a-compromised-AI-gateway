#include "check.h"
#include "msg.h"

#define N "00112233445566778899aabbccddeeff"

static void command_ok(void)
{
    msg_command_t c;
    CHECK(msg_parse_command("C1|auth01|42|" N "|50|2000|4095", &c));
    CHECK_STR(c.device, "auth01");
    CHECK_EQ(c.ctr, 42);
    CHECK_STR(c.nonce, N);
    CHECK_EQ(c.pulse_ms, 50);
    CHECK_EQ(c.lo, 2000);
    CHECK_EQ(c.hi, 4095);
}

static void command_bad(void)
{
    static const char *const BAD[] = {
        "", "C1", "C2|auth01|42|" N "|50|2000|4095", "E1|auth01|42|" N "|50|2000|4095",
        "C1|auth01|42|" N "|50|2000", "C1|auth01|42|" N "|50|2000|4095|1", "C1||42|" N "|50|2000|4095",
        "C1|abcdefghijklmnop|42|" N "|50|2000|4095", "C1|auth01|-1|" N "|50|2000|4095",
        "C1|auth01|18446744073709551616|" N "|50|2000|4095", "C1|auth01|42|0011|50|2000|4095",
        "C1|auth01|42|" N "|1000001|2000|4095", "C1|auth01|42|" N "|50|4096|4095",
        "C1|auth01|42|" N "|50|2000|4096", "C1|auth01|42|" N "|5 0|2000|4095", "C1|auth01|042|" N "|50|2000|4095",
    };
    msg_command_t c;
    for (size_t i = 0; i < sizeof(BAD) / sizeof(BAD[0]); i++) {
        CHECK(!msg_parse_command(BAD[i], &c));
    }
    char huge[EV_BODY_MAX + 50];
    memset(huge, 'a', sizeof(huge) - 1);
    huge[sizeof(huge) - 1] = '\0';
    CHECK(!msg_parse_command(huge, &c));
    msg_evidence_t e;
    CHECK(!msg_parse_evidence(huge, &e));
}

static void evidence_round_trip(void)
{
    msg_evidence_t e = { "sens01", (7ull << 32) | 3, N, 3021, false, 0 }, back;
    char body[EV_BODY_MAX + 1];
    CHECK(msg_format_evidence(&e, body, sizeof(body)));
    CHECK_STR(body, "E1|sens01|30064771075|" N "|3021");
    CHECK(msg_parse_evidence(body, &back));
    CHECK_STR(back.node, e.node);
    CHECK_EQ(back.ctr, e.ctr);
    CHECK_EQ(back.value, e.value);
    CHECK(!msg_format_evidence(&e, body, 10)); /* never truncates silently */
}

static void evidence_bad(void)
{
    msg_evidence_t e;
    CHECK(!msg_parse_evidence("E1|sens01|1|" N "|4096", &e));
    CHECK(!msg_parse_evidence("E1|sens01|1|" N, &e));
    CHECK(!msg_parse_evidence("C1|sens01|1|" N "|5", &e));
    CHECK(!msg_parse_evidence("E1|sens01|1|" N "0|5", &e));
}

static void receipt_format(void)
{
    msg_receipt_t r = { "auth01", N, 3, 99, 2 };
    char body[EV_BODY_MAX + 1];
    CHECK(msg_format_receipt(&r, body, sizeof(body)));
    CHECK_STR(body, "R1|auth01|" N "|3|99|2");
    CHECK(!msg_format_receipt(&r, body, 5));
}

int main(void)
{
    RUN(command_ok);
    RUN(command_bad);
    RUN(evidence_round_trip);
    RUN(evidence_bad);
    RUN(receipt_format);
    return check_report("messages");
}

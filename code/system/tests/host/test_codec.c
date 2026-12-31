#include "check.h"
#include "codec.h"

static void hex_round_trip(void)
{
    uint8_t in[256], back[256];
    char s[513];
    for (int i = 0; i < 256; i++) {
        in[i] = (uint8_t)i;
    }
    codec_to_hex(in, 256, s);
    CHECK_EQ(strlen(s), 512);
    CHECK(codec_is_hex(s, 512));
    CHECK(codec_from_hex(s, back, 256));
    CHECK(memcmp(in, back, 256) == 0);
}

static void hex_rejects(void)
{
    uint8_t out[2];
    CHECK(!codec_is_hex("ABCD", 4));  /* uppercase */
    CHECK(!codec_is_hex("abc", 4));   /* short */
    CHECK(!codec_is_hex("abcde", 4)); /* long */
    CHECK(!codec_is_hex("abg0", 4));
    CHECK(!codec_from_hex("abc", out, 2));
    CHECK(codec_is_hex("", 0));
}

static void number_accepts(void)
{
    uint64_t v = 99;
    CHECK(codec_parse_u64("0", 10, &v) && v == 0);
    CHECK(codec_parse_u64("4095", 4095, &v) && v == 4095);
    CHECK(codec_parse_u64("18446744073709551615", UINT64_MAX, &v) && v == UINT64_MAX);
}

static void number_rejects(void)
{
    uint64_t v = 7;
    static const char *const BAD[] = { "",    "-1",  "+1",   " 1",  "1 ",  "01",  "00",  "1.0", "0x10",
                                       "1e3", "abc", "18446744073709551616", "99999999999999999999999" };
    for (size_t i = 0; i < sizeof(BAD) / sizeof(BAD[0]); i++) {
        CHECK(!codec_parse_u64(BAD[i], UINT64_MAX, &v));
    }
    CHECK(!codec_parse_u64("4096", 4095, &v));
    CHECK_EQ(v, 7); /* untouched on failure */
}

static void fields(void)
{
    char *f[3];
    char ok[] = "a|bb|c";
    CHECK(codec_split_fields(ok, f, 3));
    CHECK_STR(f[0], "a");
    CHECK_STR(f[1], "bb");
    CHECK_STR(f[2], "c");
    char few[] = "a|b", many[] = "a|b|c|d", empty[] = "a||c", trail[] = "a|b|", lead[] = "|b|c", none[] = "";
    CHECK(!codec_split_fields(few, f, 3));
    CHECK(!codec_split_fields(many, f, 3));
    CHECK(!codec_split_fields(empty, f, 3));
    CHECK(!codec_split_fields(trail, f, 3));
    CHECK(!codec_split_fields(lead, f, 3));
    CHECK(!codec_split_fields(none, f, 3));
}

static void args(void)
{
    char *v[3];
    char a[] = "  req   x  y ", b[] = "a b c d", c[] = "", d[] = "    ";
    CHECK_EQ(codec_split_args(a, v, 3), 3);
    CHECK_STR(v[0], "req");
    CHECK_STR(v[2], "y");
    CHECK_EQ(codec_split_args(b, v, 3), -1);
    CHECK_EQ(codec_split_args(c, v, 3), 0);
    CHECK_EQ(codec_split_args(d, v, 3), 0);
}

static codec_line_status_t feed(codec_line_t *l, const char *s, size_t n)
{
    codec_line_status_t st = CODEC_LINE_MORE;
    for (size_t i = 0; i < n; i++) {
        st = codec_line_feed(l, s[i]);
    }
    return st;
}

static void lines(void)
{
    static codec_line_t l;
    codec_line_reset(&l);
    CHECK_EQ(feed(&l, "info\n", 5), CODEC_LINE_READY);
    CHECK_STR(l.buf, "info");
    CHECK_EQ(feed(&l, "\r\n", 2), CODEC_LINE_MORE); /* blank lines are ignored */
    CHECK_EQ(feed(&l, "a\r", 2), CODEC_LINE_READY);
    CHECK_STR(l.buf, "a");
    CHECK_EQ(feed(&l, "ab\0cd\n", 6), CODEC_LINE_TOO_LONG); /* embedded NUL: refuse the line */
    for (int i = 0; i < EV_LINE_MAX - 1; i++) {
        codec_line_feed(&l, 'x');
    }
    CHECK_EQ(codec_line_feed(&l, '\n'), CODEC_LINE_READY); /* longest line that fits */
    CHECK_EQ(strlen(l.buf), EV_LINE_MAX - 1);
    for (int i = 0; i < EV_LINE_MAX * 3; i++) {
        codec_line_feed(&l, 'x');
    }
    CHECK_EQ(codec_line_feed(&l, '\n'), CODEC_LINE_TOO_LONG);
    CHECK_EQ(feed(&l, "ok\n", 3), CODEC_LINE_READY); /* recovers afterwards */
    CHECK_STR(l.buf, "ok");
}

static void reasons(void)
{
    CHECK_STR(ev_reason_name(EV_OK), "OK");
    CHECK_STR(ev_reason_name(EV_STALE_EV), "STALE_EV");
    CHECK_STR(ev_reason_name(EV_NOT_READY), "NOT_READY");
    CHECK_STR(ev_reason_name(EV_REASON_COUNT), "UNKNOWN");
}

int main(void)
{
    RUN(hex_round_trip);
    RUN(hex_rejects);
    RUN(number_accepts);
    RUN(number_rejects);
    RUN(fields);
    RUN(args);
    RUN(lines);
    RUN(reasons);
    return check_report("codec");
}

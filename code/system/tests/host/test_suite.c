#include "check.h"
#include "keyring.h"

/* RFC 6979 appendix A.2.5: a P-256 key pair and the signature of "sample" with SHA-256. */
#define KAT_PRIV "c9afa9d845ba75166b5c215767b1d6934e50c3db36e89b127b8a622b120f6721"
#define KAT_PUB                                                          \
    "0460fed4ba255a9d31c961eb74c6356d68c049b8923b61fa6ce669622e60f29fb6" \
    "7903fe1008b8bc99a41ae9e95628bc64f2f1b20c2d7e9f5177a3c294d4462299"
#define KAT_SIG                                                        \
    "efd48b2aacb6a8fd1140dd9cd45e81d69d2c877b56aaf991c34d0ea84eaf3716" \
    "f7cb1c942d657c41d436c7a1b6e29f65f3e900dbb9aff4064dc4ab2f843acda8"

#include "codec.h"

static int test_rng(void *ctx, unsigned char *out, size_t n)
{
    unsigned *s = ctx;
    for (size_t i = 0; i < n; i++) {
        *s = *s * 1103515245u + 12345u;
        out[i] = (unsigned char)(*s >> 16);
    }
    return 0;
}

static int broken_rng(void *ctx, unsigned char *out, size_t n)
{
    (void)ctx;
    (void)out;
    (void)n;
    return -1;
}

static void selftest(void)
{
    CHECK(suite_selftest());
}

static void hmac(void)
{
    uint8_t key[32], other[32];
    memset(key, 0x0b, sizeof(key));
    memset(other, 0x0c, sizeof(other));
    char tag[65];
    CHECK(suite_hmac_sign(key, "hello", tag, sizeof(tag)));
    CHECK(suite_hmac_verify(key, "hello", tag));
    CHECK(!suite_hmac_verify(key, "hellp", tag));
    CHECK(!suite_hmac_verify(other, "hello", tag));
    CHECK(!suite_hmac_sign(key, "hello", tag, 64)); /* no room for the terminator */
    for (int i = 0; i < 64; i++) {
        const char keep = tag[i];
        tag[i] = keep == '0' ? '1' : '0';
        CHECK(!suite_hmac_verify(key, "hello", tag));
        tag[i] = keep;
    }
    char shorter[65];
    memcpy(shorter, tag, 65);
    shorter[63] = '\0';
    CHECK(!suite_hmac_verify(key, "hello", shorter));
    CHECK(!suite_hmac_verify(key, "hello", ""));
}

static void ecdsa_known_answer(void)
{
    uint8_t pub[65];
    CHECK(codec_from_hex(KAT_PUB, pub, sizeof(pub)));
    CHECK(suite_ecdsa_verify(pub, "sample", KAT_SIG));
    CHECK(!suite_ecdsa_verify(pub, "sampla", KAT_SIG));
}

static void ecdsa_sign_verify(void)
{
    uint8_t priv[32], pub[65];
    CHECK(codec_from_hex(KAT_PRIV, priv, sizeof(priv)));
    CHECK(codec_from_hex(KAT_PUB, pub, sizeof(pub)));
    unsigned seed = 1;
    char tag[129];
    CHECK(suite_ecdsa_sign(priv, test_rng, &seed, "sample", tag, sizeof(tag)));
    CHECK_STR(tag, KAT_SIG); /* deterministic signing reproduces the published signature */
    seed = 999;
    CHECK(suite_ecdsa_sign(priv, test_rng, &seed, "sample", tag, sizeof(tag)));
    CHECK_STR(tag, KAT_SIG); /* whatever the random source returns */
    CHECK(suite_ecdsa_sign(priv, test_rng, &seed, "message", tag, sizeof(tag)));
    CHECK(suite_ecdsa_verify(pub, "message", tag));
    CHECK(!suite_ecdsa_verify(pub, "messagf", tag));
    tag[10] = tag[10] == '0' ? '1' : '0';
    CHECK(!suite_ecdsa_verify(pub, "message", tag));
    CHECK(!suite_ecdsa_sign(priv, test_rng, &seed, "message", tag, 128));
    CHECK(!suite_ecdsa_sign(priv, broken_rng, NULL, "message", tag, sizeof(tag)));
}

static void ecdsa_rejects_bad_input(void)
{
    uint8_t pub[65], zero[32] = { 0 };
    CHECK(codec_from_hex(KAT_PUB, pub, sizeof(pub)));
    char tag[129];
    memset(tag, '0', 128);
    tag[128] = '\0';
    CHECK(!suite_ecdsa_verify(pub, "sample", tag)); /* r = s = 0 */
    memset(tag, 'f', 128);
    CHECK(!suite_ecdsa_verify(pub, "sample", tag)); /* r, s above the group order */
    CHECK(!suite_ecdsa_verify(pub, "sample", "abcd"));
    pub[64] ^= 1; /* not on the curve */
    CHECK(!suite_ecdsa_verify(pub, "sample", KAT_SIG));
    unsigned seed = 1;
    CHECK(!suite_ecdsa_sign(zero, test_rng, &seed, "sample", tag, sizeof(tag)));
}

static void keyring_routing(void)
{
    authority_keys_t a;
    sensor_keys_t s;
    memset(&a, 0, sizeof(a));
    memset(&s, 0, sizeof(s));
    memset(a.op_hmac, 1, 32);
    memset(a.ev_hmac, 2, 32);
    memset(s.ev_hmac, 2, 32);
    memset(a.receipt_hmac, 3, 32);
    CHECK(codec_from_hex(KAT_PRIV, s.ev_priv, 32));
    CHECK(codec_from_hex(KAT_PUB, a.ev_pub, 65));
    CHECK(codec_from_hex(KAT_PUB, a.op_pub, 65));
    unsigned seed = 7;
    char tag[129];
    CHECK(keyring_sign_ev(&s, test_rng, &seed, "E1|x", tag, sizeof(tag)));
    CHECK_EQ(strlen(tag), 64);
    CHECK(keyring_verify_ev(&a, "E1|x", tag));
    CHECK(!keyring_verify_cmd(&a, "E1|x", tag)); /* roles use different keys */
    s.suite = SUITE_ECDSA;
    CHECK(keyring_sign_ev(&s, test_rng, &seed, "E1|x", tag, sizeof(tag)));
    CHECK_EQ(strlen(tag), 128);
    CHECK(!keyring_verify_ev(&a, "E1|x", tag)); /* authority still expects HMAC */
    a.suite = SUITE_ECDSA;
    CHECK(keyring_verify_ev(&a, "E1|x", tag));
    CHECK(keyring_sign_receipt(&a, "R1|x", tag, sizeof(tag)));
    CHECK(suite_hmac_verify(a.receipt_hmac, "R1|x", tag));
    a.suite = (suite_id_t)7;
    s.suite = (suite_id_t)7;
    CHECK(!keyring_verify_cmd(&a, "R1|x", tag));
    CHECK(!keyring_sign_ev(&s, test_rng, &seed, "E1|x", tag, sizeof(tag)));
    suite_id_t id;
    CHECK(keyring_parse_suite("hmac", &id) && id == SUITE_HMAC);
    CHECK(keyring_parse_suite("ecdsa", &id) && id == SUITE_ECDSA);
    CHECK(!keyring_parse_suite("none", &id));
}

int main(void)
{
    RUN(selftest);
    RUN(hmac);
    RUN(ecdsa_known_answer);
    RUN(ecdsa_sign_verify);
    RUN(ecdsa_rejects_bad_input);
    RUN(keyring_routing);
    return check_report("crypto");
}

#include "suite.h"

#include <string.h>

#include "codec.h"
#include "mbedtls/ecdsa.h"
#include "mbedtls/ecp.h"
#include "mbedtls/md.h"

static bool digest(const char *body, uint8_t out[32])
{
    return mbedtls_md(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), (const unsigned char *)body, strlen(body),
                      out) == 0;
}

static bool hmac_raw(const uint8_t *key, size_t key_len, const char *body, uint8_t mac[32])
{
    return mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), key, key_len, (const unsigned char *)body,
                           strlen(body), mac) == 0;
}

bool suite_hmac_sign(const uint8_t key[SUITE_HMAC_KEY_LEN], const char *body, char *tag, size_t cap)
{
    uint8_t mac[32];
    if (cap < 2 * sizeof(mac) + 1 || !hmac_raw(key, SUITE_HMAC_KEY_LEN, body, mac)) {
        return false;
    }
    codec_to_hex(mac, sizeof(mac), tag);
    return true;
}

bool suite_hmac_verify(const uint8_t key[SUITE_HMAC_KEY_LEN], const char *body, const char *tag)
{
    char want[65];
    if (!codec_is_hex(tag, 64) || !suite_hmac_sign(key, body, want, sizeof(want))) {
        return false;
    }
    volatile uint8_t diff = 0;
    for (int i = 0; i < 64; i++) {
        diff |= (uint8_t)(want[i] ^ tag[i]);
    }
    return diff == 0;
}

bool suite_ecdsa_sign(const uint8_t priv[SUITE_ECDSA_PRIV_LEN], suite_rng_fn rng, void *rng_ctx, const char *body,
                      char *tag, size_t cap)
{
    uint8_t h[32], raw[64];
    mbedtls_ecp_group grp;
    mbedtls_mpi d, r, s;
    mbedtls_ecp_group_init(&grp);
    mbedtls_mpi_init(&d);
    mbedtls_mpi_init(&r);
    mbedtls_mpi_init(&s);
    const bool ok = cap >= 2 * sizeof(raw) + 1 && digest(body, h) &&
                    mbedtls_ecp_group_load(&grp, MBEDTLS_ECP_DP_SECP256R1) == 0 &&
                    mbedtls_mpi_read_binary(&d, priv, SUITE_ECDSA_PRIV_LEN) == 0 &&
                    mbedtls_ecp_check_privkey(&grp, &d) == 0 &&
                    /* Deterministic (RFC 6979): a weak random source cannot leak the key. The
                     * generator is used only for blinding. */
                    mbedtls_ecdsa_sign_det_ext(&grp, &r, &s, &d, h, sizeof(h), MBEDTLS_MD_SHA256, rng, rng_ctx) == 0 &&
                    mbedtls_mpi_write_binary(&r, raw, 32) == 0 && mbedtls_mpi_write_binary(&s, raw + 32, 32) == 0;
    if (ok) {
        codec_to_hex(raw, sizeof(raw), tag);
    }
    mbedtls_mpi_free(&s);
    mbedtls_mpi_free(&r);
    mbedtls_mpi_free(&d);
    mbedtls_ecp_group_free(&grp);
    return ok;
}

bool suite_ecdsa_verify(const uint8_t pub[SUITE_ECDSA_PUB_LEN], const char *body, const char *tag)
{
    uint8_t h[32], raw[64];
    if (!codec_from_hex(tag, raw, sizeof(raw))) {
        return false;
    }
    mbedtls_ecp_group grp;
    mbedtls_ecp_point q;
    mbedtls_mpi r, s;
    mbedtls_ecp_group_init(&grp);
    mbedtls_ecp_point_init(&q);
    mbedtls_mpi_init(&r);
    mbedtls_mpi_init(&s);
    const bool ok = digest(body, h) && mbedtls_ecp_group_load(&grp, MBEDTLS_ECP_DP_SECP256R1) == 0 &&
                    mbedtls_ecp_point_read_binary(&grp, &q, pub, SUITE_ECDSA_PUB_LEN) == 0 &&
                    mbedtls_ecp_check_pubkey(&grp, &q) == 0 && mbedtls_mpi_read_binary(&r, raw, 32) == 0 &&
                    mbedtls_mpi_read_binary(&s, raw + 32, 32) == 0 &&
                    mbedtls_ecdsa_verify(&grp, h, sizeof(h), &q, &r, &s) == 0;
    mbedtls_mpi_free(&s);
    mbedtls_mpi_free(&r);
    mbedtls_ecp_point_free(&q);
    mbedtls_ecp_group_free(&grp);
    return ok;
}

bool suite_selftest(void)
{
    uint8_t mac[32];
    char hex[65];
    if (!hmac_raw((const uint8_t *)"Jefe", 4, "what do ya want for nothing?", mac)) {
        return false;
    }
    codec_to_hex(mac, sizeof(mac), hex);
    return strcmp(hex, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843") == 0;
}

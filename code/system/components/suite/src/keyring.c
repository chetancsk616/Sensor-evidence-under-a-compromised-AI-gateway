#include "keyring.h"

#include <string.h>

static bool verify(suite_id_t suite, const uint8_t *hmac_key, const uint8_t *pub, const char *body, const char *tag)
{
    if (suite == SUITE_HMAC) {
        return suite_hmac_verify(hmac_key, body, tag);
    }
    return suite == SUITE_ECDSA && suite_ecdsa_verify(pub, body, tag);
}

bool keyring_verify_cmd(const authority_keys_t *k, const char *body, const char *tag)
{
    return verify(k->suite, k->op_hmac, k->op_pub, body, tag);
}

bool keyring_verify_ev(const authority_keys_t *k, const char *body, const char *tag)
{
    return verify(k->suite, k->ev_hmac, k->ev_pub, body, tag);
}

bool keyring_sign_receipt(const authority_keys_t *k, const char *body, char *tag, size_t cap)
{
    return suite_hmac_sign(k->receipt_hmac, body, tag, cap);
}

bool keyring_sign_ev(const sensor_keys_t *k, suite_rng_fn rng, void *rng_ctx, const char *body, char *tag,
                     size_t cap)
{
    if (k->suite == SUITE_HMAC) {
        return suite_hmac_sign(k->ev_hmac, body, tag, cap);
    }
    return k->suite == SUITE_ECDSA && suite_ecdsa_sign(k->ev_priv, rng, rng_ctx, body, tag, cap);
}

bool keyring_parse_suite(const char *name, suite_id_t *out)
{
    if (strcmp(name, "hmac") == 0) {
        *out = SUITE_HMAC;
    } else if (strcmp(name, "ecdsa") == 0) {
        *out = SUITE_ECDSA;
    } else {
        return false;
    }
    return true;
}

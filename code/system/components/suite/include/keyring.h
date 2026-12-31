/* The keys each role holds, and the active signature suite. With ECDSA the authority holds only
 * public keys for the operator and the sensor node. Receipts always use HMAC. */
#pragma once
#include "suite.h"

typedef struct {
    suite_id_t suite;
    uint8_t op_hmac[SUITE_HMAC_KEY_LEN];
    uint8_t ev_hmac[SUITE_HMAC_KEY_LEN];
    uint8_t receipt_hmac[SUITE_HMAC_KEY_LEN];
    uint8_t op_pub[SUITE_ECDSA_PUB_LEN];
    uint8_t ev_pub[SUITE_ECDSA_PUB_LEN];
} authority_keys_t;

typedef struct {
    suite_id_t suite;
    uint8_t ev_hmac[SUITE_HMAC_KEY_LEN];
    uint8_t ev_priv[SUITE_ECDSA_PRIV_LEN];
} sensor_keys_t;

bool keyring_verify_cmd(const authority_keys_t *k, const char *body, const char *tag);
bool keyring_verify_ev(const authority_keys_t *k, const char *body, const char *tag);
bool keyring_sign_receipt(const authority_keys_t *k, const char *body, char *tag, size_t cap);
bool keyring_sign_ev(const sensor_keys_t *k, suite_rng_fn rng, void *rng_ctx, const char *body, char *tag,
                     size_t cap);

/* "hmac" or "ecdsa". */
bool keyring_parse_suite(const char *name, suite_id_t *out);

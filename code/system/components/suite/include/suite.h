/* Signature suites over a message body, using mbedTLS on both the ESP32 and the PC tests.
 *   HMAC-SHA-256: 32-byte shared key, 64 hex characters.
 *   ECDSA P-256 / SHA-256: raw r || s, 128 hex characters. */
#pragma once
#include "ev_types.h"

#define SUITE_HMAC_KEY_LEN 32
#define SUITE_ECDSA_PRIV_LEN 32
#define SUITE_ECDSA_PUB_LEN 65 /* 0x04 || X || Y */

typedef enum { SUITE_HMAC = 0, SUITE_ECDSA = 1 } suite_id_t;

/* Same signature as mbedTLS f_rng: returns 0 on success. */
typedef int (*suite_rng_fn)(void *ctx, unsigned char *out, size_t n);

bool suite_hmac_sign(const uint8_t key[SUITE_HMAC_KEY_LEN], const char *body, char *tag, size_t cap);

/* The comparison takes the same time wherever the tags differ. */
bool suite_hmac_verify(const uint8_t key[SUITE_HMAC_KEY_LEN], const char *body, const char *tag);

bool suite_ecdsa_sign(const uint8_t priv[SUITE_ECDSA_PRIV_LEN], suite_rng_fn rng, void *rng_ctx, const char *body,
                      char *tag, size_t cap);

bool suite_ecdsa_verify(const uint8_t pub[SUITE_ECDSA_PUB_LEN], const char *body, const char *tag);

/* RFC 4231 test case 2: proves the HMAC path works before any request is judged. */
bool suite_selftest(void);

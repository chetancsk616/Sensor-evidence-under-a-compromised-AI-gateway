/* The three signed message bodies. Tags are computed over the exact body text.
 *   command  C1|device|counter|nonce|pulse_ms|lo|hi
 *   evidence E1|node|counter|nonce|value
 *   timed    E2|node|counter|nonce|value|node_ms   (node clock at the reading; used by the screen)
 *   receipt  R1|device|nonce|boot|counter|state
 * The leading type field separates the domains even if two roles ever shared a key. */
#pragma once
#include "ev_types.h"

#define MSG_PULSE_PARSE_MAX 1000000 /* syntactic bound; the policy applies the real limit */

typedef struct {
    char device[EV_ID_MAX + 1];
    uint64_t ctr;
    char nonce[EV_NONCE_HEX + 1];
    uint32_t pulse_ms;
    uint16_t lo, hi;
} msg_command_t;

typedef struct {
    char node[EV_ID_MAX + 1];
    uint64_t ctr;
    char nonce[EV_NONCE_HEX + 1];
    uint16_t value;
    bool has_ms;
    uint64_t ms; /* node clock at the reading, E2 only */
} msg_evidence_t;

typedef struct {
    char device[EV_ID_MAX + 1];
    char nonce[EV_NONCE_HEX + 1];
    uint32_t boot;
    uint64_t ctr;
    uint8_t state; /* state_phase_t */
} msg_receipt_t;

bool msg_parse_command(const char *body, msg_command_t *out);
bool msg_parse_evidence(const char *body, msg_evidence_t *out);

/* Formatters return false if the result would not fit in n bytes. */
bool msg_format_evidence(const msg_evidence_t *e, char *out, size_t n);
bool msg_format_receipt(const msg_receipt_t *r, char *out, size_t n);

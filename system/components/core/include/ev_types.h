/* Shared limits and decision codes. Portable C99: no ESP-IDF headers in components/core. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define EV_NONCE_HEX 32   /* 16 random bytes */
#define EV_BODY_MAX 160   /* signed message body, without terminator */
#define EV_TAG_MAX 128    /* hex: 64 for HMAC-SHA-256, 128 for ECDSA P-256 (r || s) */
#define EV_ID_MAX 15
#define EV_LINE_MAX 800   /* one console line, including terminator */
#define EV_ADC_MAX 4095

typedef enum {
    EV_OK = 0,
    EV_BAD_FORM,
    EV_BAD_CMD_TAG,
    EV_BAD_CMD_FIELDS,
    EV_WRONG_DEVICE,
    EV_NO_CHAL,
    EV_CHAL_EXPIRED,
    EV_STALE_CMD,
    EV_BAD_VALUE,
    EV_SENSOR_FAIL,
    EV_BAD_EV_TAG,
    EV_BAD_EV_FIELDS,
    EV_WRONG_NODE,
    EV_STALE_EV,
    EV_CONDITION,
    EV_OVER_LIMIT,
    EV_RATE,
    EV_STORE_FAIL,
    EV_ACT_FAIL,
    EV_NOT_READY,
    EV_SCREENED, /* vetoed by the optional screen after every base check had passed */
    EV_NO_BOUND, /* the age guard is on and nothing proves how old the reading is */
    EV_MARGIN,   /* the condition does not hold once the quantity may have moved since the reading */
    EV_TOO_OLD,  /* a fixed maximum age is set and the reading is not proven that recent */
    EV_BOUND_VIOLATED, /* the rate monitor's latch is set: readings contradicted a configured bound */
    EV_REASON_COUNT
} ev_reason_t;

const char *ev_reason_name(ev_reason_t r);

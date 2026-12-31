/* The authority's decision pipeline. It owns no hardware: everything outside the logic is reached
 * through authority_platform_t, so the same compiled code runs on the ESP32 and in the PC tests
 * (including tests that cut execution at any platform call to imitate a reset). */
#pragma once
#include "certify.h"
#include "ev_types.h"
#include "freshness.h"
#include "msg.h"
#include "policy.h"
#include "ratemon.h"
#include "screen.h"
#include "state.h"

typedef enum { ARCH_GATEWAY = 'A', ARCH_DIRECT = 'B', ARCH_SIGNED_NODE = 'C' } auth_arch_t;
typedef enum { ORDER_COMMIT_FIRST = 0, ORDER_ACT_FIRST = 1 } auth_order_t;

/* Points reported through platform->trace, in the order they are reached. */
typedef enum {
    STAGE_IDLE,
    STAGE_START,
    STAGE_CMD_AUTH,  /* command authenticated and fresh */
    STAGE_SENSOR,    /* sensor value established */
    STAGE_POLICY,    /* policy passed */
    STAGE_COMMIT,    /* about to record freshness state */
    STAGE_COMMITTED, /* freshness state recorded */
    STAGE_ACT,       /* about to start the pulse */
    STAGE_ACTED,     /* pulse started */
    STAGE_DONE,
    STAGE_COUNT
} auth_stage_t;

typedef enum { LOAD_OK, LOAD_EMPTY, LOAD_ERROR } auth_load_t;

typedef struct {
    void *ctx;
    int64_t (*now_us)(void *ctx);
    bool (*random)(void *ctx, uint8_t *out, size_t n);
    auth_load_t (*load)(void *ctx, uint8_t *blob, size_t cap, size_t *len);
    bool (*store)(void *ctx, const uint8_t *blob, size_t len); /* must replace atomically */
    bool (*erase)(void *ctx);
    int (*read_sensor)(void *ctx);                  /* one raw sample, < 0 on failure */
    bool (*actuate)(void *ctx, uint32_t pulse_ms); /* start a pulse; call authority_pulse_ended later */
    bool (*verify_cmd)(void *ctx, const char *body, const char *tag);
    bool (*verify_ev)(void *ctx, const char *body, const char *tag);
    bool (*sign_receipt)(void *ctx, const char *body, char *tag, size_t cap);
    void (*trace)(void *ctx, auth_stage_t stage); /* optional */
} authority_platform_t;

/* What a contradiction found by the rate monitor does. The monitor runs only with the age guard on
 * (C), whose bounds it checks.
 *   OBSERVE   report it; change nothing
 *   FAILSAFE  set a latch, kept in storage: every actuation is refused until it is explicitly reset
 *   ADAPTIVE  empirical, NO safety guarantee: the guard uses the largest rate that observed pairs
 *             require, if above the configured one. Motion that no pair shows is not covered, the raised
 *             rate is forgotten at a restart, and a clock contradiction still sets the latch. */
/*   PERSIST   as ADAPTIVE, but the rate it learned is kept in storage (rounded up to a multiple of 16) and
 *             survives a restart; headroom_pct (100 = none) scales the learned part. Same limit: motion
 *             that no pair shows is not covered. Only an explicit monitor reset, or a clear, forgets it. */
typedef enum { WATCH_OFF = 0, WATCH_OBSERVE = 1, WATCH_FAILSAFE = 2, WATCH_ADAPTIVE = 3, WATCH_PERSIST = 4 } watch_mode_t;

typedef struct {
    watch_mode_t mode;
    uint32_t sample_ms; /* a sample precedes its node time stamp by no more than this */
    uint32_t headroom_pct; /* PERSIST: the learned rate is multiplied by this / 100; 0 is read as 100 */
} watch_config_t;

typedef struct {
    char device_id[EV_ID_MAX + 1];
    char node_id[EV_ID_MAX + 1];
    auth_arch_t arch;
    fresh_mode_t fresh;
    auth_order_t order;
    bool journal; /* record PENDING / DONE so an interrupted command can be reported */
    uint32_t window_ms;
    int sensor_samples;
    policy_limits_t limits;
    certify_config_t guard; /* C only: raise the condition by what may have changed since the reading */
    watch_config_t watch;   /* C with the guard: check the guard's bounds against the readings */
} authority_config_t;

typedef struct {
    authority_config_t cfg;
    authority_platform_t p;
    bool ready;                       /* false: stored state unreadable, every request is refused */
    uint32_t boot;                    /* supplied by the platform; only reported in receipts */
    uint64_t ram_cmd, ram_ev;         /* F1 */
    state_record_t stored;            /* mirror of the non-volatile record */
    fresh_challenge_t chal;           /* F3 */
    volatile bool pulsing;
    volatile bool pulse_finished;     /* set by authority_pulse_ended, consumed by authority_poll */
    volatile int64_t last_end_us;
    certify_t cert;   /* the age anchor; memory only, so a restart leaves nothing proven */
    ratemon_t watch;  /* readings compared by the rate monitor; memory only */
    bool latched;     /* a contradiction was found; mirrored in the stored record */
    ratemon_result_t watched; /* the result for the reading of the last request or anchor */
    screen_t *screen; /* optional, set by the platform after authority_init; NULL = none */
} authority_t;

typedef struct {
    const char *cmd_body, *cmd_tag;
    const char *value;              /* A only */
    const char *ev_body, *ev_tag;   /* C only */
} authority_request_t;

typedef struct {
    ev_reason_t reason;
    int value;                 /* sensor value used, or -1 */
    int64_t age_ms;            /* certified age of the reading at the guard's check, or -1 */
    int64_t total_us, store_us;
    int64_t stage_us[STAGE_COUNT]; /* time from start at which each stage was reached, or -1 */
} authority_decision_t;

void authority_default_config(authority_config_t *cfg);

/* Loads stored state. Returns false (and refuses all requests) if it cannot be trusted. */
bool authority_init(authority_t *a, const authority_config_t *cfg, const authority_platform_t *p, uint32_t boot);

/* Applies a new configuration and discards any outstanding challenge. */
bool authority_configure(authority_t *a, const authority_config_t *cfg);

bool authority_challenge(authority_t *a, char out[EV_NONCE_HEX + 1]);

authority_decision_t authority_request(authority_t *a, const authority_request_t *r);

/* Takes a reading signed over the outstanding challenge as the age anchor, without any command. */
ev_reason_t authority_anchor(authority_t *a, const char *ev_body, const char *ev_tag);

/* The operator's explicit act after a contradiction: the cause has been dealt with, or a separately
 * justified bound installed. Clears the latch (in storage first) and the monitor's history. It must not
 * be available to the gateway. False, with the latch still set, if storage fails. */
bool authority_monitor_reset(authority_t *a);

/* The bound on falling that the guard uses now: the configured one, or in ADAPTIVE the raised one. */
uint32_t authority_working_fall(const authority_t *a);

/* May be called from a timer context: touches only the three volatile fields. */
void authority_pulse_ended(authority_t *a);

/* Call from the main loop: records DONE after a pulse. */
void authority_poll(authority_t *a);

/* Signed statement about the last accepted command, bound to the operator's nonce. */
bool authority_receipt(authority_t *a, const char *nonce, char *body, size_t body_cap, char *tag, size_t tag_cap);

/* Test instrumentation: erase stored state and all freshness memory. */
bool authority_clear(authority_t *a);

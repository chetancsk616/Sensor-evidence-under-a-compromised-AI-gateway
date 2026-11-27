/* Capability-Aligned Monotone Screening (CAMS): see system/ml/SPEC_ML.md.
 *
 * An optional second opinion on the authority. It sees each request after the tags have been
 * checked, turns it into features whose direction the gateway can only move one way, scores them
 * against a model of benign traffic, and may VETO a request the base rules would accept. It can
 * never turn a refusal into an acceptance. */
#pragma once
#include "ev_types.h"

#define SCREEN_FEATURES 13
#define SCREEN_UP 11          /* features 0..10: only high values are suspicious, see SPEC_ML.md */
#define SCREEN_BINS 64
#define SCREEN_CLASSES 9
#define SCREEN_REASONS 24
#define SCREEN_INPUTS (SCREEN_FEATURES + 2 + SCREEN_REASONS)
#define SCREEN_RECENT 32
#define SCREEN_DUPS 16
#define SCREEN_VETOED 16
/* The smallest delay seen is allowed to grow by 1 ms in this many microseconds (100 ppm), so that two
 * clocks drifting apart do not make every later message look delayed. */
#define SCREEN_DRIFT_US_PER_MS 10000000

typedef enum {
    F_CMD_LATE, F_EV_LATE, F_CHAL_AGE, F_CHALS, F_BAD_RECENT, F_DUP_CMD, F_RATE, F_YOUNG, F_EV_GAP, F_EV_BACK,
    F_LEAD, /* how long before the command was signed the reading was taken; delaying changes nothing */
    F_VALUE_JUMP, F_PULSE_MS
} screen_feature_t;

typedef enum { SCREEN_OFF = 0, SCREEN_OBSERVE = 1, SCREEN_ENFORCE = 2 } screen_mode_t;

/* A step function: s(u) = s[k] for the largest k with at[k] <= u, and 0 below at[0]. */
typedef struct {
    uint32_t n;
    float at[SCREEN_BINS];
    float s[SCREEN_BINS];
} screen_steps_t;

/* Fixed size, no pointers: the same bytes load on the computer and compile into the firmware. */
typedef struct {
    screen_steps_t upper[SCREEN_FEATURES]; /* surprisal of "at least u" */
    screen_steps_t lower[SCREEN_FEATURES]; /* surprisal of "at most u", stored against -u; two-sided only */
    float tail_beta[SCREEN_FEATURES];      /* slope beyond the last step; 0 = flat */
    uint32_t two_sided;                    /* bit j: feature j uses the lower table too */
    uint32_t name_only;                    /* bit j: feature j informs the class, never the score */
    uint32_t top_k;                        /* number of largest surprisals summed */
    float tau;                             /* veto if score > tau */
    float weight[SCREEN_CLASSES][SCREEN_INPUTS];
    float bias[SCREEN_CLASSES];
    uint32_t mask[SCREEN_REASONS];         /* bit c: class c possible after this base reason */
} screen_model_t;

/* What the authority learned about one request. Only authenticated fields are marked present. */
typedef struct {
    int64_t t_us;
    bool cmd_auth;
    uint64_t cmd_ctr;      /* the operator's millisecond clock */
    uint32_t pulse_ms;
    bool ev_present;       /* the architecture uses evidence and a tag was checked */
    bool ev_auth;
    uint64_t ev_ctr;       /* node boot << 32 | sequence */
    bool ev_has_ms;
    uint64_t ev_ms;        /* node's millisecond clock at the reading */
    int value;             /* sensor value used, or -1 */
    bool chal_valid;
    int64_t chal_issued_us;
} screen_obs_t;

typedef struct {
    float f[SCREEN_FEATURES];
    float s[SCREEN_FEATURES];
    float score;
    bool scored;
    bool vetoed;
    int cls;               /* -1 if there is no model */
} screen_result_t;

typedef struct {
    screen_mode_t mode;
    const screen_model_t *model; /* NULL: features only */
    /* history since the authority started */
    bool have_cmd_off, have_ev_off, have_value, have_ev_last;
    int64_t cmd_off_ms, ev_off_ms;
    int64_t cmd_off_at_us, ev_off_at_us; /* when each smallest delay was seen */
    uint32_t ev_off_boot;
    int last_value;
    uint64_t ev_last;
    uint32_t chals;
    uint32_t requests;
    struct { int64_t t_us; bool bad; } recent[SCREEN_RECENT];
    uint32_t recent_n, recent_next;
    uint64_t dups[SCREEN_DUPS];
    uint32_t dups_n, dups_next;
    uint64_t vetoed[SCREEN_VETOED]; /* commands this screen refused: they stay refused */
    uint32_t vetoed_n, vetoed_next;
    screen_result_t last;
} screen_t;

/* Forget all history (at start-up). Keeps mode and model. */
void screen_reset(screen_t *s);

void screen_challenge_issued(screen_t *s);

/* Compute features and score for a request from the history before it. */
void screen_score(screen_t *s, const screen_obs_t *o);

/* Call once for every request after the decision: classifies it (scoring first if needed) and adds
 * it to the history. */
void screen_finish(screen_t *s, const screen_obs_t *o, ev_reason_t reason);

/* The monotone surprisal of one feature value; exposed for tests. */
float screen_surprisal(const screen_model_t *m, int feature, float u);

/* Sum of the k largest of the SCREEN_FEATURES values. */
float screen_top_sum(const float s[SCREEN_FEATURES], uint32_t k);

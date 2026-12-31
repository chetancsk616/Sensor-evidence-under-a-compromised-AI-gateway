#include "screen.h"

#include <string.h>

#define BAD_WINDOW_US 10000000
#define RATE_WINDOW_US 2000000
#define YOUNG_REQUESTS 8

void screen_reset(screen_t *s)
{
    const screen_mode_t mode = s->mode;
    const screen_model_t *model = s->model;
    memset(s, 0, sizeof(*s));
    s->mode = mode;
    s->model = model;
    s->last.cls = -1;
}

void screen_challenge_issued(screen_t *s)
{
    if (s->chals < UINT32_MAX) {
        s->chals++;
    }
}

static float step_value(const screen_steps_t *t, float u, float beta)
{
    if (t->n == 0 || u < t->at[0]) {
        return 0.0f;
    }
    uint32_t lo = 0, hi = t->n - 1; /* invariant: at[lo] <= u */
    while (lo < hi) {
        const uint32_t mid = (lo + hi + 1) / 2;
        if (t->at[mid] <= u) {
            lo = mid;
        } else {
            hi = mid - 1;
        }
    }
    float v = t->s[lo];
    if (lo == t->n - 1 && beta > 0.0f) {
        v += (u - t->at[lo]) / beta;
    }
    return v;
}

float screen_surprisal(const screen_model_t *m, int j, float u)
{
    float v = step_value(&m->upper[j], u, m->tail_beta[j]);
    if (m->two_sided & (1u << j)) {
        const float w = step_value(&m->lower[j], -u, m->tail_beta[j]);
        if (w > v) {
            v = w;
        }
    }
    return v;
}

float screen_top_sum(const float s[SCREEN_FEATURES], uint32_t k)
{
    float top[SCREEN_FEATURES];
    memcpy(top, s, sizeof(top));
    if (k > SCREEN_FEATURES) {
        k = SCREEN_FEATURES;
    }
    float sum = 0.0f;
    for (uint32_t i = 0; i < k; i++) { /* selection of the k largest */
        uint32_t best = i;
        for (uint32_t j = i + 1; j < SCREEN_FEATURES; j++) {
            if (top[j] > top[best]) {
                best = j;
            }
        }
        const float x = top[best];
        top[best] = top[i];
        top[i] = x;
        sum += x;
    }
    return sum;
}

static float clamp_nonneg(int64_t x)
{
    return x > 0 ? (float)x : 0.0f;
}

/* A smallest delay as it stands now: what was seen, plus the allowance for clock drift since. */
static int64_t drifted(int64_t off_ms, int64_t seen_us, int64_t now_us)
{
    return off_ms + (now_us - seen_us) / SCREEN_DRIFT_US_PER_MS;
}

static void features(const screen_t *s, const screen_obs_t *o, float f[SCREEN_FEATURES])
{
    memset(f, 0, SCREEN_FEATURES * sizeof(f[0]));
    const int64_t t_ms = o->t_us / 1000;
    const int64_t cmd_off = drifted(s->cmd_off_ms, s->cmd_off_at_us, o->t_us);
    const int64_t ev_off = drifted(s->ev_off_ms, s->ev_off_at_us, o->t_us);
    if (o->cmd_auth && s->have_cmd_off) {
        f[F_CMD_LATE] = clamp_nonneg(t_ms - (int64_t)o->cmd_ctr - cmd_off);
    }
    if (o->ev_auth && o->ev_has_ms && s->have_ev_off && s->ev_off_boot == (uint32_t)(o->ev_ctr >> 32)) {
        f[F_EV_LATE] = clamp_nonneg(t_ms - (int64_t)o->ev_ms - ev_off);
    }
    if (o->chal_valid) {
        f[F_CHAL_AGE] = clamp_nonneg((o->t_us - o->chal_issued_us) / 1000);
    }
    f[F_CHALS] = (float)s->chals;

    uint32_t bad = 0, near = 0;
    for (uint32_t i = 0; i < s->recent_n; i++) {
        const int64_t age = o->t_us - s->recent[i].t_us;
        bad += s->recent[i].bad && age <= BAD_WINDOW_US;
        near += age <= RATE_WINDOW_US;
    }
    f[F_BAD_RECENT] = (float)bad;
    f[F_RATE] = (float)near;

    if (o->cmd_auth) {
        uint32_t same = 0;
        for (uint32_t i = 0; i < s->dups_n; i++) {
            same += s->dups[i] == o->cmd_ctr;
        }
        f[F_DUP_CMD] = (float)same;
        f[F_PULSE_MS] = (float)o->pulse_ms;
    }
    f[F_YOUNG] = s->requests < YOUNG_REQUESTS ? (float)(YOUNG_REQUESTS - s->requests) : 0.0f;

    if (o->ev_auth && s->have_ev_last && (o->ev_ctr >> 32) == (s->ev_last >> 32)) {
        const int64_t d = (int64_t)(o->ev_ctr & 0xffffffffu) - (int64_t)(s->ev_last & 0xffffffffu);
        f[F_EV_GAP] = clamp_nonneg(d - 1);
        f[F_EV_BACK] = clamp_nonneg(1 - d); /* 1 for the same reading again, more for an older one */
    }
    /* Causal order: a reading is requested after the command exists. Both times are signed and
     * moved to this clock with the smallest delays seen, so holding a message back changes nothing. */
    if (o->cmd_auth && o->ev_auth && o->ev_has_ms && s->have_cmd_off && s->have_ev_off &&
        s->ev_off_boot == (uint32_t)(o->ev_ctr >> 32)) {
        f[F_LEAD] = (float)(((int64_t)o->cmd_ctr + cmd_off) - ((int64_t)o->ev_ms + ev_off));
    }
    if (o->value >= 0 && s->have_value) {
        const int d = o->value - s->last_value;
        f[F_VALUE_JUMP] = (float)(d < 0 ? -d : d);
    }
}

void screen_score(screen_t *s, const screen_obs_t *o)
{
    screen_result_t *r = &s->last;
    memset(r, 0, sizeof(*r));
    r->cls = -1;
    features(s, o, r->f);
    if (s->model != NULL) {
        for (int j = 0; j < SCREEN_FEATURES; j++) {
            r->s[j] = screen_surprisal(s->model, j, r->f[j]);
        }
        /* Features that describe what came before this request, or compare it with an earlier value
         * (name_only), help to name a threat but never to veto: otherwise earlier traffic would get
         * the next good request refused. */
        float counted[SCREEN_FEATURES];
        for (int j = 0; j < SCREEN_FEATURES; j++) {
            counted[j] = (s->model->name_only & (1u << j)) ? 0.0f : r->s[j];
        }
        r->score = screen_top_sum(counted, s->model->top_k);
        bool again = false; /* sending a refused command a second time does not get it through */
        for (uint32_t i = 0; o->cmd_auth && i < s->vetoed_n; i++) {
            again = again || s->vetoed[i] == o->cmd_ctr;
        }
        /* A reading from before the node's latest restart that the screen has seen cannot be checked
         * for delay, so it is refused whatever its score. */
        const bool outdated = o->ev_auth && o->ev_has_ms && s->have_ev_off &&
                              (uint32_t)(o->ev_ctr >> 32) < s->ev_off_boot;
        r->vetoed = s->mode == SCREEN_ENFORCE && (again || outdated || r->score > s->model->tau);
    }
    r->scored = true;
}

static int classify(const screen_t *s, const screen_obs_t *o, ev_reason_t reason)
{
    const screen_model_t *m = s->model;
    if (m == NULL) {
        return -1;
    }
    float x[SCREEN_INPUTS];
    memset(x, 0, sizeof(x));
    memcpy(x, s->last.s, SCREEN_FEATURES * sizeof(x[0]));
    x[SCREEN_FEATURES] = o->cmd_auth ? 0.0f : 1.0f;
    x[SCREEN_FEATURES + 1] = o->ev_present && !o->ev_auth ? 1.0f : 0.0f;
    const unsigned rs = (unsigned)reason < SCREEN_REASONS ? (unsigned)reason : 0u;
    x[SCREEN_FEATURES + 2 + rs] = 1.0f;

    const uint32_t mask = m->mask[rs] != 0 ? m->mask[rs] : (1u << SCREEN_CLASSES) - 1u;
    int best = -1;
    float best_z = 0.0f;
    for (int c = 0; c < SCREEN_CLASSES; c++) {
        if (!(mask & (1u << c))) {
            continue;
        }
        float z = m->bias[c];
        for (int i = 0; i < SCREEN_INPUTS; i++) {
            z += m->weight[c][i] * x[i];
        }
        if (best < 0 || z > best_z) {
            best = c;
            best_z = z;
        }
    }
    return best;
}

void screen_finish(screen_t *s, const screen_obs_t *o, ev_reason_t reason)
{
    if (!s->last.scored) {
        screen_score(s, o);
        s->last.vetoed = false; /* the base rules had already refused it */
    }
    s->last.cls = classify(s, o, reason);
    s->last.scored = false; /* the next request is scored afresh */

    const int64_t t_ms = o->t_us / 1000;
    if (o->cmd_auth) {
        const int64_t off = t_ms - (int64_t)o->cmd_ctr;
        if (!s->have_cmd_off || off <= drifted(s->cmd_off_ms, s->cmd_off_at_us, o->t_us)) {
            s->cmd_off_ms = off;
            s->cmd_off_at_us = o->t_us;
            s->have_cmd_off = true;
        }
        s->dups[s->dups_next] = o->cmd_ctr;
        s->dups_next = (s->dups_next + 1) % SCREEN_DUPS;
        s->dups_n += s->dups_n < SCREEN_DUPS;
    }
    if (o->ev_auth && o->ev_has_ms) {
        const int64_t off = t_ms - (int64_t)o->ev_ms;
        const uint32_t boot = (uint32_t)(o->ev_ctr >> 32);
        /* Only a newer node boot replaces the estimate: a saved reading from an earlier boot must not
         * be able to disturb it. */
        if (!s->have_ev_off || boot > s->ev_off_boot ||
            (boot == s->ev_off_boot && off <= drifted(s->ev_off_ms, s->ev_off_at_us, o->t_us))) {
            s->ev_off_ms = off;
            s->ev_off_at_us = o->t_us;
            s->ev_off_boot = boot;
            s->have_ev_off = true;
        }
    }
    /* Everything below depends on what the base rules said, not on the screen's own verdict: if a veto
     * froze the reference points, each veto would make the next more likely, without end. */
    const bool passed = reason == EV_OK || reason == EV_SCREENED;
    if (reason == EV_SCREENED && o->cmd_auth) {
        s->vetoed[s->vetoed_next] = o->cmd_ctr;
        s->vetoed_next = (s->vetoed_next + 1) % SCREEN_VETOED;
        s->vetoed_n += s->vetoed_n < SCREEN_VETOED;
    }
    s->recent[s->recent_next].t_us = o->t_us;
    s->recent[s->recent_next].bad = !passed;
    s->recent_next = (s->recent_next + 1) % SCREEN_RECENT;
    s->recent_n += s->recent_n < SCREEN_RECENT;
    if (s->requests < UINT32_MAX) {
        s->requests++;
    }
    if (passed) { /* only requests the base rules pass move the reference points */
        s->chals = 0;
        if (o->value >= 0) {
            s->last_value = o->value;
            s->have_value = true;
        }
        if (o->ev_auth) {
            s->ev_last = o->ev_ctr;
            s->have_ev_last = true;
        }
    }
}

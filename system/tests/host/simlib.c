/* Flat C interface to the simulator for Python (ctypes). */
#include <stdlib.h>
#include <string.h>

#include "sim.h"

sim_t *simlib_new(void)
{
    sim_t *s = malloc(sizeof(*s));
    if (s != NULL) {
        sim_init(s);
    }
    return s;
}

void simlib_free(sim_t *s)
{
    free(s);
}

size_t simlib_size(void)
{
    return sizeof(sim_t);
}

/* Save and restore into the same object, so internal pointers stay valid. */
void simlib_save(const sim_t *s, void *buf)
{
    memcpy(buf, s, sizeof(*s));
}

void simlib_load(sim_t *s, const void *buf)
{
    memcpy(s, buf, sizeof(*s));
}

void simlib_set_keys(sim_t *s, const uint8_t *op_hmac, const uint8_t *ev_hmac, const uint8_t *receipt_hmac,
                     const uint8_t *op_pub, const uint8_t *ev_pub, const uint8_t *ev_priv)
{
    memcpy(s->akeys.op_hmac, op_hmac, 32);
    memcpy(s->akeys.ev_hmac, ev_hmac, 32);
    memcpy(s->skeys.ev_hmac, ev_hmac, 32);
    memcpy(s->akeys.receipt_hmac, receipt_hmac, 32);
    memcpy(s->akeys.op_pub, op_pub, 65);
    memcpy(s->akeys.ev_pub, ev_pub, 65);
    memcpy(s->skeys.ev_priv, ev_priv, 32);
}

const char *simlib_authority(sim_t *s, const char *line)
{
    if (!sim_authority_command(s, line)) {
        return "#ERR,unknown command\n";
    }
    return s->out;
}

const char *simlib_sensor(sim_t *s, const char *line)
{
    if (!sim_sensor_command(s, line)) {
        return "#ERR,unknown command\n";
    }
    return s->out;
}

size_t simlib_model_size(void)
{
    return sizeof(screen_model_t);
}

void simlib_set_model(sim_t *s, const void *model)
{
    if (model == NULL) {
        s->screen.model = NULL;
        return;
    }
    memcpy(&s->model, model, sizeof(s->model));
    s->screen.model = &s->model;
}

void simlib_advance(sim_t *s, int64_t us)
{
    sim_advance(s, us);
}

void simlib_reset_authority(sim_t *s)
{
    sim_reset_authority(s);
}

void simlib_reset_sensor(sim_t *s)
{
    sim_reset_sensor(s);
}

void simlib_set_phys(sim_t *s, int value)
{
    s->phys = value;
}

void simlib_set_crash(sim_t *s, int opportunity)
{
    s->crash_at = opportunity;
}

int simlib_crashed(const sim_t *s)
{
    return s->crashed ? 1 : 0;
}

int simlib_crash_stage(const sim_t *s)
{
    return s->crash_stage;
}

int64_t simlib_now(const sim_t *s)
{
    return s->now_us;
}

/* rises since the last call, current level; widths_us receives up to cap completed pulses */
int simlib_observe(sim_t *s, int *level, int64_t *widths_us, int cap, int *nwidths)
{
    const int n = s->obs_nwidths < cap ? s->obs_nwidths : cap;
    memcpy(widths_us, s->obs_widths, (size_t)n * sizeof(widths_us[0]));
    *nwidths = n;
    int rises = 0;
    sim_observe(s, &rises, level);
    return rises;
}

/* Everything that can influence a future decision, for state hashing:
 * ram_cmd, ram_ev, stored cmd, stored ev, stored phase, challenge valid, challenge expired, ready */
void simlib_state(const sim_t *s, uint64_t out[8], char nonce[EV_NONCE_HEX + 1])
{
    const authority_t *a = &s->auth;
    out[0] = a->ram_cmd;
    out[1] = a->ram_ev;
    out[2] = a->stored.cmd_ctr;
    out[3] = a->stored.ev_ctr;
    out[4] = a->stored.phase;
    out[5] = a->chal.valid;
    out[6] = a->chal.valid && s->now_us - a->chal.issued_us > (int64_t)a->cfg.window_ms * 1000;
    out[7] = a->ready;
    memcpy(nonce, a->chal.nonce, EV_NONCE_HEX + 1);
}

/* Two simulated boards and the wires between them, running the real core and suite code.
 * Time is virtual. A "reset" can be injected at any crash opportunity inside an authority command:
 * every stage the pipeline reports, and just before and just after each storage write and pulse
 * start. The whole struct is plain data, so a test can copy it to save and restore a state. */
#pragma once
#include <setjmp.h>

#include "authority.h"
#include "keyring.h"
#include "sensor_node.h"
#include "shell.h"

#define SIM_MAX_PULSES 64
#define SIM_OUT_MAX 4096

typedef struct {
    int64_t now_us;
    uint64_t rng_state;
    int phys;                       /* the physical quantity, as an ADC reading */

    authority_t auth;
    authority_keys_t akeys;
    sensor_node_t sensor;
    sensor_keys_t skeys;

    screen_t screen;
    screen_model_t model; /* used when screen.model points here */

    uint8_t flash[STATE_BLOB_LEN];  /* authority non-volatile record */
    size_t flash_len;               /* 0 = empty */
    uint32_t auth_boot, sensor_boot;

    bool line_high;                 /* actuation wire */
    int64_t pulse_start_us, pulse_end_us;
    int pulses_total;               /* every rising edge since sim_init */
    int obs_rises;                  /* rising edges since the last observation */
    int obs_nwidths;
    int64_t obs_widths[SIM_MAX_PULSES];

    /* fault injection */
    int crash_at;                   /* reset at this opportunity of the next command; -1 = never */
    int opportunities;              /* seen during the current command */
    bool crashed;                   /* the last command ended in a reset */
    int crash_stage;                /* last stage reached before it */
    int last_stage;
    bool fail_store, fail_load, fail_random, fail_sensor, fail_actuate, torn_store;
    int stores;                     /* successful storage writes */

    jmp_buf escape;
    char out[SIM_OUT_MAX];
    size_t out_len;
} sim_t;

void sim_init(sim_t *s);                        /* fresh boards, empty storage, test keys */
void sim_reset_authority(sim_t *s);             /* power cycle: RAM lost, storage kept */
void sim_reset_sensor(sim_t *s);
void sim_advance(sim_t *s, int64_t us);         /* move time on; ends pulses that are due */
void sim_observe(sim_t *s, int *rises, int *level);

/* Run one console line; the reply is left in s->out. Returns false for an unknown command. */
bool sim_authority_command(sim_t *s, const char *line);
bool sim_sensor_command(sim_t *s, const char *line);

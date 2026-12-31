/* The sensor node: turns a challenge into signed evidence about its own reading. */
#pragma once
#include "ev_types.h"

typedef struct {
    void *ctx;
    int64_t (*now_us)(void *ctx);
    int (*read_sensor)(void *ctx); /* one raw sample, < 0 on failure */
    bool (*sign)(void *ctx, const char *body, char *tag, size_t cap);
} sensor_platform_t;

typedef struct {
    char node_id[EV_ID_MAX + 1];
    sensor_platform_t p;
    uint32_t boot; /* persisted by the platform and increased on every start */
    uint32_t seq;
    int samples;
    bool timed; /* sign the reading time too (E2) */
} sensor_node_t;

typedef enum { SENSOR_OK, SENSOR_BAD_NONCE, SENSOR_READ_FAIL, SENSOR_EXHAUSTED, SENSOR_SIGN_FAIL } sensor_status_t;

/* boot must be > 0 and never reused, otherwise evidence counters could repeat. */
bool sensor_init(sensor_node_t *s, const char *node_id, const sensor_platform_t *p, uint32_t boot);

sensor_status_t sensor_read(sensor_node_t *s, const char *nonce, char *body, size_t body_cap, char *tag,
                            size_t tag_cap, int64_t *sign_us);

const char *sensor_status_text(sensor_status_t st);

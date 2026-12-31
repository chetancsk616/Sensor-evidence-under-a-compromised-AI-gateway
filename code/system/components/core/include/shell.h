/* Text command interface. Gateway-reachable: chal, req, receipt (authority) and read (sensor).
 * The remaining commands are test instrumentation and are outside the attacker model. */
#pragma once
#include "authority.h"
#include "sensor_node.h"

#define SHELL_MAX_ARGS 8

typedef void (*shell_out_fn)(void *ctx, const char *line);

/* Both handlers modify `line`. They return false, printing nothing, for a command they do not
 * know, so the platform can add its own. Otherwise they print result lines and one #OK or #ERR. */
bool shell_authority(authority_t *a, char *line, shell_out_fn out, void *ctx);
bool shell_sensor(sensor_node_t *s, char *line, shell_out_fn out, void *ctx);

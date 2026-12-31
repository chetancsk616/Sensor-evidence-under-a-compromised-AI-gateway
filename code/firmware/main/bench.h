#pragma once
#include "esp_err.h"

/* kind: "sha256", "hmac" or "ecdsa" (P-256 verify, mbedTLS software).
 * Prints "BENCH,..." lines with min/median/p99/max/mean in microseconds and
 * the sampler-task stack usage. Returns ESP_OK on success. */
esp_err_t bench_run(const char *kind, int iters);

#include "bench.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <inttypes.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_timer.h"
#include "mbedtls/md.h"
#include "mbedtls/sha256.h"
#include "mbedtls/ecdsa.h"
#include "mbedtls/ecp.h"
#include "mbedtls/entropy.h"
#include "mbedtls/ctr_drbg.h"

#define BENCH_STACK 16384

typedef struct {
    const char *kind;
    int iters;
    TaskHandle_t waiter;
    esp_err_t rc;
} bctx_t;

static int cmp_u32(const void *a, const void *b)
{
    const uint32_t x = *(const uint32_t *)a;
    const uint32_t y = *(const uint32_t *)b;
    return (x > y) - (x < y);
}

static void report(const char *name, uint32_t *t, int n, int64_t total_us)
{
    qsort(t, (size_t)n, sizeof(uint32_t), cmp_u32);
    const int p99 = (int)((n * 99 + 99) / 100) - 1;       /* nearest-rank */
    const UBaseType_t hwm = uxTaskGetStackHighWaterMark(NULL);
    printf("BENCH,%s,iters=%d,min_us=%" PRIu32 ",median_us=%" PRIu32 ",p99_us=%" PRIu32
           ",max_us=%" PRIu32 ",mean_us=%.2f,stack_used_bytes=%u\n",
           name, n, t[0], t[n / 2], t[p99 < 0 ? 0 : p99], t[n - 1],
           (double)total_us / (double)n, (unsigned)(BENCH_STACK - hwm));
}

static void bench_task(void *arg)
{
    bctx_t *c = (bctx_t *)arg;
    const int n = c->iters;
    uint32_t *t = malloc((size_t)n * sizeof(uint32_t));
    c->rc = ESP_OK;

    if (t == NULL) {
        c->rc = ESP_ERR_NO_MEM;
    } else if (strcmp(c->kind, "sha256") == 0 || strcmp(c->kind, "hmac") == 0) {
        unsigned char msg[64], key[32], out[32];
        memset(msg, 0xA5, sizeof(msg));
        memset(key, 0x3C, sizeof(key));
        const bool hmac = (c->kind[0] == 'h');
        const mbedtls_md_info_t *info = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
        int64_t total = 0;
        for (int i = 0; i < n; i++) {
            const int64_t a = esp_timer_get_time();
            if (hmac) {
                mbedtls_md_hmac(info, key, sizeof(key), msg, sizeof(msg), out);
            } else {
                mbedtls_sha256(msg, sizeof(msg), out, 0);
            }
            const int64_t b = esp_timer_get_time();
            t[i] = (uint32_t)(b - a);
            total += (b - a);
        }
        report(c->kind, t, n, total);
    } else if (strcmp(c->kind, "ecdsa") == 0) {
        mbedtls_entropy_context ent;
        mbedtls_ctr_drbg_context drbg;
        mbedtls_ecdsa_context ctx;
        mbedtls_entropy_init(&ent);
        mbedtls_ctr_drbg_init(&drbg);
        mbedtls_ecdsa_init(&ctx);
        unsigned char hash[32], sig[MBEDTLS_ECDSA_MAX_LEN];
        size_t slen = 0;
        unsigned char msg[64];
        memset(msg, 0x5A, sizeof(msg));
        mbedtls_sha256(msg, sizeof(msg), hash, 0);

        int rc = mbedtls_ctr_drbg_seed(&drbg, mbedtls_entropy_func, &ent,
                                       (const unsigned char *)"pilot", 5);
        if (rc == 0) {
            rc = mbedtls_ecdsa_genkey(&ctx, MBEDTLS_ECP_DP_SECP256R1, mbedtls_ctr_drbg_random, &drbg);
        }
        if (rc == 0) {
            rc = mbedtls_ecdsa_write_signature(&ctx, MBEDTLS_MD_SHA256, hash, sizeof(hash),
                                               sig, sizeof(sig), &slen,
                                               mbedtls_ctr_drbg_random, &drbg);
        }
        if (rc != 0) {
            printf("#ERR,ecdsa setup failed rc=-0x%04x\n", (unsigned)-rc);
            c->rc = ESP_FAIL;
        } else {
            int64_t total = 0;
            int bad = 0;
            for (int i = 0; i < n; i++) {
                const int64_t a = esp_timer_get_time();
                const int v = mbedtls_ecdsa_read_signature(&ctx, hash, sizeof(hash), sig, slen);
                const int64_t b = esp_timer_get_time();
                if (v != 0) {
                    bad++;
                }
                t[i] = (uint32_t)(b - a);
                total += (b - a);
            }
            report("ecdsa_p256_verify", t, n, total);
            if (bad) {
                printf("#ERR,ecdsa verify failures=%d\n", bad);
                c->rc = ESP_FAIL;
            }
        }
        mbedtls_ecdsa_free(&ctx);
        mbedtls_ctr_drbg_free(&drbg);
        mbedtls_entropy_free(&ent);
    } else {
        c->rc = ESP_ERR_INVALID_ARG;
    }

    free(t);
    xTaskNotifyGive(c->waiter);
    vTaskDelete(NULL);
}

esp_err_t bench_run(const char *kind, int iters)
{
    if (iters < 5 || iters > 20000) {
        return ESP_ERR_INVALID_ARG;
    }
    bctx_t c = { .kind = kind, .iters = iters, .waiter = xTaskGetCurrentTaskHandle(), .rc = ESP_OK };
    if (xTaskCreatePinnedToCore(bench_task, "bench", BENCH_STACK, &c, 5, NULL, 1) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }
    ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
    return c.rc;
}

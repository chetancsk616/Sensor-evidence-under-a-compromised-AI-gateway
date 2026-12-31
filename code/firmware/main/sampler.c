#include "sampler.h"

#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_timer.h"
#include "esp_heap_caps.h"

/* One record = 4 bytes: 16-bit inter-sample interval (us, saturating) and a
 * 16-bit word holding the 12-bit raw ADC value plus two status bits. */
typedef struct {
    uint16_t d;
    uint16_t v;
} rec_t;

#define V_RAW_MASK  0x0FFFu
#define V_ST_ERR    (1u << 12)
#define V_ST_SAT    (1u << 13)

typedef struct {
    const sampler_cfg_t *cfg;
    rec_t *buf;
    uint32_t n;
    uint32_t fail;
    uint32_t sat;
    int64_t t_start;
    int64_t t_end;
    esp_err_t err;
    TaskHandle_t waiter;
} ctx_t;

static void sampler_task(void *arg)
{
    ctx_t *c = (ctx_t *)arg;
    adc_oneshot_unit_handle_t h = NULL;

    adc_oneshot_unit_init_cfg_t ic = {
        .unit_id = (c->cfg->adc == 1) ? ADC_UNIT_1 : ADC_UNIT_2,
        .ulp_mode = ADC_ULP_MODE_DISABLE,
    };
    c->err = adc_oneshot_new_unit(&ic, &h);

    if (c->err == ESP_OK) {
        /* ESP32: GPIO34 = ADC1_CH6, GPIO25 = ADC2_CH8 (datasheet pin table). */
        const adc_channel_t ch = (c->cfg->adc == 1) ? ADC_CHANNEL_6 : ADC_CHANNEL_8;
        adc_oneshot_chan_cfg_t cc = {
            .atten = ADC_ATTEN_DB_12,
            .bitwidth = ADC_BITWIDTH_12,
        };
        c->err = adc_oneshot_config_channel(h, ch, &cc);

        if (c->err == ESP_OK) {
            TickType_t period = pdMS_TO_TICKS(1000 / c->cfg->rate_hz);
            if (period < 1) {
                period = 1;
            }
            TickType_t last = xTaskGetTickCount();
            int64_t prev = esp_timer_get_time();
            c->t_start = prev;

            for (uint32_t i = 0; i < c->n; i++) {
                vTaskDelayUntil(&last, period);
                const int64_t t = esp_timer_get_time();

                int raw = 0;
                const esp_err_t e = adc_oneshot_read(h, ch, &raw);

                uint32_t v = ((uint32_t)raw) & V_RAW_MASK;
                const int64_t d = (i == 0) ? 0 : (t - prev);
                prev = t;

                uint16_t dd;
                if (d > 65535) {
                    dd = 65535;
                    v |= V_ST_SAT;
                    c->sat++;
                } else {
                    dd = (uint16_t)d;
                }
                if (e != ESP_OK) {
                    v |= V_ST_ERR;
                    c->fail++;
                }
                c->buf[i].d = dd;
                c->buf[i].v = (uint16_t)v;
            }
            c->t_end = esp_timer_get_time();
        }
        adc_oneshot_del_unit(h);
    }

    xTaskNotifyGive(c->waiter);
    vTaskDelete(NULL);
}

static rec_t *s_pool = NULL;

esp_err_t sampler_reserve(void)
{
    if (s_pool == NULL) {
        s_pool = heap_caps_malloc((size_t)SAMPLER_MAX_SAMPLES * sizeof(rec_t), MALLOC_CAP_8BIT);
    }
    return s_pool ? ESP_OK : ESP_ERR_NO_MEM;
}

esp_err_t sampler_run_and_dump(const sampler_cfg_t *cfg, bool radio_on)
{
    if (cfg->adc != 1 && cfg->adc != 2) {
        return ESP_ERR_INVALID_ARG;
    }
    if (cfg->rate_hz < 1 || cfg->rate_hz > 1000 || (1000 % cfg->rate_hz) != 0) {
        return ESP_ERR_INVALID_ARG;
    }
    if (cfg->seconds < 1 || cfg->core < 0 || cfg->core > 1 || cfg->prio < 1 || cfg->prio >= configMAX_PRIORITIES) {
        return ESP_ERR_INVALID_ARG;
    }

    const uint32_t n = (uint32_t)cfg->rate_hz * (uint32_t)cfg->seconds;
    if (s_pool == NULL || n > SAMPLER_MAX_SAMPLES) {
        return ESP_ERR_NO_MEM;
    }
    rec_t *buf = s_pool;   /* reused every run; allocated once at boot, before Wi-Fi fragments the heap */

    ctx_t c = {
        .cfg = cfg, .buf = buf, .n = n, .fail = 0, .sat = 0,
        .t_start = 0, .t_end = 0, .err = ESP_OK,
        .waiter = xTaskGetCurrentTaskHandle(),
    };

    if (xTaskCreatePinnedToCore(sampler_task, "sampler", 4096, &c, cfg->prio, NULL, cfg->core) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }

    /* Wait for completion: run length plus generous slack. */
    const TickType_t wait = pdMS_TO_TICKS((uint32_t)(cfg->seconds + 10) * 1000u);
    if (ulTaskNotifyTake(pdTRUE, wait) == 0) {
        /* Sampler did not finish; do not free its buffer while it may still use it. */
        return ESP_ERR_TIMEOUT;
    }

    if (c.err != ESP_OK) {
        return c.err;
    }

    printf("#BEGIN,label=%s,adc=%d,rate=%d,seconds=%d,core=%d,prio=%d,n=%" PRIu32
           ",radio=%d,t_start_us=%lld,t_end_us=%lld\n",
           cfg->label ? cfg->label : "none", cfg->adc, cfg->rate_hz, cfg->seconds,
           cfg->core, cfg->prio, n, radio_on ? 1 : 0,
           (long long)c.t_start, (long long)c.t_end);
    for (uint32_t i = 0; i < n; i++) {
        const uint16_t v = buf[i].v;
        printf("S,%u,%u,%u\n", (unsigned)buf[i].d, (unsigned)(v & V_RAW_MASK), (unsigned)((v >> 12) & 3u));
    }
    printf("#END,fail=%" PRIu32 ",sat=%" PRIu32 "\n", c.fail, c.sat);

    return ESP_OK;
}

#include "bsp.h"

bool bsp_adc_init(bsp_adc_t *a, adc_unit_t unit, adc_channel_t channel)
{
    const adc_oneshot_unit_init_cfg_t u = { .unit_id = unit };
    const adc_oneshot_chan_cfg_t ch = { .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12 };
    a->channel = channel;
    return adc_oneshot_new_unit(&u, &a->unit) == ESP_OK && adc_oneshot_config_channel(a->unit, channel, &ch) == ESP_OK;
}

int bsp_adc_read(bsp_adc_t *a)
{
    int raw = 0;
    return adc_oneshot_read(a->unit, a->channel, &raw) == ESP_OK ? raw : -1;
}

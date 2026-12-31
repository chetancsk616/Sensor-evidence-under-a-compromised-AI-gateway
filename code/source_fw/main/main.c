/* Board 2 "source node": drives two constant DC levels with the on-chip DACs.
 *   DAC channel 0 = GPIO25  -> wire to board 1 GPIO34 (ADC1, the real experiment)
 *   DAC channel 1 = GPIO26  -> wire to board 1 GPIO25 (ADC2, the positive control)
 *   GND           -> GND    (common ground)
 * Output = value/255 * ~3.3 V; 128 is about 1.65 V. No Wi-Fi, no console input. */
#include <stdio.h>
#include "driver/dac_oneshot.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define DAC_VALUE 128

void app_main(void)
{
    dac_oneshot_handle_t h0, h1;
    dac_oneshot_config_t c0 = {.chan_id = DAC_CHAN_0};   /* GPIO25 */
    dac_oneshot_config_t c1 = {.chan_id = DAC_CHAN_1};   /* GPIO26 */
    ESP_ERROR_CHECK(dac_oneshot_new_channel(&c0, &h0));
    ESP_ERROR_CHECK(dac_oneshot_new_channel(&c1, &h1));
    ESP_ERROR_CHECK(dac_oneshot_output_voltage(h0, DAC_VALUE));
    ESP_ERROR_CHECK(dac_oneshot_output_voltage(h1, DAC_VALUE));
    printf("SOURCE,dac0_gpio25=%d,dac1_gpio26=%d\n", DAC_VALUE, DAC_VALUE);
    for (;;) vTaskDelay(pdMS_TO_TICKS(10000));
}

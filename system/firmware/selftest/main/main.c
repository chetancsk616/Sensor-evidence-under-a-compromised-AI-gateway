/* Module tests on the chip itself. Runs once at boot and prints Unity results.
 * Needs no wiring. The only pin it drives is the actuator pin (GPIO25; GPIO5 on an ESP32-S3), which
 * in the prototype wiring goes to an input on the other board, so it is safe with the wires connected.
 * An ESP32-S3 has no DAC: the converter test is left out there. */
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "soc/soc_caps.h"
#if SOC_DAC_SUPPORTED
#include "driver/dac_oneshot.h"
#endif
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "bsp.h"
#include "keyring.h"
#include "nvs.h"
#include "sensor_node.h"
#include "state.h"
#include "unity.h"

#if CONFIG_IDF_TARGET_ESP32S3
#define PIN GPIO_NUM_5
#else
#define PIN GPIO_NUM_25
#endif
#define SPACE "selftest"

static const char KAT_PRIV[] = "c9afa9d845ba75166b5c215767b1d6934e50c3db36e89b127b8a622b120f6721";
static const char KAT_PUB[] = "0460fed4ba255a9d31c961eb74c6356d68c049b8923b61fa6ce669622e60f29fb6"
                              "7903fe1008b8bc99a41ae9e95628bc64f2f1b20c2d7e9f5177a3c294d4462299";
static const char KAT_SIG[] = "efd48b2aacb6a8fd1140dd9cd45e81d69d2c877b56aaf991c34d0ea84eaf3716"
                              "f7cb1c942d657c41d436c7a1b6e29f65f3e900dbb9aff4064dc4ab2f843acda8";

void setUp(void)
{
}

void tearDown(void)
{
}

/* -- crypto ---------------------------------------------------------------------------------- */
static void test_hmac(void)
{
    TEST_ASSERT_TRUE(suite_selftest());
    uint8_t key[32] = { 1 };
    char tag[65];
    TEST_ASSERT_TRUE(suite_hmac_sign(key, "hello", tag, sizeof(tag)));
    TEST_ASSERT_TRUE(suite_hmac_verify(key, "hello", tag));
    TEST_ASSERT_FALSE(suite_hmac_verify(key, "hellp", tag));
}

static void test_ecdsa_known_answer(void)
{
    uint8_t priv[32], pub[65];
    char tag[129];
    TEST_ASSERT_TRUE(codec_from_hex(KAT_PRIV, priv, 32));
    TEST_ASSERT_TRUE(codec_from_hex(KAT_PUB, pub, 65));
    int64_t t0 = esp_timer_get_time();
    TEST_ASSERT_TRUE(suite_ecdsa_sign(priv, bsp_rng, NULL, "sample", tag, sizeof(tag)));
    const int64_t sign_us = esp_timer_get_time() - t0;
    TEST_ASSERT_EQUAL_STRING(KAT_SIG, tag);
    t0 = esp_timer_get_time();
    TEST_ASSERT_TRUE(suite_ecdsa_verify(pub, "sample", tag));
    printf("COST,ecdsa_sign_us,%" PRId64 "\nCOST,ecdsa_verify_us,%" PRId64 "\n", sign_us, esp_timer_get_time() - t0);
    TEST_ASSERT_FALSE(suite_ecdsa_verify(pub, "sampla", tag));
}

/* -- storage --------------------------------------------------------------------------------- */
static void test_store_round_trip(void)
{
    uint8_t blob[STATE_BLOB_LEN + 1];
    size_t len = 0;
    TEST_ASSERT_TRUE(bsp_store_erase(SPACE));
    TEST_ASSERT_EQUAL(LOAD_EMPTY, bsp_store_load(SPACE, blob, sizeof(blob), &len));
    const state_record_t in = { 77, 88, 50, STATE_PENDING, 0 };
    state_encode(&in, blob);
    TEST_ASSERT_TRUE(bsp_store_save(SPACE, blob, STATE_BLOB_LEN));
    memset(blob, 0, sizeof(blob));
    TEST_ASSERT_EQUAL(LOAD_OK, bsp_store_load(SPACE, blob, sizeof(blob), &len));
    state_record_t out;
    TEST_ASSERT_TRUE(state_decode(blob, len, &out));
    TEST_ASSERT_TRUE(out.cmd_ctr == 77 && out.ev_ctr == 88 && out.phase == STATE_PENDING);
    TEST_ASSERT_TRUE(bsp_store_erase(SPACE));
    TEST_ASSERT_EQUAL(LOAD_EMPTY, bsp_store_load(SPACE, blob, sizeof(blob), &len));
}

static void test_store_oversize_is_an_error(void)
{
    uint8_t big[64] = { 0 }, small[STATE_BLOB_LEN + 1];
    size_t len = 0;
    TEST_ASSERT_TRUE(bsp_store_save(SPACE, big, sizeof(big)));
    TEST_ASSERT_EQUAL(LOAD_ERROR, bsp_store_load(SPACE, small, sizeof(small), &len));
    TEST_ASSERT_TRUE(bsp_store_erase(SPACE));
}

static void test_boot_counter(void)
{
    const uint32_t a = bsp_store_next_boot(SPACE), b = bsp_store_next_boot(SPACE);
    TEST_ASSERT_TRUE(a > 0);
    TEST_ASSERT_EQUAL_UINT32(a + 1, b);
    TEST_ASSERT_TRUE(bsp_store_erase(SPACE));
}

/* -- actuator and observer ------------------------------------------------------------------- */
static volatile int s_ended;

static void ended(void *arg)
{
    (void)arg;
    s_ended++;
}

static void test_pulse_width(void)
{
    TEST_ASSERT_TRUE(bsp_actuator_init(PIN, ended, NULL));
    TEST_ASSERT_EQUAL(ESP_OK, gpio_set_direction(PIN, GPIO_MODE_INPUT_OUTPUT));
    TEST_ASSERT_TRUE(bsp_observer_init(PIN, false));
    static const uint32_t MS[] = { 1, 50, 200 };
    for (int i = 0; i < 3; i++) {
        int rises, level, n;
        int32_t w[BSP_OBS_MAX];
        bsp_observer_take(&rises, &level, w, &n);
        s_ended = 0;
        TEST_ASSERT_TRUE(bsp_actuator_start(MS[i]));
        vTaskDelay(pdMS_TO_TICKS(MS[i] + 20));
        bsp_observer_take(&rises, &level, w, &n);
        TEST_ASSERT_EQUAL(1, rises);
        TEST_ASSERT_EQUAL(1, n);
        TEST_ASSERT_EQUAL(0, level);
        TEST_ASSERT_EQUAL(1, s_ended);
        printf("COST,pulse_%" PRIu32 "ms_us,%" PRId32 "\n", MS[i], w[0]);
        TEST_ASSERT_INT_WITHIN(200, (int32_t)MS[i] * 1000, w[0]);
    }
}

static void test_second_start_while_busy_fails_low(void)
{
    TEST_ASSERT_TRUE(bsp_actuator_start(100));
    TEST_ASSERT_FALSE(bsp_actuator_start(100)); /* timer already armed: the pin is forced low */
    TEST_ASSERT_EQUAL(0, gpio_get_level(PIN));
    vTaskDelay(pdMS_TO_TICKS(150));
}

/* -- analogue and random --------------------------------------------------------------------- */
#if SOC_DAC_SUPPORTED
static void test_adc_follows_dac(void)
{
    /* GPIO25 is both DAC channel 0 and ADC2 channel 8, so no wire is needed. */
    TEST_ASSERT_EQUAL(ESP_OK, gpio_intr_disable(PIN));
    static bsp_adc_t adc;
    TEST_ASSERT_TRUE(bsp_adc_init(&adc, ADC_UNIT_2, ADC_CHANNEL_8));
    dac_oneshot_handle_t dac;
    const dac_oneshot_config_t d = { .chan_id = DAC_CHAN_0 };
    TEST_ASSERT_EQUAL(ESP_OK, dac_oneshot_new_channel(&d, &dac));
    TEST_ASSERT_EQUAL(ESP_OK, dac_oneshot_output_voltage(dac, 60));
    vTaskDelay(2);
    const int low = bsp_adc_read(&adc);
    TEST_ASSERT_EQUAL(ESP_OK, dac_oneshot_output_voltage(dac, 200));
    vTaskDelay(2);
    const int high = bsp_adc_read(&adc);
    printf("COST,adc_at_dac60,%d\nCOST,adc_at_dac200,%d\n", low, high);
    TEST_ASSERT_TRUE(low >= 0 && high >= 0);
    TEST_ASSERT_TRUE(high > low + 1000);
    TEST_ASSERT_EQUAL(ESP_OK, dac_oneshot_del_channel(dac));
    TEST_ASSERT_EQUAL(ESP_OK, adc_oneshot_del_unit(adc.unit));
}
#endif

static void test_random_with_radio(void)
{
    TEST_ASSERT_TRUE(bsp_radio_start());
    static uint8_t block[64][16];
    for (int i = 0; i < 64; i++) {
        TEST_ASSERT_EQUAL(0, bsp_rng(NULL, block[i], 16));
        for (int j = 0; j < i; j++) {
            TEST_ASSERT_FALSE(memcmp(block[i], block[j], 16) == 0);
        }
    }
    int ones = 0;
    for (int i = 0; i < 64; i++) {
        for (int b = 0; b < 128; b++) {
            ones += (block[i][b / 8] >> (b % 8)) & 1;
        }
    }
    TEST_ASSERT_INT_WITHIN(400, 4096, ones); /* a gross-fault check only, not an entropy test */
}

/* -- console parsing ran on chip: core smoke -------------------------------------------------- */
static void test_state_codec_on_chip(void)
{
    const state_record_t in = { UINT64_MAX, 1ull << 40, 200, STATE_DONE, 0 };
    uint8_t b[STATE_BLOB_LEN];
    state_record_t out;
    state_encode(&in, b);
    TEST_ASSERT_TRUE(state_decode(b, sizeof(b), &out));
    TEST_ASSERT_TRUE(out.cmd_ctr == UINT64_MAX && out.ev_ctr == (1ull << 40));
    b[5] ^= 1;
    TEST_ASSERT_FALSE(state_decode(b, sizeof(b), &out));
}

void app_main(void)
{
    bsp_console_init();
    vTaskDelay(pdMS_TO_TICKS(200));
    const bool stored = bsp_store_init();
    puts("BOOT,selftest");
    UNITY_BEGIN();
    TEST_ASSERT_MESSAGE(stored, "NVS did not initialise");
    RUN_TEST(test_hmac);
    RUN_TEST(test_ecdsa_known_answer);
    RUN_TEST(test_state_codec_on_chip);
    RUN_TEST(test_store_round_trip);
    RUN_TEST(test_store_oversize_is_an_error);
    RUN_TEST(test_boot_counter);
    RUN_TEST(test_pulse_width);
    RUN_TEST(test_second_start_while_busy_fails_low);
#if SOC_DAC_SUPPORTED
    RUN_TEST(test_adc_follows_dac); /* before the radio starts: ADC2 is unavailable afterwards */
#endif
    RUN_TEST(test_random_with_radio);
    UNITY_END();
    puts("SELFTEST,done");
}

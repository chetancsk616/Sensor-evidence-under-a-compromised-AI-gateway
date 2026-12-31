idf_component_register(
    SRCS "main.c" "sampler.c" "net.c" "bench.c"
    INCLUDE_DIRS "."
    REQUIRES esp_adc esp_wifi esp_netif esp_event nvs_flash console
             esp_timer esp_hw_support bootloader_support mbedtls
             driver esp_system esp_common lwip
)

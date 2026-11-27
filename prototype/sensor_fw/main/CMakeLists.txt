idf_component_register(SRCS "main.c" INCLUDE_DIRS "." "../../common"
    REQUIRES driver esp_adc nvs_flash esp_timer esp_hw_support mbedtls esp_system freertos)

idf_component_register(
    SRCS "src/console.c" "src/store.c" "src/actuator.c" "src/observer.c" "src/adc.c" "src/radio.c" "src/reset.c"
    INCLUDE_DIRS "include"
    REQUIRES core driver esp_adc esp_wifi esp_event nvs_flash esp_timer esp_hw_support esp_rom)

#include "bsp.h"
#include "nvs.h"
#include "nvs_flash.h"

#define KEY "state"

static bool s_ready;

bool bsp_store_init(void)
{
    s_ready = nvs_flash_init() == ESP_OK; /* no erase on failure: that would forget used counters */
    return s_ready;
}

auth_load_t bsp_store_load(const char *space, uint8_t *blob, size_t cap, size_t *len)
{
    nvs_handle_t h;
    if (!s_ready || nvs_open(space, NVS_READWRITE, &h) != ESP_OK) {
        return LOAD_ERROR;
    }
    size_t n = cap;
    const esp_err_t r = nvs_get_blob(h, KEY, blob, &n);
    nvs_close(h);
    if (r == ESP_ERR_NVS_NOT_FOUND) {
        return LOAD_EMPTY;
    }
    if (r != ESP_OK) {
        return LOAD_ERROR;
    }
    *len = n;
    return LOAD_OK;
}

bool bsp_store_save(const char *space, const uint8_t *blob, size_t len)
{
    nvs_handle_t h;
    if (!s_ready || nvs_open(space, NVS_READWRITE, &h) != ESP_OK) {
        return false;
    }
    const bool ok = nvs_set_blob(h, KEY, blob, len) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
}

bool bsp_store_erase(const char *space)
{
    nvs_handle_t h;
    if (!s_ready || nvs_open(space, NVS_READWRITE, &h) != ESP_OK) {
        return false;
    }
    const bool ok = nvs_erase_all(h) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
}

uint32_t bsp_store_next_boot(const char *space)
{
    nvs_handle_t h;
    if (!s_ready || nvs_open(space, NVS_READWRITE, &h) != ESP_OK) {
        return 0;
    }
    uint32_t boot = 0;
    const esp_err_t r = nvs_get_u32(h, "boot", &boot);
    bool ok = (r == ESP_OK || r == ESP_ERR_NVS_NOT_FOUND) && boot < UINT32_MAX;
    boot++;
    ok = ok && nvs_set_u32(h, "boot", boot) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok ? boot : 0;
}

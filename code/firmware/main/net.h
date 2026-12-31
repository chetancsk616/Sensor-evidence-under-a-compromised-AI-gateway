#pragma once
#include <stdbool.h>
#include "esp_err.h"

/* Start Wi-Fi in station mode, connect, disable modem power save, and start
 * the UDP echo (port 5001) and TCP sink (port 5002) load targets.
 * Credentials are passed at run time and are never stored in flash. */
esp_err_t net_wifi_on(const char *ssid, const char *pass, int timeout_ms);

/* Stop the radio entirely. */
void net_wifi_off(void);

bool net_radio_on(void);

/* Prints "NET,..." status lines (ip, rssi). */
void net_print_status(void);

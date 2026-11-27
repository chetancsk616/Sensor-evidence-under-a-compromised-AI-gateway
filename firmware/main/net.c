#include "net.h"

#include <stdio.h>
#include <string.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/event_groups.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "nvs_flash.h"
#include "lwip/sockets.h"

#define UDP_PORT 5001
#define TCP_PORT 5002

#define EV_GOT_IP  BIT0
#define EV_FAILED  BIT1

static EventGroupHandle_t s_eg;
static bool s_inited;
static bool s_servers;
static volatile bool s_radio_on;
static int s_retry;
static esp_netif_t *s_netif;

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg;
    (void)data;
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        if (s_radio_on && s_retry < 5) {
            s_retry++;
            esp_wifi_connect();
        } else {
            xEventGroupSetBits(s_eg, EV_FAILED);
        }
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        s_retry = 0;
        xEventGroupSetBits(s_eg, EV_GOT_IP);
    }
}

static void udp_task(void *arg)
{
    (void)arg;
    int s = socket(AF_INET, SOCK_DGRAM, IPPROTO_IP);
    struct sockaddr_in addr = {
        .sin_family = AF_INET,
        .sin_port = htons(UDP_PORT),
        .sin_addr.s_addr = htonl(INADDR_ANY),
    };
    bind(s, (struct sockaddr *)&addr, sizeof(addr));
    static char buf[512];
    for (;;) {
        struct sockaddr_in from;
        socklen_t fl = sizeof(from);
        int n = recvfrom(s, buf, sizeof(buf), 0, (struct sockaddr *)&from, &fl);
        if (n < 0) {
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }
        sendto(s, buf, n, 0, (struct sockaddr *)&from, fl);   /* echo: exercises RX and TX */
    }
}

static void tcp_task(void *arg)
{
    (void)arg;
    int ls = socket(AF_INET, SOCK_STREAM, IPPROTO_IP);
    struct sockaddr_in addr = {
        .sin_family = AF_INET,
        .sin_port = htons(TCP_PORT),
        .sin_addr.s_addr = htonl(INADDR_ANY),
    };
    bind(ls, (struct sockaddr *)&addr, sizeof(addr));
    listen(ls, 1);
    static char buf[1024];
    for (;;) {
        int c = accept(ls, NULL, NULL);
        if (c < 0) {
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }
        while (recv(c, buf, sizeof(buf), 0) > 0) {
            /* sink: discard */
        }
        close(c);
    }
}

esp_err_t net_wifi_on(const char *ssid, const char *pass, int timeout_ms)
{
    if (!s_inited) {
        esp_err_t r = nvs_flash_init();
        if (r == ESP_ERR_NVS_NO_FREE_PAGES || r == ESP_ERR_NVS_NEW_VERSION_FOUND) {
            nvs_flash_erase();
            r = nvs_flash_init();
        }
        if (r != ESP_OK) {
            return r;
        }
        s_eg = xEventGroupCreate();
        esp_netif_init();
        esp_event_loop_create_default();
        s_netif = esp_netif_create_default_wifi_sta();
        wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
        r = esp_wifi_init(&cfg);
        if (r != ESP_OK) {
            return r;
        }
        esp_wifi_set_storage(WIFI_STORAGE_RAM);
        esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, NULL);
        esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_event, NULL);
        s_inited = true;
    }

    if (s_radio_on) {
        net_wifi_off();
    }

    wifi_config_t wc;
    memset(&wc, 0, sizeof(wc));
    strncpy((char *)wc.sta.ssid, ssid, sizeof(wc.sta.ssid) - 1);
    strncpy((char *)wc.sta.password, pass, sizeof(wc.sta.password) - 1);
    wc.sta.threshold.authmode = pass[0] ? WIFI_AUTH_WPA2_PSK : WIFI_AUTH_OPEN;

    esp_wifi_set_mode(WIFI_MODE_STA);
    esp_wifi_set_config(WIFI_IF_STA, &wc);
    xEventGroupClearBits(s_eg, EV_GOT_IP | EV_FAILED);
    s_retry = 0;
    s_radio_on = true;

    esp_err_t r = esp_wifi_start();
    if (r != ESP_OK) {
        s_radio_on = false;
        return r;
    }
    esp_wifi_set_ps(WIFI_PS_NONE);   /* no modem sleep: keeps radio behaviour constant across runs */

    EventBits_t bits = xEventGroupWaitBits(s_eg, EV_GOT_IP | EV_FAILED, pdFALSE, pdFALSE,
                                           pdMS_TO_TICKS(timeout_ms));
    if (!(bits & EV_GOT_IP)) {
        net_wifi_off();
        return ESP_ERR_TIMEOUT;
    }

    if (!s_servers) {
        xTaskCreate(udp_task, "udp_echo", 4096, NULL, 5, NULL);
        xTaskCreate(tcp_task, "tcp_sink", 4096, NULL, 5, NULL);
        s_servers = true;
    }
    return ESP_OK;
}

void net_wifi_off(void)
{
    s_radio_on = false;
    if (s_inited) {
        esp_wifi_stop();
    }
}

bool net_radio_on(void)
{
    return s_radio_on;
}

void net_print_status(void)
{
    printf("NET,radio_on,%d\n", s_radio_on ? 1 : 0);
    if (!s_radio_on || s_netif == NULL) {
        return;
    }
    esp_netif_ip_info_t ip;
    if (esp_netif_get_ip_info(s_netif, &ip) == ESP_OK) {
        printf("NET,ip," IPSTR "\n", IP2STR(&ip.ip));
    }
    wifi_ap_record_t ap;
    if (esp_wifi_sta_get_ap_info(&ap) == ESP_OK) {
        printf("NET,rssi,%d\nNET,channel,%d\n", ap.rssi, ap.primary);
    }
}

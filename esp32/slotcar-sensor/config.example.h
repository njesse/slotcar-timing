#pragma once

/* Diese Datei nach config.h kopieren und lokal anpassen. */

/* ----------- WLAN ----------- */
const char* WIFI_SSID = "DEIN_WLAN_NAME";
const char* WIFI_PASS = "DEIN_WLAN_PASSWORT";

/* ----------- MQTT ----------- */
const char* MQTT_HOST = "192.168.2.186";
const int MQTT_PORT = 1883;
const char* MQTT_TOPIC = "slotcar/sensor";

/* ----------- Geraeteparameter ----------- */
const char* DEVICE_ID = "esp32_slotcar_01";
const int BAHN = 1;

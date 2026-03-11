#include <WiFi.h>
#include <PubSubClient.h>

#include "config.h"

/* ----------- Sensoren ----------- */
/* Andere Leiste des ESP32, gut erreichbar */
const int SENSOR_PINS[] = {16, 17, 18, 15};
const int SENSOR_COUNT = sizeof(SENSOR_PINS) / sizeof(SENSOR_PINS[0]);

/* ----------- Zeitverwaltung ----------- */
unsigned long last_event_time = 0;
int last_sensor_states[SENSOR_COUNT];
unsigned long last_trigger_times[SENSOR_COUNT];

/* einfache Sperrzeit gegen Mehrfachtrigger */
const unsigned long DEBOUNCE_MS = 150;

/* ----------- Netzwerkobjekte ----------- */
WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

/* ----------- WLAN verbinden ----------- */
void connectWiFi() {
  Serial.println();
  Serial.println("=== WLAN verbinden ===");
  Serial.print("SSID: ");
  Serial.println(WIFI_SSID);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WLAN verbunden");
  Serial.print("IP: ");
  Serial.println(WiFi.localIP());
  Serial.print("RSSI: ");
  Serial.println(WiFi.RSSI());
}

/* ----------- MQTT verbinden ----------- */
void connectMQTT() {
  Serial.println();
  Serial.println("=== MQTT verbinden ===");
  Serial.print("Broker: ");
  Serial.print(MQTT_HOST);
  Serial.print(":");
  Serial.println(MQTT_PORT);

  while (!mqttClient.connected()) {
    Serial.print("MQTT Verbindungsversuch ... ");

    if (mqttClient.connect(DEVICE_ID)) {
      Serial.println("OK");
    } else {
      Serial.print("Fehler, rc=");
      Serial.print(mqttClient.state());
      Serial.println(" -> neuer Versuch in 2 Sekunden");
      delay(2000);
    }
  }
}

/* ----------- Nachricht senden ----------- */
void sendEvent(int sensorNumber, unsigned long delta) {
  String payload = "{";
  payload += "\"device\":\"" + String(DEVICE_ID) + "\",";
  payload += "\"bahn\":" + String(BAHN) + ",";
  payload += "\"sensor\":" + String(sensorNumber) + ",";
  payload += "\"delta_ms\":" + String(delta);
  payload += "}";

  Serial.println("MQTT Payload:");
  Serial.println(payload);

  bool ok = mqttClient.publish(MQTT_TOPIC, payload.c_str());

  Serial.print("Publish ");
  Serial.print(MQTT_TOPIC);
  Serial.print(": ");
  Serial.println(ok ? "OK" : "FEHLER");
}

/* ----------- Setup ----------- */
void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("====================================");
  Serial.println("ESP32 Slotcar Sensor Debug Start");
  Serial.println("====================================");
  Serial.print("Device: ");
  Serial.println(DEVICE_ID);
  Serial.print("Bahn: ");
  Serial.println(BAHN);

  for (int i = 0; i < SENSOR_COUNT; i++) {
    pinMode(SENSOR_PINS[i], INPUT);
    last_sensor_states[i] = digitalRead(SENSOR_PINS[i]);
    last_trigger_times[i] = 0;

    Serial.print("Sensor ");
    Serial.print(i + 1);
    Serial.print(" an GPIO ");
    Serial.print(SENSOR_PINS[i]);
    Serial.print(" initial: ");
    Serial.println(last_sensor_states[i] == LOW ? "LOW (aktiv)" : "HIGH (inaktiv)");
  }

  connectWiFi();
  mqttClient.setServer(MQTT_HOST, MQTT_PORT);
  connectMQTT();

  Serial.println("Setup abgeschlossen");
  Serial.println();
}

/* ----------- Loop ----------- */
void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WLAN getrennt -> Neuverbindung");
    connectWiFi();
  }

  if (!mqttClient.connected()) {
    Serial.println("MQTT getrennt -> Neuverbindung");
    connectMQTT();
  }

  mqttClient.loop();

  unsigned long now = millis();

  for (int i = 0; i < SENSOR_COUNT; i++) {
    int currentState = digitalRead(SENSOR_PINS[i]);

    /* Nur Flanke HIGH -> LOW auswerten */
    if (last_sensor_states[i] == HIGH && currentState == LOW) {
      if (now - last_trigger_times[i] >= DEBOUNCE_MS) {
        unsigned long delta = 0;

        if (last_event_time != 0) {
          delta = now - last_event_time;
        }

        Serial.println();
        Serial.println("----- SENSOR EVENT -----");
        Serial.print("Sensor: ");
        Serial.println(i + 1);
        Serial.print("GPIO: ");
        Serial.println(SENSOR_PINS[i]);
        Serial.print("Millis jetzt: ");
        Serial.println(now);
        Serial.print("Delta seit letztem Event: ");
        Serial.println(delta);

        sendEvent(i + 1, delta);

        last_event_time = now;
        last_trigger_times[i] = now;
      } else {
        Serial.print("Sensor ");
        Serial.print(i + 1);
        Serial.println(": innerhalb Sperrzeit ignoriert");
      }
    }

    last_sensor_states[i] = currentState;
  }

  delay(5);
}

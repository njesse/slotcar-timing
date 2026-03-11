# Slotcar-Zeitmessung (V1)

Einfache Zeitmessung fuer eine Slotcar-/Carrera-Bahn mit MQTT-Sensoren (ESP32), FastAPI-Backend und kleiner Weboberflaeche.

## Voraussetzungen

- Python 3.10 oder neuer
- Lokaler MQTT-Broker im Heimnetz, z. B. Mosquitto

## Installation

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Konfiguration

Standardwerte fuer das Backend, die ueber Umgebungsvariablen ueberschrieben werden koennen:

- `MQTT_HOST` (Standard: `192.168.2.186`)
- `MQTT_PORT` (Standard: `1883`)
- `MQTT_TOPIC` (Standard: `slotcar/sensor`)

Optional kannst du eine `.env` im Projektverzeichnis anlegen.

## Start

```bash
uvicorn app.main:app --reload
```

Danach ist die Weboberflaeche typischerweise unter `http://localhost:8080/` erreichbar.

## MQTT-Eventformat

Die Sensor-Events sollen als JSON gesendet werden, zum Beispiel:

```json
{
  "device": "esp32_slotcar_01",
  "bahn": 1,
  "sensor": 2,
  "delta_ms": 842
}
```

Diese Events werden vom Backend empfangen und fuer die Zeitmessung verwendet.

## ESP32 / Arduino-Sketch

Der ESP32-Sketch liegt unter `esp32/slotcar-sensor/ESP32_SlotCar.ino`.

Vor dem Flashen:

1. `esp32/slotcar-sensor/config.example.h` nach `esp32/slotcar-sensor/config.h` kopieren
2. WLAN, MQTT-Broker, `DEVICE_ID` und `BAHN` in `config.h` anpassen

`config.h` ist in `.gitignore` eingetragen, damit keine lokalen Zugangsdaten in GitHub landen.

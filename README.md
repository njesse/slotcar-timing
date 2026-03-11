# Slotcar-Zeitmessung (V1)

Einfache Zeitmessung für eine Slotcar-/Carrera-Bahn mit MQTT-Sensoren (ESP32), FastAPI-Backend und kleiner Weboberfläche.

## Voraussetzungen

- Python 3.10 oder neuer
- Lokaler MQTT-Broker (z.B. Mosquitto) im Heimnetz

## Installation

```bash
python -m venv venv
venv\Scripts\activate  # unter Windows
pip install -r requirements.txt
```

## Konfiguration

Standardwerte (können über Umgebungsvariablen überschrieben werden):

- `MQTT_HOST` (Standard: `192.168.2.186`)
- `MQTT_PORT` (Standard: `1883`)
- `MQTT_TOPIC` (Standard: `slotcar/sensor`)

Optional kannst du eine `.env` im Projektverzeichnis anlegen.

## Start

```bash
uvicorn app.main:app --reload
```

Danach ist die Weboberfläche typischerweise unter `http://localhost:8080/` erreichbar.

## MQTT-Eventformat

Die Sensor-Events sollen als JSON gesendet werden, z.B.:

```json
{
  "device": "esp32_slotcar_01",
  "bahn": 1,
  "sensor": 2,
  "delta_ms": 842
}
```

Diese Events werden vom Backend empfangen und für die Zeitmessung verwendet.


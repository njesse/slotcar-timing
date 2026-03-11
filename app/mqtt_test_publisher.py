import json
import time

import paho.mqtt.publish as publish


def main() -> None:
    topic = "slotcar/sensor"
    host = "192.168.2.186"

    sensor_sequence = [1, 2, 3, 1, 2, 3, 1]

    while True:
        for sensor_id in sensor_sequence:
            payload = {
                "device": "esp32_slotcar_01",
                "bahn": 1,
                "sensor": sensor_id,
                "delta_ms": 800,
            }
            print(f"Publish {payload}")
            publish.single(topic, json.dumps(payload), hostname=host)
            time.sleep(0.8)


if __name__ == "__main__":
    main()


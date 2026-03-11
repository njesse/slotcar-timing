from __future__ import annotations

import json
import os
import threading
import time
from typing import Optional

import paho.mqtt.client as mqtt

from app.core.session_manager import SessionManager
from app.models import SensorEvent


class MqttClientWrapper:
    """
    Einfache MQTT-Hülle, die im Hintergrundthread läuft und SensorEvents
    an den SessionManager weitergibt.
    """

    def __init__(self, session_manager: SessionManager) -> None:
        self._session_manager = session_manager
        self._client: Optional[mqtt.Client] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False

    def start(self) -> None:
        if self._running:
            return

        host = os.getenv("MQTT_HOST", "192.168.2.186")
        port = int(os.getenv("MQTT_PORT", "1883"))
        topic = os.getenv("MQTT_TOPIC", "slotcar/sensor")

        self._client = mqtt.Client()
        self._client.on_connect = self._on_connect  # type: ignore[assignment]
        self._client.on_message = self._on_message  # type: ignore[assignment]

        def _run() -> None:
            try:
                assert self._client is not None
                self._client.connect(host, port, keepalive=60)
                self._client.subscribe(topic)
                self._running = True
                self._client.loop_forever()
            except Exception as exc:  # pragma: no cover - reine Laufzeitdiagnose
                print(f"[MQTT] Fehler im Client-Thread: {exc}")
            finally:
                self._running = False

        self._thread = threading.Thread(target=_run, name="mqtt-slotcar", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._client is not None:
            try:
                self._client.disconnect()
            except Exception:
                pass
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    # ---------------------------------
    # Callbacks
    # ---------------------------------

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata,
        flags,
        rc,
    ) -> None:
        if rc == 0:
            print("[MQTT] Verbunden")
        else:
            print(f"[MQTT] Verbindungsfehler, rc={rc}")

    def _on_message(
        self,
        client: mqtt.Client,
        userdata,
        msg: mqtt.MQTTMessage,
    ) -> None:
        try:
            payload = msg.payload.decode("utf-8")
            data = json.loads(payload)
            event = SensorEvent(
                device=str(data.get("device", "")),
                bahn=int(data.get("bahn", 1)),
                sensor=int(data.get("sensor")),
                delta_ms=int(data.get("delta_ms", 0)),
                timestamp_ms=int(time.time() * 1000),
            )
            self._session_manager.handle_event(event)
        except Exception as exc:  # pragma: no cover - reine Laufzeitdiagnose
            print(f"[MQTT] Fehler beim Verarbeiten einer Nachricht: {exc}")


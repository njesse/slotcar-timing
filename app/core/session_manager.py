from __future__ import annotations

import threading
import time
from typing import List, Optional

from app.models import Lap, SensorEvent, SessionSnapshot, SessionStatus


# Default fuer automatische Unterbrechungserkennung.
DEFAULT_INTERRUPTION_TIMEOUT_MS = 3000
MIN_LAP_DURATION_MS = 1000  # zu kurze Runden ignorieren (Fehlmessungen)
INTERRUPTION_LABEL_PAUSE = "pause"
INTERRUPTION_LABEL_TECHNICAL_DEFECT = "technical_defect"
INTERRUPTION_LABEL_ACCIDENT = "accident"


class SessionManager:
    """
    Verwaltet den aktuellen Session-Zustand im Speicher.
    Thread-sicher, damit sowohl MQTT-Thread als auch FastAPI-Worker darauf zugreifen koennen.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.status: SessionStatus = SessionStatus.IDLE
        self.laps: List[Lap] = []
        self._next_lap_number: int = 1
        self.current_lap_start_ms: Optional[int] = None
        self.current_lap_interrupted: bool = False
        self.current_lap_interruption_label: Optional[str] = None
        self.start_sensor_id: Optional[int] = None
        self.last_sensor_id: Optional[int] = None
        self.last_event_at_ms: Optional[int] = None
        self.interruption_timeout_ms: int = DEFAULT_INTERRUPTION_TIMEOUT_MS
        # Initialisierungsphase, bis ein Startsensor gesetzt wurde
        self.initialization_mode: bool = True
        self.seen_sensors: List[int] = []

    # ----------------------------
    # Oeffentliche Schnittstellen
    # ----------------------------

    def handle_event(self, event: SensorEvent) -> None:
        """
        Wird von der MQTT-Schicht aufgerufen, wenn ein neues Sensor-Event eintrifft.
        """
        now_ms = event.timestamp_ms
        with self._lock:
            self.last_sensor_id = event.sensor
            self.last_event_at_ms = now_ms
            if event.sensor not in self.seen_sensors:
                self.seen_sensors.append(event.sensor)

            # Der erste erkannte Sensor wird automatisch als Startsensor genutzt.
            if self.start_sensor_id is None:
                self.start_sensor_id = event.sensor
                self.initialization_mode = False

            if self.status == SessionStatus.IDLE:
                # Erste Aktivitaet startet automatisch eine Session + Runde.
                self.status = SessionStatus.RUNNING
                self.current_lap_start_ms = now_ms
                self.current_lap_interrupted = False
                self.current_lap_interruption_label = None

            if self.status == SessionStatus.INTERRUPTED:
                # Weiterfahren nach Unterbrechung.
                self.status = SessionStatus.RUNNING

            # Start-/Zielsensor-Logik.
            if self.start_sensor_id is not None and event.sensor == self.start_sensor_id:
                if self.current_lap_start_ms is not None:
                    duration_ms = max(0, now_ms - self.current_lap_start_ms)
                    if duration_ms >= MIN_LAP_DURATION_MS:
                        interruption_note = None
                        if self.current_lap_interrupted:
                            if self.current_lap_interruption_label == INTERRUPTION_LABEL_PAUSE:
                                interruption_note = "Pause"
                            elif (
                                self.current_lap_interruption_label
                                == INTERRUPTION_LABEL_TECHNICAL_DEFECT
                            ):
                                interruption_note = "Technischer Defekt"
                            else:
                                interruption_note = "Unfall"

                        lap = Lap(
                            number=self._next_lap_number,
                            durationMs=duration_ms,
                            interrupted=self.current_lap_interrupted,
                            notes=interruption_note,
                        )
                        self._next_lap_number += 1
                        self._mark_best_flag_for_new_lap(lap)
                        self.laps.append(lap)

                    # Neue Runde starten (auch wenn zu kurz/ignoriert).
                    self.current_lap_start_ms = now_ms
                    self.current_lap_interrupted = False
                    self.current_lap_interruption_label = None

    def set_start_sensor(self, sensor_id: int) -> None:
        with self._lock:
            self.start_sensor_id = sensor_id
            # Sobald ein Startsensor gesetzt ist, verlassen wir den Initialisierungsmodus.
            self.initialization_mode = False

    def set_interruption_timeout_ms(self, interruption_timeout_ms: int) -> None:
        with self._lock:
            self.interruption_timeout_ms = max(500, interruption_timeout_ms)

    def set_current_lap_interruption_label(self, label: str) -> bool:
        with self._lock:
            if label not in (
                INTERRUPTION_LABEL_PAUSE,
                INTERRUPTION_LABEL_TECHNICAL_DEFECT,
                INTERRUPTION_LABEL_ACCIDENT,
            ):
                return False
            # Nur die aktuell laufende, bereits als unterbrochen markierte Runde darf klassifiziert werden.
            if not self.current_lap_interrupted:
                return False
            self.current_lap_interruption_label = label
            return True

    def trigger_interruption(self) -> bool:
        with self._lock:
            return self._mark_interrupted_unlocked()

    def reset_session(self) -> None:
        with self._lock:
            self.status = SessionStatus.IDLE
            self.laps = []
            self._next_lap_number = 1
            self.current_lap_start_ms = None
            self.current_lap_interrupted = False
            self.current_lap_interruption_label = None
            self.last_sensor_id = None
            self.last_event_at_ms = None
            self.start_sensor_id = None
            self.initialization_mode = True
            self.seen_sensors = []

    def tick_interruption_check(self) -> None:
        """
        Wird periodisch aufgerufen, um einen Wechsel in den interrupted-Zustand zu erkennen.
        """
        now_ms = int(time.time() * 1000)
        with self._lock:
            if self.status == SessionStatus.RUNNING and self.last_event_at_ms is not None:
                diff_ms = now_ms - self.last_event_at_ms
                if diff_ms > self.interruption_timeout_ms:
                    self._mark_interrupted_unlocked()

    def get_snapshot(self) -> SessionSnapshot:
        with self._lock:
            now_ms = int(time.time() * 1000)
            current_lap_time_ms: Optional[int] = None
            if self.current_lap_start_ms is not None and self.status in (
                SessionStatus.RUNNING,
                SessionStatus.INTERRUPTED,
            ):
                current_lap_time_ms = max(0, now_ms - self.current_lap_start_ms)

            laps_for_snapshot = self._get_laps_for_snapshot_unlocked()
            last_lap = self.laps[-1] if self.laps else None
            best_lap = self._get_best_lap_unlocked()

            return SessionSnapshot(
                status=self.status,
                laps=laps_for_snapshot,
                currentLapTimeMs=current_lap_time_ms,
                currentLapInterrupted=self.current_lap_interrupted,
                currentLapInterruptionLabel=self.current_lap_interruption_label,
                interruptionTimeoutMs=self.interruption_timeout_ms,
                initializationMode=self.initialization_mode,
                seenSensors=list(self.seen_sensors),
                startSensorId=self.start_sensor_id,
                lastSensorId=self.last_sensor_id,
                lastEventAtMs=self.last_event_at_ms,
                currentLapStartMs=self.current_lap_start_ms,
                lastLap=last_lap,
                bestLap=best_lap,
            )

    # ----------------------------
    # Interne Hilfsmethoden
    # ----------------------------

    def _get_best_lap_unlocked(self) -> Optional[Lap]:
        if not self.laps:
            return None
        best = min(self.laps, key=lambda lap: lap.durationMs)
        data = best.dict()
        data["isBest"] = True
        return Lap(**data)

    def _get_laps_for_snapshot_unlocked(self) -> List[Lap]:
        if not self.laps:
            return []

        recent_laps = self.laps[-10:]
        best_lap = min(self.laps, key=lambda lap: lap.durationMs)

        if any(lap.number == best_lap.number for lap in recent_laps):
            return list(recent_laps)

        laps_to_show = list(recent_laps)
        laps_to_show.append(best_lap)
        laps_to_show.sort(key=lambda lap: lap.number)
        return laps_to_show

    def _mark_best_flag_for_new_lap(self, new_lap: Lap) -> None:
        """
        Sorgt dafuer, dass genau eine Runde als "beste" markiert ist.
        Bei neuer Bestzeit wird die bisherige Markierung entfernt.
        """
        if not self.laps:
            new_lap.isBest = True
            return

        current_best = min(self.laps, key=lambda lap: lap.durationMs)
        for lap in self.laps:
            lap.isBest = False

        if new_lap.durationMs < current_best.durationMs:
            new_lap.isBest = True
        else:
            current_best.isBest = True

    def _mark_interrupted_unlocked(self) -> bool:
        if self.status not in (SessionStatus.RUNNING, SessionStatus.INTERRUPTED):
            return False
        self.status = SessionStatus.INTERRUPTED
        self.current_lap_interrupted = True
        # Ohne explizite Auswahl wird beim Weiterfahren von einem Unfall ausgegangen.
        self.current_lap_interruption_label = None
        return True

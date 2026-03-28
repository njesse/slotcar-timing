from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class SessionStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    INTERRUPTED = "interrupted"


class SensorEvent(BaseModel):
    device: str
    bahn: int
    sensor: int
    delta_ms: int
    timestamp_ms: int = Field(
        ..., description="Serverzeitpunkt des Eintreffens in Millisekunden"
    )


class Lap(BaseModel):
    number: int
    durationMs: int
    interrupted: bool = False
    notes: Optional[str] = None
    isBest: bool = False


class SessionSnapshot(BaseModel):
    status: SessionStatus
    laps: List[Lap]
    currentLapTimeMs: Optional[int]
    currentLapInterrupted: bool
    currentLapInterruptionLabel: Optional[str]
    interruptionTimeoutMs: int
    initializationMode: bool
    seenSensors: List[int]
    startSensorId: Optional[int]
    lastSensorId: Optional[int]
    lastEventAtMs: Optional[int]
    currentLapStartMs: Optional[int]
    lastLap: Optional[Lap]
    bestLap: Optional[Lap]


class StartSensorUpdate(BaseModel):
    sensorId: int


class InterruptionTimeoutUpdate(BaseModel):
    interruptionTimeoutMs: int = Field(..., ge=500, le=600000)


class InterruptionLabelUpdate(BaseModel):
    label: str

from __future__ import annotations

import asyncio
import contextlib
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.core.mqtt_client import MqttClientWrapper
from app.core.session_manager import SessionManager
from app.models import (
    InterruptionLabelUpdate,
    InterruptionTimeoutUpdate,
    SessionSnapshot,
    StartSensorUpdate,
)


app = FastAPI(title="Slotcar Zeitmessung")

session_manager = SessionManager()
mqtt_wrapper = MqttClientWrapper(session_manager=session_manager)


@app.on_event("startup")
async def on_startup() -> None:
    mqtt_wrapper.start()
    app.state.interruption_task = asyncio.create_task(_interruption_worker())


@app.on_event("shutdown")
async def on_shutdown() -> None:
    mqtt_wrapper.stop()
    task = getattr(app.state, "interruption_task", None)
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


async def _interruption_worker() -> None:
    while True:
        await asyncio.sleep(0.5)
        session_manager.tick_interruption_check()


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    """
    Liefert die einfache Weboberfläche.
    """
    index_path = Path("app/static/index.html")
    content = index_path.read_text(encoding="utf-8")
    return HTMLResponse(content=content)


@app.get("/api/session", response_model=SessionSnapshot)
async def get_session() -> SessionSnapshot:
    return session_manager.get_snapshot()


@app.post("/api/start-sensor")
async def set_start_sensor(update: StartSensorUpdate) -> dict:
    session_manager.set_start_sensor(update.sensorId)
    return {"ok": True}


@app.post("/api/interruption-timeout")
async def set_interruption_timeout(update: InterruptionTimeoutUpdate) -> dict:
    session_manager.set_interruption_timeout_ms(update.interruptionTimeoutMs)
    return {"ok": True}


@app.post("/api/reset")
async def reset_session() -> dict:
    session_manager.reset_session()
    return {"ok": True}


@app.post("/api/interruption-label")
async def set_interruption_label(update: InterruptionLabelUpdate) -> dict:
    ok = session_manager.set_current_lap_interruption_label(update.label)
    return {"ok": ok}


@app.post("/api/interrupt")
async def trigger_interruption() -> dict:
    ok = session_manager.trigger_interruption()
    return {"ok": ok}


@app.get("/api/stream")
async def stream() -> StreamingResponse:
    async def event_generator():
        while True:
            snapshot = session_manager.get_snapshot()
            data = snapshot.json()
            yield f"data: {data}\n\n"
            await asyncio.sleep(0.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


app.mount("/static", StaticFiles(directory="app/static"), name="static")

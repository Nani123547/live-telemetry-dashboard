"""Run with: python -m uvicorn app.main:app --port 7860."""

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.stream import TelemetrySession

app = FastAPI(title="Live Telemetry Dashboard", version="1.0.0")
logger = logging.getLogger("telemetry")


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["start", "stop", "configure"]
    device_count: int | None = Field(default=None, ge=1, le=1000, strict=True)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "data": "fully synthetic"}


@app.websocket("/ws")
async def telemetry(websocket: WebSocket) -> None:
    await websocket.accept()
    session = TelemetrySession()
    loop = asyncio.get_running_loop()
    next_tick = loop.time()
    try:
        while True:
            if loop.time() >= next_tick:
                await websocket.send_json(session.tick(time.time()))
                next_tick = loop.time() + 1.0
            try:
                payload = await asyncio.wait_for(
                    websocket.receive_json(), timeout=max(0.01, next_tick - loop.time())
                )
            except TimeoutError:
                continue
            try:
                control = Control.model_validate(payload)
                if control.action == "configure":
                    if control.device_count is None:
                        raise ValueError("device_count is required for configure.")
                    session.configure(control.device_count)
                else:
                    session.running = control.action == "start"
                await websocket.send_json(
                    {
                        "type": "control",
                        "action": control.action,
                        "running": session.running,
                        "configured": session.simulator.device_count,
                    }
                )
            except (ValidationError, ValueError):
                await websocket.send_json(
                    {"type": "error", "message": "Use start, stop, or configure with 1–1000 devices."}
                )
    except (json.JSONDecodeError, UnicodeDecodeError, KeyError):
        await websocket.close(code=1003, reason="Expected a JSON control message.")
    except WebSocketDisconnect:
        pass
    except RuntimeError:
        logger.exception("WebSocket transport closed unexpectedly")


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "web", html=True), name="web")

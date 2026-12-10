"""
FastAPI Control & Observability Server for the ESP32 Digital Twin (`simulator/app.py`)
======================================================================================
Default port: `8002` (`SIMULATOR_PORT=8002`, `SIMULATOR_HOST=0.0.0.0`)
Implements `contracts/schemas.md` §5.4 with full CORS (`*`) support.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import os
import sys
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator
import uvicorn

# Support running both as `uvicorn simulator.app:app` from repo root and `python app.py` inside `simulator/`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from simulator.twin import (  # noqa: E402
    MotorDigitalTwin,
    ThresholdValidationError,
    VALID_OPERATING_MODES,
)


class ModeControlRequest(BaseModel):
    mode: str = Field(..., description="normal | desbalance | sobrecalentamiento | sobrecarga | desgaste_rodamiento")


class WifiControlRequest(BaseModel):
    connected: bool | None = None
    wifi_connected: bool | None = None

    @model_validator(mode="after")
    def _resolve_connected(self) -> "WifiControlRequest":
        if self.connected is None and self.wifi_connected is None:
            raise ValueError("Se requiere el campo booleano 'connected' (true | false).")
        if self.connected is None:
            self.connected = bool(self.wifi_connected)
        return self


class PowerControlRequest(BaseModel):
    powered: bool | None = None
    node_powered: bool | None = None

    @model_validator(mode="after")
    def _resolve_powered(self) -> "PowerControlRequest":
        if self.powered is None and self.node_powered is None:
            raise ValueError("Se requiere el campo booleano 'powered' (true | false).")
        if self.powered is None:
            self.powered = bool(self.node_powered)
        return self


class InjectCorruptRequest(BaseModel):
    count: int = Field(default=10, ge=1, le=500)


class OfflineBurstRequest(BaseModel):
    duration_minutes: float = Field(default=32.0, gt=0.0, le=60.0)
    sample_every_sec: float = Field(default=1.0, gt=0.0, le=60.0)
    mode: str | None = Field(default=None)
    auto_flush: bool | None = Field(default=None)


class AutoPublishControlRequest(BaseModel):
    enabled: bool = Field(..., description="Activa o detiene la emisión automática bajo demanda")


def _env_auto_publish_default() -> bool:
    """
    Phase 3 Rule: Never auto-publish simulated values unless explicitly invoked
    (`SIMULATOR_AUTO_PUBLISH=true` or `spawn_background_loops=True` in test fixtures).
    """
    return os.getenv("SIMULATOR_AUTO_PUBLISH", "false").strip().lower() in ("1", "true", "yes", "on")


def create_app(
    twin: MotorDigitalTwin | None = None,
    spawn_background_loops: bool | None = None,
) -> FastAPI:
    """Create configured FastAPI simulator application (standby on-demand by default)."""
    digital_twin = twin if twin is not None else MotorDigitalTwin()
    effective_spawn = _env_auto_publish_default() if spawn_background_loops is None else bool(spawn_background_loops)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        app_instance.state.twin = digital_twin
        await digital_twin.start(spawn_background_loops=effective_spawn)
        try:
            yield
        finally:
            await digital_twin.stop()

    app_instance = FastAPI(
        title="ESP32 Motor Digital Twin & Control API",
        description=(
            "Gemelo Digital interactivo del nodo IoT ESP32 (motor-01) con 5 modos de operación/falla, "
            "alarma física local autónoma sin Wi-Fi, búfer circular persistente LittleFS (>= 30 min) "
            "e inyección de tramas corruptas (PI2-GP-2026-8S)."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    app_instance.state.twin = digital_twin

    app_instance.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _get_twin(request: Request) -> MotorDigitalTwin:
        return request.app.state.twin

    @app_instance.get("/health")
    async def health(request: Request) -> dict[str, Any]:
        t = _get_twin(request)
        return {
            "status": "ok",
            "service": "simulator",
            "motor_id": t.motor_id,
            "running": t.running,
            "auto_publish_active": t.auto_publish_active,
            "node_powered": t.node_powered,
            "wifi_connected": t.wifi_connected,
            "mqtt_connected": t.mqtt_bridge.connected,
            "operating_mode": t.operating_mode,
            "buffered_frames_count": len(t.buffer),
        }

    @app_instance.post("/control/auto-publish")
    async def control_auto_publish(payload: AutoPublishControlRequest, request: Request) -> dict[str, Any]:
        t = _get_twin(request)
        return await t.set_auto_publish(payload.enabled)

    @app_instance.get("/status")
    async def get_status(request: Request) -> dict[str, Any]:
        return _get_twin(request).get_status()

    @app_instance.post("/control/mode")
    async def control_mode(payload: ModeControlRequest, request: Request) -> dict[str, Any]:
        t = _get_twin(request)
        try:
            return await t.change_mode(payload.mode, emit_online=True)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": str(exc),
                    "supported_modes": list(VALID_OPERATING_MODES),
                },
            ) from exc

    @app_instance.post("/control/wifi")
    async def control_wifi(payload: WifiControlRequest, request: Request) -> dict[str, Any]:
        t = _get_twin(request)
        return await t.set_wifi_connected(bool(payload.connected))

    @app_instance.post("/control/power")
    async def control_power(payload: PowerControlRequest, request: Request) -> dict[str, Any]:
        t = _get_twin(request)
        return t.set_node_powered(bool(payload.powered))

    @app_instance.post("/control/inject-corrupt")
    async def control_inject_corrupt(
        request: Request,
        payload: InjectCorruptRequest | None = Body(default=None),
    ) -> dict[str, Any]:
        t = _get_twin(request)
        count = payload.count if payload is not None else 10
        return await t.inject_corrupt_frames(count=count)

    @app_instance.post("/control/simulate-offline-burst")
    async def control_simulate_offline_burst(
        request: Request,
        payload: OfflineBurstRequest | None = Body(default=None),
    ) -> dict[str, Any]:
        t = _get_twin(request)
        req = payload if payload is not None else OfflineBurstRequest()
        try:
            return await t.simulate_offline_burst(
                duration_minutes=req.duration_minutes,
                sample_every_sec=req.sample_every_sec,
                mode=req.mode,
                auto_flush=req.auto_flush,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app_instance.post("/control/thresholds")
    async def control_thresholds(
        request: Request,
        payload: dict[str, Any] = Body(...),
    ) -> dict[str, Any]:
        t = _get_twin(request)
        try:
            return t.apply_thresholds(payload)
        except ThresholdValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app_instance.post("/control")
    async def control_generic_dispatch(
        request: Request,
        payload: dict[str, Any] = Body(...),
    ) -> dict[str, Any]:
        """
        Unified control endpoint compatible with `/api/v1/simulator/control` proxy calls.
        Expects `{"action": "mode" | "wifi" | "power" | "inject-corrupt" | "simulate-offline-burst" | "thresholds", ...}`.
        """
        t = _get_twin(request)
        action = str(payload.get("action", "")).strip().lower().replace("_", "-")
        if action == "mode":
            mode_val = str(payload.get("mode", ""))
            try:
                return await t.change_mode(mode_val, emit_online=True)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        if action == "wifi":
            conn = payload.get("connected", payload.get("wifi_connected"))
            if conn is None:
                raise HTTPException(status_code=422, detail="Falta el campo booleano 'connected'.")
            return await t.set_wifi_connected(bool(conn))
        if action == "power":
            pwr = payload.get("powered", payload.get("node_powered"))
            if pwr is None:
                raise HTTPException(status_code=422, detail="Falta el campo booleano 'powered'.")
            return t.set_node_powered(bool(pwr))
        if action == "inject-corrupt":
            count = int(payload.get("count", 10))
            return await t.inject_corrupt_frames(count=count)
        if action == "simulate-offline-burst":
            try:
                return await t.simulate_offline_burst(
                    duration_minutes=float(payload.get("duration_minutes", 32.0)),
                    sample_every_sec=float(payload.get("sample_every_sec", 1.0)),
                    mode=payload.get("mode"),
                    auto_flush=payload.get("auto_flush"),
                )
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        if action == "thresholds":
            try:
                return t.apply_thresholds(payload)
            except ThresholdValidationError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

        raise HTTPException(
            status_code=422,
            detail=(
                f"Acción '{action}' no reconocida. Use: mode, wifi, power, "
                "inject-corrupt, simulate-offline-burst o thresholds."
            ),
        )

    return app_instance


app = create_app()


def main() -> None:
    host = os.getenv("SIMULATOR_HOST", "0.0.0.0")
    port = int(os.getenv("SIMULATOR_PORT", "8002"))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()

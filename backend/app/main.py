"""FastAPI application factory and REST/WebSocket routes for SCADA Backend Core (Port 8000)."""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from pathlib import Path
import sys
from typing import Any, Callable

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session
import uvicorn

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.ai_client import AIServiceClient
from app.config import PRIMARY_MOTOR_ID, Settings
from app.database import DatabaseManager
from app.schemas import (
    SamplingConfigUpdateRequest,
    TelemetryBatchRequest,
    TelemetryFrame,
    ThresholdsUpdateRequest,
)
from app.service import BackendCoreService
from seed import seed_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("backend.main")


def create_app(
    settings: Settings | None = None,
    *,
    ai_client: AIServiceClient | None = None,
    monotonic_fn: Callable[[], float] | None = None,
    wall_clock_fn: Callable[[], float] | None = None,
    simulator_http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    cfg = settings or Settings.from_env()
    db_manager = DatabaseManager(cfg.database_url)
    service = BackendCoreService(
        settings=cfg,
        db_manager=db_manager,
        ai_client=ai_client,
        monotonic_fn=monotonic_fn,
        wall_clock_fn=wall_clock_fn,
        simulator_http_client=simulator_http_client,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        db_manager.create_tables()
        if cfg.auto_seed_on_startup:
            with db_manager.session_factory() as session:
                seed_info = seed_database(session, settings=cfg)
                if seed_info["seeded_telemetry"] > 0:
                    logger.info("Explicit AUTO_SEED_ON_STARTUP seeded dataset: %s", seed_info)
        await service.start_background_workers()
        try:
            yield
        finally:
            await service.stop_background_workers()
            db_manager.dispose()

    app = FastAPI(
        title="IoT Motor Predictive Maintenance SCADA — Backend Core",
        version="2.0.0",
        description=(
            "Ingesta real ESP32 Mosquitto MQTT (DS18B20, ADXL345 triaxial con remoción de gravedad, HALL RPM), "
            "procesamiento físico, diagnóstico IA honesto, eventos operativos y WebSockets en vivo."
        ),
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.db_manager = db_manager
    app.state.service = service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        path = request.url.path
        errors = exc.errors()

        if path in ("/api/v1/telemetry", "/api/v1/telemetry/batch"):
            if path == "/api/v1/telemetry/batch":
                frame_indices = {
                    err["loc"][2]
                    for err in errors
                    if len(err.get("loc", ())) >= 3 and err["loc"][1] == "frames"
                }
                count = max(1, len(frame_indices))
            else:
                count = 1
            first_msg = errors[0].get("msg", "Trama inválida") if errors else "JSON malformado"
            service.record_corrupt_frame(f"HTTP 422 en {path}: {first_msg}", count=count)
            return JSONResponse(
                status_code=422,
                content={
                    "status": "rejected",
                    "detail": f"Trama corrupta o incompleta rechazada: {first_msg}",
                    "rejected_corrupt_frames": service.rejected_corrupt_frames,
                    "errors": [
                        {
                            "loc": list(e.get("loc", ())),
                            "msg": e.get("msg", ""),
                            "type": e.get("type", ""),
                        }
                        for e in errors
                    ],
                },
            )

        if path in ("/api/v1/thresholds", "/api/v1/mqtt/sampling-config"):
            messages = [e.get("msg", "Valor inválido") for e in errors]
            clean_msg = "; ".join(
                m.replace("Value error, ", "") for m in messages
            ) or "Configuración inválida."
            return JSONResponse(
                status_code=422,
                content={
                    "status": "error",
                    "detail": clean_msg,
                    "errors": [
                        {
                            "loc": list(e.get("loc", ())),
                            "msg": e.get("msg", "").replace("Value error, ", ""),
                        }
                        for e in errors
                    ],
                },
            )

        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {
                        "loc": list(e.get("loc", ())),
                        "msg": e.get("msg", ""),
                        "type": e.get("type", ""),
                    }
                    for e in errors
                ]
            },
        )

    def get_db() -> Any:
        yield from db_manager.get_session()

    @app.get("/health")
    async def get_health(db: Session = Depends(get_db)) -> dict[str, Any]:
        db_ok = "ok"
        try:
            db.execute(text("SELECT 1"))
        except Exception as exc:
            logger.error("Database health check error: %s", exc)
            db_ok = "error"

        ai_ok = await service.ai_client.check_health()
        return {
            "status": "ok" if db_ok == "ok" else "degraded",
            "mqtt_connected": service.mqtt_bridge.connected,
            "ai_service_reachable": ai_ok,
            "ai_model_validated": service.ai_client.model_validated,
            "real_data_active": service.real_data_active,
            "db_status": db_ok,
            "rejected_corrupt_frames": service.rejected_corrupt_frames,
            "mqtt_duplicates_ignored": service.mqtt_duplicates_ignored,
        }

    @app.get("/api/v1/mqtt/status")
    async def get_mqtt_status(
        motor_id: str = Query(default=PRIMARY_MOTOR_ID),
    ) -> dict[str, Any]:
        return service.get_mqtt_status(motor_id=motor_id)

    @app.get("/api/v1/mqtt/sampling-config")
    async def get_mqtt_sampling_config(
        motor_id: str = Query(default=PRIMARY_MOTOR_ID),
    ) -> dict[str, Any]:
        return service.get_sampling_config(motor_id=motor_id)

    @app.put("/api/v1/mqtt/sampling-config")
    async def put_mqtt_sampling_config(
        req: SamplingConfigUpdateRequest,
    ) -> dict[str, Any]:
        return service.update_sampling_config(req)

    @app.post("/api/v1/telemetry")
    async def post_telemetry(
        frame: TelemetryFrame,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        return await service.ingest_single_telemetry(db, frame)

    @app.post("/api/v1/telemetry/batch")
    async def post_telemetry_batch(
        batch: TelemetryBatchRequest,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        return service.ingest_batch_telemetry(db, batch)

    @app.get("/api/v1/live")
    async def get_default_live(
        motor_id: str | None = Query(default=None),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        return service.get_live_snapshot(db, motor_id=motor_id)

    @app.get("/api/v1/motors/{motor_id}/live")
    async def get_motor_live(
        motor_id: str,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        return service.get_live_snapshot(db, motor_id=motor_id)

    @app.websocket("/ws/telemetry")
    async def websocket_telemetry(websocket: WebSocket) -> None:
        await service.ws_hub.connect(websocket)
        try:
            with db_manager.session_factory() as db:
                initial_snapshot = service.get_live_snapshot(db, motor_id=None)
            await service.ws_hub.send_personal(
                websocket,
                {
                    "type": "telemetry_update",
                    "timestamp": (initial_snapshot.get("latest_telemetry") or {}).get(
                        "timestamp"
                    ),
                    **initial_snapshot,
                    "data": initial_snapshot,
                },
            )
            while True:
                raw_msg = await websocket.receive_text()
                if raw_msg.strip().lower() == "ping":
                    await service.ws_hub.send_personal(websocket, {"type": "pong"})
        except WebSocketDisconnect:
            pass
        except Exception:
            pass
        finally:
            await service.ws_hub.disconnect(websocket)

    @app.get("/api/v1/thresholds")
    async def get_thresholds(
        motor_id: str = Query(default=PRIMARY_MOTOR_ID),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        cfg_data = service.get_or_create_threshold_config(db, motor_id=motor_id)
        return {
            "motor_id": cfg_data["motor_id"],
            "version": cfg_data["version"],
            "updated_at": cfg_data["updated_at"],
            "rpm_min_operating": cfg_data["rpm_min_operating"],
            "thresholds": cfg_data["thresholds"],
            "notification_config": cfg_data["notification_config"],
        }

    @app.put("/api/v1/thresholds")
    async def put_thresholds(
        req: ThresholdsUpdateRequest,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        return await service.update_thresholds(db, req)

    @app.get("/api/v1/events")
    async def get_motor_events(
        motor_id: str = Query(default=PRIMARY_MOTOR_ID),
        limit: int = Query(default=100, ge=1, le=500),
        event_type: str | None = Query(default=None),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        return service.list_motor_events(
            db, motor_id=motor_id, limit=limit, event_type=event_type
        )

    @app.get("/api/v1/history")
    async def get_history(
        motor_id: str = Query(default=PRIMARY_MOTOR_ID),
        start_date: str | None = Query(default=None),
        end_date: str | None = Query(default=None),
        variable: str = Query(default="all"),
        event_type: str = Query(default="all"),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=50, ge=1, le=2000),
        sort: str = Query(default="asc"),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        try:
            return service.query_history(
                db,
                motor_id=motor_id,
                start_date=start_date,
                end_date=end_date,
                variable=variable,
                event_type=event_type,
                page=page,
                page_size=page_size,
                sort=sort,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/history/export.csv")
    async def export_history_csv(
        motor_id: str = Query(default=PRIMARY_MOTOR_ID),
        start_date: str | None = Query(default=None),
        end_date: str | None = Query(default=None),
        variable: str = Query(default="all"),
        event_type: str = Query(default="all"),
        include_triaxial: bool = Query(default=False),
        db: Session = Depends(get_db),
    ) -> Response:
        try:
            csv_text = service.export_history_csv(
                db,
                motor_id=motor_id,
                start_date=start_date,
                end_date=end_date,
                variable=variable,
                event_type=event_type,
                include_triaxial=include_triaxial,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        safe_motor = "".join(
            ch for ch in motor_id if ch.isalnum() or ch in ("-", "_")
        ) or PRIMARY_MOTOR_ID
        return Response(
            content=csv_text.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="historial_{safe_motor}.csv"'
            },
        )

    @app.get("/api/v1/health-score/history")
    async def get_health_score_history(
        motor_id: str = Query(default=PRIMARY_MOTOR_ID),
        days: int = Query(default=7, ge=1, le=90),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        return service.get_health_score_history(db, motor_id=motor_id, days=days)

    @app.get("/api/v1/notifications")
    async def get_notifications(
        motor_id: str = Query(default=PRIMARY_MOTOR_ID),
        limit: int = Query(default=50, ge=1, le=500),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        return service.list_notifications(db, motor_id=motor_id, limit=limit)

    @app.get("/api/v1/simulator/status")
    async def simulator_status_proxy() -> JSONResponse:
        status_code, data = await service.proxy_simulator_status()
        return JSONResponse(status_code=status_code, content=data)

    @app.post("/api/v1/simulator/control")
    async def simulator_control_root_proxy(payload: dict[str, Any]) -> JSONResponse:
        action = str(payload.get("action", "")).strip("/")
        if not action:
            raise HTTPException(
                status_code=422,
                detail="Debe especificar 'action' en el cuerpo o usar /api/v1/simulator/control/{action}.",
            )
        body = {k: v for k, v in payload.items() if k != "action"}
        status_code, data = await service.proxy_simulator_control(action, body)
        return JSONResponse(status_code=status_code, content=data)

    @app.post("/api/v1/simulator/control/{action:path}")
    async def simulator_control_action_proxy(
        action: str,
        request: Request,
    ) -> JSONResponse:
        try:
            body = await request.json()
            if not isinstance(body, dict):
                body = {}
        except Exception:
            body = {}
        status_code, data = await service.proxy_simulator_control(action, body)
        return JSONResponse(status_code=status_code, content=data)

    return app


app = create_app()


if __name__ == "__main__":
    runtime_cfg = Settings.from_env()
    uvicorn.run(
        "app.main:app",
        host=runtime_cfg.backend_host,
        port=runtime_cfg.backend_port,
        reload=False,
    )

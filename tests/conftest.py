"""
Fixtures de orquestación E2E para la Matriz de Calidad (`PI2-GP-2026-8S`).

Levanta subprocesos reales de `ai-service`, `backend` (con SQLite aislado y seed de 7 días)
y `simulator` (con búfer LittleFS aislado) en puertos locales dinámicos libres para validar
el flujo real extremo a extremo vía HTTP, WebSockets, SQLite WAL e inferencia ML sin
interferir con ejecuciones manuales simultáneas en los puertos por defecto (8000..8002).
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from typing import Any, Generator

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
AI_DIR = REPO_ROOT / "ai-service"
BACKEND_DIR = REPO_ROOT / "backend"
SIMULATOR_DIR = REPO_ROOT / "simulator"
FIRMWARE_DIR = REPO_ROOT / "firmware"
FRONTEND_DIR = REPO_ROOT / "frontend"

# Permitir importar utilidades puras del gemelo digital y AI dataset para pruebas estáticas/metrológicas
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return int(sock.getsockname()[1])


def _wait_for_http_ok(url: str, timeout_sec: float = 40.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_sec
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(url, timeout=2.5)
            if resp.status_code == 200:
                return resp.json()
        except Exception as exc:  # pragma: no cover - startup poll
            last_err = exc
        time.sleep(0.25)
    raise RuntimeError(f"El servicio en {url} no respondió en {timeout_sec}s (último error: {last_err})")


def _terminate_process(proc: subprocess.Popen[Any]) -> None:
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5.0)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=3.0)
        except Exception:
            pass


@dataclass(frozen=True)
class LiveStackEndpoints:
    ai_url: str
    backend_url: str
    ws_url: str
    simulator_url: str
    db_path: Path
    outbox_path: Path
    buffer_path: Path


@pytest.fixture(scope="session")
def metrics_recorder() -> Generator[dict[str, Any], None, None]:
    """Almacena métricas cuantitativas medidas durante la corrida E2E."""
    recorded: dict[str, Any] = {
        "generated_at_epoch": time.time(),
        "results": {},
    }
    yield recorded
    out_file = os.getenv("E2E_METRICS_JSON", "").strip()
    if out_file:
        out_path = Path(out_file)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(recorded, indent=2, ensure_ascii=False), encoding="utf-8")


@pytest.fixture(scope="session")
def live_stack(tmp_path_factory: pytest.TempPathFactory) -> Generator[LiveStackEndpoints, None, None]:
    """Levanta ai-service, backend y simulator en puertos libres reales durante la sesión pytest."""
    work_dir = tmp_path_factory.mktemp("pi2_e2e_stack")
    db_path = work_dir / "e2e_iot_motors.db"
    outbox_path = work_dir / "notifications_outbox.jsonl"
    buffer_path = work_dir / "littlefs_ring.jsonl"
    unused_mqtt_port = _find_free_port()

    ai_port = _find_free_port()
    backend_port = _find_free_port()
    sim_port = _find_free_port()

    ai_url = f"http://127.0.0.1:{ai_port}"
    backend_url = f"http://127.0.0.1:{backend_port}"
    ws_url = f"ws://127.0.0.1:{backend_port}/ws/telemetry"
    sim_url = f"http://127.0.0.1:{sim_port}"

    python_exe = sys.executable
    procs: list[subprocess.Popen[Any]] = []

    try:
        # 1. AI Service
        ai_env = os.environ.copy()
        ai_env.update(
            {
                "PYTHONUNBUFFERED": "1",
                "AI_HOST": "127.0.0.1",
                "AI_PORT": str(ai_port),
                "MODEL_PATH": str((AI_DIR / "artifacts" / "motor_fault_model.joblib").resolve()),
            }
        )
        ai_log = (work_dir / "ai_service.log").open("w", encoding="utf-8")
        ai_proc = subprocess.Popen(
            [python_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(ai_port)],
            cwd=str(AI_DIR),
            env=ai_env,
            stdout=ai_log,
            stderr=subprocess.STDOUT,
        )
        procs.append(ai_proc)
        _wait_for_http_ok(f"{ai_url}/health", timeout_sec=45.0)

        # 2. Backend Core
        be_env = os.environ.copy()
        be_env.update(
            {
                "PYTHONUNBUFFERED": "1",
                "BACKEND_HOST": "127.0.0.1",
                "BACKEND_PORT": str(backend_port),
                "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
                "AI_SERVICE_URL": ai_url,
                "SIMULATOR_URL": sim_url,
                "MQTT_ENABLED": "true",
                "MQTT_HOST": "127.0.0.1",
                "MQTT_PORT": str(unused_mqtt_port),
                "NODE_TIMEOUT_SECONDS": "5.0",
                "WATCHDOG_INTERVAL_SECONDS": "0.5",
                "AUTO_SEED_ON_STARTUP": "true",
                "NOTIFICATIONS_OUTBOX_PATH": str(outbox_path),
                "ALERT_DEFAULT_RECIPIENT": "mantenimiento@planta.local",
                "ALERT_COOLDOWN_SECONDS": "300",
            }
        )
        be_log = (work_dir / "backend.log").open("w", encoding="utf-8")
        be_proc = subprocess.Popen(
            [python_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=str(BACKEND_DIR),
            env=be_env,
            stdout=be_log,
            stderr=subprocess.STDOUT,
        )
        procs.append(be_proc)
        _wait_for_http_ok(f"{backend_url}/health", timeout_sec=45.0)

        # 3. Simulator (Digital Twin) con búfer LittleFS aislado en work_dir
        sim_env = os.environ.copy()
        sim_env.update(
            {
                "PYTHONUNBUFFERED": "1",
                "SIMULATOR_HOST": "127.0.0.1",
                "SIMULATOR_PORT": str(sim_port),
                "BACKEND_URL": backend_url,
                "MQTT_ENABLED": "true",
                "MQTT_HOST": "127.0.0.1",
                "MQTT_PORT": str(unused_mqtt_port),
                "MOTOR_ID": "motor-01",
                "PUBLISH_INTERVAL_SEC": "1.0",
            }
        )
        sim_boot_code = (
            "import uvicorn; "
            "from simulator.twin import MotorDigitalTwin; "
            "from simulator.app import create_app; "
            f"twin = MotorDigitalTwin(buffer_path=r'{buffer_path}'); "
            "app = create_app(twin=twin, spawn_background_loops=True); "
            f"uvicorn.run(app, host='127.0.0.1', port={sim_port}, log_level='warning')"
        )
        sim_log = (work_dir / "simulator.log").open("w", encoding="utf-8")
        sim_proc = subprocess.Popen(
            [python_exe, "-c", sim_boot_code],
            cwd=str(REPO_ROOT),
            env=sim_env,
            stdout=sim_log,
            stderr=subprocess.STDOUT,
        )
        procs.append(sim_proc)
        _wait_for_http_ok(f"{sim_url}/health", timeout_sec=45.0)

        # Esperar al menos la primera trama en vivo para estabilizar el estado inicial
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            r = httpx.get(f"{backend_url}/api/v1/live", timeout=2.5)
            if r.status_code == 200 and r.json().get("connection_status") == "online":
                break
            time.sleep(0.3)

        yield LiveStackEndpoints(
            ai_url=ai_url,
            backend_url=backend_url,
            ws_url=ws_url,
            simulator_url=sim_url,
            db_path=db_path,
            outbox_path=outbox_path,
            buffer_path=buffer_path,
        )
    finally:
        for p in reversed(procs):
            _terminate_process(p)

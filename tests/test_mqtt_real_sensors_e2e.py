"""
Suite Integral E2E Fase 3 — Sensores Reales ESP32 sobre Broker TCP MQTT (`tests/test_mqtt_real_sensors_e2e.py`)
==============================================================================================================
Valida extremo a extremo sobre un Broker TCP MQTT real (`mosquitto/local_mqtt_broker.py`):
  `ESP32 / mqtt_test_publisher -> TCP MQTT (:mqtt_port) -> Backend SCADA -> SQLite -> AI 3-Sensores -> WebSocket -> REST`

Cobertura explícita de requisitos de Fase 3:
  1. Arranque limpio sin datos simulados (`AUTO_SEED_ON_STARTUP=false`, 0 filas previas) y conexión MQTT persistente.
  2. Tópicos reales `motores/motor_01/{temperatura,vibracion,vibracion/bloque,rpm}` con esquemas exactos (`DS18B20`, `ADXL345`, `HALL`).
  3. Honestidad estricta de IA: sin inventar probabilidades ni clases cuando faltan sensores (< 3 modalidades) o cuando el modelo no existe (`AI_AUTO_TRAIN=false`), y `current_a = None` estricto.
  4. Eliminación de gravedad estática `~1.0 g` (`z = 0.998 g` -> `0.0 g` dinámicos sin falsa alarma) y análisis FFT en bloques temporizados (`200 Hz` -> `vibration_dominant_freq_hz ≈ 29.17 Hz`) + tópico retenido `config/muestreo`.
  5. Filtrado de duplicados MQTT (`duplicates_ignored`), rechazo de JSON corrupto (`invalid_json_count`), tasa de aumento térmico y alertas.
  6. Distinción estricta entre motor detenido (`rpm = 0` con ESP32 en línea -> `motor_state == "detenido"` + evento `parada_motor`) y pérdida de comunicación (`> timeout` -> `motor_state == "sin_comunicacion"`, nunca `"apagado"`).
"""

from __future__ import annotations

import asyncio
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
import paho.mqtt.client as mqtt
import pytest
import websockets

from simulator.mqtt_test_publisher import (
    Esp32MqttTestPublisher,
    build_rpm_payload,
    build_temperature_payload,
    build_vibration_block_payload,
    build_vibration_payload,
)
from tests.conftest import AI_DIR, BACKEND_DIR, REPO_ROOT


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return int(sock.getsockname()[1])


def _wait_tcp(host: str, port: int, timeout_sec: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.15)
    raise RuntimeError(f"El puerto TCP {host}:{port} no abrió en {timeout_sec}s")


def _wait_http_ok(url: str, timeout_sec: float = 40.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_sec
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(url, timeout=2.5)
            if resp.status_code == 200:
                return resp.json()
        except Exception as exc:
            last_err = exc
        time.sleep(0.25)
    raise RuntimeError(f"El servicio {url} no respondió en {timeout_sec}s ({last_err})")


def _stop_proc(proc: subprocess.Popen[Any]) -> None:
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
class MqttScadaStack:
    mqtt_host: str
    mqtt_port: int
    ai_url: str
    backend_url: str
    ws_url: str
    db_path: Path


@pytest.fixture(scope="module")
def mqtt_scada_stack(tmp_path_factory: pytest.TempPathFactory) -> Generator[MqttScadaStack, None, None]:
    """Levanta Broker TCP MQTT real + AI Service 3-Sensores + Backend SCADA limpio (sin seed simulado)."""
    work_dir = tmp_path_factory.mktemp("pi2_phase3_mqtt_e2e")
    db_path = work_dir / "scada_real_mqtt.db"
    outbox_path = work_dir / "notifications_outbox.jsonl"

    mqtt_port = _find_free_port()
    ai_port = _find_free_port()
    backend_port = _find_free_port()
    unused_sim_port = _find_free_port()

    mqtt_host = "127.0.0.1"
    ai_url = f"http://127.0.0.1:{ai_port}"
    backend_url = f"http://127.0.0.1:{backend_port}"
    ws_url = f"ws://127.0.0.1:{backend_port}/ws/telemetry"

    py_exe = sys.executable
    procs: list[subprocess.Popen[Any]] = []

    try:
        # 1. Broker MQTT 3.1.1 TCP real
        mqtt_log = (work_dir / "mqtt_broker.log").open("w", encoding="utf-8")
        broker_script = REPO_ROOT / "mosquitto" / "local_mqtt_broker.py"
        mqtt_proc = subprocess.Popen(
            [py_exe, str(broker_script), "--host", mqtt_host, "--port", str(mqtt_port)],
            cwd=str(REPO_ROOT),
            stdout=mqtt_log,
            stderr=subprocess.STDOUT,
        )
        procs.append(mqtt_proc)
        _wait_tcp(mqtt_host, mqtt_port, timeout_sec=15.0)

        # 2. AI Service (modelo validado de 3 sensores)
        ai_env = os.environ.copy()
        ai_env.update(
            {
                "PYTHONUNBUFFERED": "1",
                "AI_HOST": "127.0.0.1",
                "AI_PORT": str(ai_port),
                "AI_AUTO_TRAIN": "false",
                "MODEL_PATH": str((AI_DIR / "artifacts" / "motor_fault_model_3vars.joblib").resolve()),
            }
        )
        ai_log = (work_dir / "ai_service.log").open("w", encoding="utf-8")
        ai_proc = subprocess.Popen(
            [py_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(ai_port)],
            cwd=str(AI_DIR),
            env=ai_env,
            stdout=ai_log,
            stderr=subprocess.STDOUT,
        )
        procs.append(ai_proc)
        ai_health = _wait_http_ok(f"{ai_url}/health", timeout_sec=40.0)
        assert ai_health.get("model_loaded") is True

        # 3. Backend Core SCADA con AUTO_SEED_ON_STARTUP=false conectado al broker MQTT
        be_env = os.environ.copy()
        be_env.update(
            {
                "PYTHONUNBUFFERED": "1",
                "BACKEND_HOST": "127.0.0.1",
                "BACKEND_PORT": str(backend_port),
                "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
                "AI_SERVICE_URL": ai_url,
                "SIMULATOR_URL": f"http://127.0.0.1:{unused_sim_port}",
                "MQTT_ENABLED": "true",
                "MQTT_HOST": mqtt_host,
                "MQTT_PORT": str(mqtt_port),
                "MQTT_KEEPALIVE": "30",
                "NODE_TIMEOUT_SECONDS": "3.5",
                "WATCHDOG_INTERVAL_SECONDS": "0.4",
                "AUTO_SEED_ON_STARTUP": "false",
                "NOTIFICATIONS_OUTBOX_PATH": str(outbox_path),
            }
        )
        be_log = (work_dir / "backend.log").open("w", encoding="utf-8")
        be_proc = subprocess.Popen(
            [py_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)],
            cwd=str(BACKEND_DIR),
            env=be_env,
            stdout=be_log,
            stderr=subprocess.STDOUT,
        )
        procs.append(be_proc)
        _wait_http_ok(f"{backend_url}/health", timeout_sec=40.0)

        # Esperar suscripción MQTT efectiva del backend al broker TCP
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            st = httpx.get(f"{backend_url}/api/v1/mqtt/status", timeout=2.5).json()
            if st.get("connected") is True:
                break
            time.sleep(0.15)
        else:
            raise RuntimeError(f"Backend no completó conexión MQTT con {mqtt_host}:{mqtt_port}")

        yield MqttScadaStack(
            mqtt_host=mqtt_host,
            mqtt_port=mqtt_port,
            ai_url=ai_url,
            backend_url=backend_url,
            ws_url=ws_url,
            db_path=db_path,
        )
    finally:
        for p in reversed(procs):
            _stop_proc(p)


def test_01_clean_startup_zero_fake_data_and_mqtt_connected(
    mqtt_scada_stack: MqttScadaStack,
) -> None:
    """Verifica arranque 100% limpio sin filas simuladas, broker conectado y estado sin_comunicacion."""
    with httpx.Client(timeout=10.0) as client:
        mqtt_st = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/mqtt/status").json()
        assert mqtt_st["connected"] is True
        assert "motores/+/#" in mqtt_st["subscribed_topics"]
        assert mqtt_st["real_data_active"] is False

        hist = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/history").json()
        assert hist["total"] == 0, "No deben crearse filas simuladas cuando AUTO_SEED_ON_STARTUP=false."

        live = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/live").json()
        assert live["connection_status"] == "disconnected"
        assert live["motor_state"] == "sin_comunicacion"
        assert live["motor_state"] != "apagado"
        assert live["data_available"] is False

        pred = live["latest_prediction"]
        assert pred["predicted_class"] is None
        assert pred["probabilities"] is None
        assert pred["confidence"] is None


def test_02_partial_sensors_honest_ai_then_full_3_sensor_mqtt_pipeline(
    mqtt_scada_stack: MqttScadaStack,
) -> None:
    """
    Publica uno por uno los 3 sensores reales por MQTT:
      1) Solo DS18B20 -> IA NO inventa probabilidades (predicted_class=None, probabilities=None).
      2) + ADXL345 puntual (0.015, -0.020, 0.998 g) -> gravedad compensada (0.0 g dinámicos), IA aún espera RPM.
      3) + HALL (1750 RPM, 29 pulsos) -> IA 3-sensores clasifica en vivo por WS con current_a=None.
    """

    async def _exercise_pipeline() -> None:
        async with httpx.AsyncClient(timeout=10.0) as http:
            async with websockets.connect(mqtt_scada_stack.ws_url) as ws:
                # Consumir snapshot inicial al abrir WS
                _ = await asyncio.wait_for(ws.recv(), timeout=5.0)

                with Esp32MqttTestPublisher(
                    host=mqtt_scada_stack.mqtt_host,
                    port=mqtt_scada_stack.mqtt_port,
                    motor_id="motor_01",
                ) as pub:
                    # Paso A: Publicar únicamente DS18B20 Temperatura (28.5 °C)
                    pub._client.publish(
                        "motores/motor_01/temperatura",
                        json.dumps({"sensor": "DS18B20", "temperatura": 28.5, "unidad": "C"}),
                        qos=1,
                    ).wait_for_publish(3.0)

                    # Esperar actualización WS
                    snap_temp: dict[str, Any] | None = None
                    deadline = time.monotonic() + 5.0
                    while time.monotonic() < deadline:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=3.0))
                        if msg.get("type") == "telemetry_update" and msg.get("real_data_active") is True:
                            snap_temp = msg
                            break
                    assert snap_temp is not None
                    assert snap_temp["sensor_status"]["temperatura"]["status"] == "online"
                    assert snap_temp["sensor_status"]["vibracion"]["status"] == "missing"
                    assert snap_temp["sensor_status"]["rpm"]["status"] == "missing"
                    assert snap_temp["latest_telemetry"]["sensors"]["temperature_c"] == 28.5
                    assert snap_temp["latest_telemetry"]["sensors"]["current_a"] is None
                    assert snap_temp["latest_prediction"]["status"] == "unavailable"
                    assert snap_temp["latest_prediction"]["predicted_class"] is None
                    assert snap_temp["latest_prediction"]["probabilities"] is None

                    # Paso B: Publicar ADXL345 puntual con gravedad estática Z = 0.998 g
                    pub._client.publish(
                        "motores/motor_01/vibracion",
                        json.dumps(
                            {"sensor": "ADXL345", "x": 0.015, "y": -0.020, "z": 0.998, "unidad": "g"}
                        ),
                        qos=1,
                    ).wait_for_publish(3.0)

                    snap_vib: dict[str, Any] | None = None
                    deadline = time.monotonic() + 5.0
                    while time.monotonic() < deadline:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=3.0))
                        if (
                            msg.get("type") == "telemetry_update"
                            and msg.get("sensor_status", {}).get("vibracion", {}).get("status") == "online"
                        ):
                            snap_vib = msg
                            break
                    assert snap_vib is not None
                    s_vib = snap_vib["latest_telemetry"]["sensors"]
                    assert s_vib["vib_x_g"] == pytest.approx(0.015, abs=1e-3)
                    assert s_vib["vib_y_g"] == pytest.approx(-0.020, abs=1e-3)
                    assert s_vib["vib_z_g"] == pytest.approx(0.998, abs=1e-3)
                    # Gravedad estática eliminada: primera muestra estática = 0.0 g dinámicos (no ~1.0 g)
                    assert s_vib["vibration_g"] == pytest.approx(0.0, abs=1e-3)
                    # Aún falta HALL RPM -> prohibido inventar predicción IA
                    assert snap_vib["latest_prediction"]["predicted_class"] is None
                    assert snap_vib["latest_prediction"]["probabilities"] is None

                    # Paso C: Publicar HALL RPM (1750 RPM, 29 pulsos) + temperatura nominal 44.0 °C
                    pub._client.publish(
                        "motores/motor_01/temperatura",
                        json.dumps(build_temperature_payload(44.0)),
                        qos=1,
                    ).wait_for_publish(3.0)
                    pub._client.publish(
                        "motores/motor_01/vibracion",
                        json.dumps(build_vibration_payload(0.028, -0.008, 1.006)),
                        qos=1,
                    ).wait_for_publish(3.0)
                    pub._client.publish(
                        "motores/motor_01/rpm",
                        json.dumps({"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"}),
                        qos=1,
                    ).wait_for_publish(3.0)

                    snap_all: dict[str, Any] | None = None
                    deadline = time.monotonic() + 6.0
                    while time.monotonic() < deadline:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=3.0))
                        if (
                            msg.get("type") == "telemetry_update"
                            and msg.get("sensor_status", {}).get("rpm", {}).get("status") == "online"
                            and (msg.get("latest_prediction") or {}).get("status") == "ok"
                        ):
                            snap_all = msg
                            break
                    assert snap_all is not None
                    assert snap_all["connection_status"] == "online"
                    assert snap_all["motor_state"] == "encendido"
                    assert snap_all["is_stopped"] is False
                    sensors_all = snap_all["latest_telemetry"]["sensors"]
                    assert sensors_all["rpm"] == 1750.0
                    assert snap_all["latest_telemetry"]["pulsos"] == 29
                    assert sensors_all["current_a"] is None

                    pred_all = snap_all["latest_prediction"]
                    assert pred_all["predicted_class"] == "normal"
                    assert pred_all["confidence"] >= 60.0
                    assert isinstance(pred_all["probabilities"], dict)
                    assert abs(sum(pred_all["probabilities"].values()) - 100.0) <= 0.6

                    # Verificar compatibilidad de alias motor_01 <-> motor-01 en REST
                    r_u = (await http.get(f"{mqtt_scada_stack.backend_url}/api/v1/motors/motor_01/live")).json()
                    r_h = (await http.get(f"{mqtt_scada_stack.backend_url}/api/v1/motors/motor-01/live")).json()
                    assert r_u["connection_status"] == "online"
                    assert r_h["connection_status"] == "online"
                    assert r_u["latest_telemetry"]["sensors"]["current_a"] is None

    asyncio.run(_exercise_pipeline())


def test_03_retained_sampling_config_and_adxl345_block_fft_frequency(
    mqtt_scada_stack: MqttScadaStack,
) -> None:
    """Verifica tópico retenido config/muestreo en el broker y FFT sobre bloque ADXL345 a 200 Hz."""
    with httpx.Client(timeout=10.0) as client:
        # 1. Publicar nueva configuración de muestreo desde el backend (retained en broker)
        r_cfg = client.put(
            f"{mqtt_scada_stack.backend_url}/api/v1/mqtt/sampling-config",
            json={"motor_id": "motor_01", "fs_hz": 200.0, "block_size": 128},
        )
        assert r_cfg.status_code == 200
        assert r_cfg.json()["fs_hz"] == 200.0
        assert r_cfg.json()["block_size"] == 128

        # Confirmar que un nuevo cliente ESP32 que se suscribe recibe el mensaje RETAINED del broker
        retained_box: list[dict[str, Any]] = []
        sub_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="esp32-retained-verify")

        def _on_msg(_c: Any, _u: Any, msg: Any) -> None:
            retained_box.append(json.loads(msg.payload.decode("utf-8")))

        sub_client.on_message = _on_msg
        sub_client.connect(mqtt_scada_stack.mqtt_host, mqtt_scada_stack.mqtt_port, keepalive=15)
        sub_client.loop_start()
        try:
            sub_client.subscribe("motores/motor_01/config/muestreo", qos=1)
            deadline = time.monotonic() + 4.0
            while time.monotonic() < deadline and not retained_box:
                time.sleep(0.05)
            assert len(retained_box) >= 1, "El broker debe entregar la configuración retenida al suscribirse."
            assert retained_box[0]["fs_hz"] == 200.0
            assert retained_box[0]["block_size"] == 128
        finally:
            sub_client.loop_stop()
            sub_client.disconnect()

        # 2. Publicar bloque temporizado ADXL345 de 128 muestras a 200 Hz con señal de 29.17 Hz + gravedad Z=0.998g
        with Esp32MqttTestPublisher(
            host=mqtt_scada_stack.mqtt_host,
            port=mqtt_scada_stack.mqtt_port,
            motor_id="motor_01",
        ) as pub:
            block_payload = build_vibration_block_payload(
                fs_hz=200.0,
                block_size=128,
                dominant_freq_hz=29.17,
                amplitude_x_g=0.55,
                amplitude_y_g=0.50,
                amplitude_z_g=0.18,
                noise_std_g=0.004,
                rng_seed=77,
            )
            pub._client.publish(
                "motores/motor_01/vibracion/bloque",
                json.dumps(block_payload),
                qos=1,
            ).wait_for_publish(3.0)

        # Esperar procesamiento FFT en backend
        deadline = time.monotonic() + 5.0
        dom_freq: float | None = None
        live_fft: dict[str, Any] = {}
        while time.monotonic() < deadline:
            live_fft = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/live").json()
            s = (live_fft.get("latest_telemetry") or {}).get("sensors", {})
            dom_freq = s.get("vibration_dominant_freq_hz")
            if dom_freq is not None and s.get("vibration_g", 0.0) > 0.25:
                break
            time.sleep(0.1)

        assert dom_freq is not None, "El backend debe calcular vibration_dominant_freq_hz sobre bloques >=16 muestras."
        assert 27.0 <= float(dom_freq) <= 31.5, f"Frecuencia FFT esperada ~29.17 Hz, obtenida {dom_freq}"
        s_fft = live_fft["latest_telemetry"]["sensors"]
        assert float(s_fft["vibration_std_g"]) > 0.20
        assert float(s_fft["vibration_mms"]) > 4.0


def test_04_duplicates_corrupt_json_and_overheating_events(
    mqtt_scada_stack: MqttScadaStack,
) -> None:
    """Verifica deduplicación MQTT, descarte de JSON corrupto, rampa térmica y clasificación IA."""
    with httpx.Client(timeout=10.0) as client:
        st_before = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/mqtt/status").json()
        dup_before = int(st_before["duplicates_ignored"])
        inv_before = int(st_before["invalid_json_count"])

        with Esp32MqttTestPublisher(
            host=mqtt_scada_stack.mqtt_host,
            port=mqtt_scada_stack.mqtt_port,
            motor_id="motor_01",
        ) as pub:
            pub.run_scenario("duplicado")
            pub.run_scenario("corrupto")
            pub.run_scenario("sobrecalentamiento", interval_sec=0.06)

        deadline = time.monotonic() + 6.0
        while time.monotonic() < deadline:
            st_after = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/mqtt/status").json()
            live = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/live").json()
            temp_now = ((live.get("latest_telemetry") or {}).get("sensors") or {}).get("temperature_c")
            if (
                int(st_after["duplicates_ignored"]) >= dup_before + 3
                and int(st_after["invalid_json_count"]) >= inv_before + 6
                and temp_now is not None
                and float(temp_now) >= 75.0
            ):
                break
            time.sleep(0.15)

        assert int(st_after["duplicates_ignored"]) >= dup_before + 3
        assert int(st_after["invalid_json_count"]) >= inv_before + 6
        assert client.get(f"{mqtt_scada_stack.backend_url}/health").json()["status"] == "ok"

        pred = live["latest_prediction"]
        assert pred["status"] == "ok"
        assert pred["predicted_class"] == "sobrecalentamiento"
        assert pred["is_anomaly"] is True

        events_resp = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/events").json()
        events = events_resp.get("items", events_resp)
        assert len(events) >= 1


def test_05_rpm_zero_motor_stopped_vs_esp32_communication_loss(
    mqtt_scada_stack: MqttScadaStack,
) -> None:
    """
    Verifica la regla crítica de Sección 6:
      - RPM = 0 con ESP32 publicando -> motor_state == 'detenido' (is_stopped=True) + evento parada_motor.
      - Silencio total > NODE_TIMEOUT_SECONDS -> motor_state == 'sin_comunicacion' (NUNCA 'apagado').
    """
    with httpx.Client(timeout=10.0) as client:
        with Esp32MqttTestPublisher(
            host=mqtt_scada_stack.mqtt_host,
            port=mqtt_scada_stack.mqtt_port,
            motor_id="motor_01",
        ) as pub:
            # 1. Confirmar giro previo a 1750 RPM y luego transición a 0 RPM con ESP32 activo
            pub._client.publish(
                "motores/motor_01/temperatura",
                json.dumps(build_temperature_payload(42.0)),
                qos=1,
            ).wait_for_publish(3.0)
            pub._client.publish(
                "motores/motor_01/vibracion",
                json.dumps(build_vibration_payload(0.015, -0.020, 0.998)),
                qos=1,
            ).wait_for_publish(3.0)
            pub._client.publish(
                "motores/motor_01/rpm",
                json.dumps(build_rpm_payload(1750, pulsos=29)),
                qos=1,
            ).wait_for_publish(3.0)
            time.sleep(0.25)

            # Transición a parada real reportada por el sensor Hall (0 RPM, 0 pulsos)
            pub._client.publish(
                "motores/motor_01/rpm",
                json.dumps(build_rpm_payload(0, pulsos=0)),
                qos=1,
            ).wait_for_publish(3.0)
            pub._client.publish(
                "motores/motor_01/vibracion",
                json.dumps(build_vibration_payload(0.015, -0.020, 0.998)),
                qos=1,
            ).wait_for_publish(3.0)

        # Esperar consolidación de motor detenido
        deadline = time.monotonic() + 4.0
        live_stopped: dict[str, Any] = {}
        while time.monotonic() < deadline:
            live_stopped = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/live").json()
            if live_stopped.get("motor_state") == "detenido":
                break
            time.sleep(0.1)

        assert live_stopped["connection_status"] == "online"
        assert live_stopped["motor_state"] == "detenido"
        assert live_stopped["is_stopped"] is True
        assert "0 RPM" in live_stopped["status_message"]

        # Verificar que el evento parada_motor quedó registrado en /api/v1/events
        ev_resp = client.get(
            f"{mqtt_scada_stack.backend_url}/api/v1/events",
            params={"motor_id": "motor_01", "event_type": "parada_motor"},
        ).json()
        ev_items = ev_resp.get("items", ev_resp)
        assert any(e["event_type"] == "parada_motor" for e in ev_items)

        # 2. Detener todo envío MQTT durante > NODE_TIMEOUT_SECONDS (3.5 s) -> Pérdida de comunicación
        time.sleep(4.3)
        live_lost = client.get(f"{mqtt_scada_stack.backend_url}/api/v1/live").json()
        assert live_lost["connection_status"] == "disconnected"
        assert live_lost["motor_state"] == "sin_comunicacion"
        assert live_lost["motor_state"] not in ("apagado", "detenido")
        assert live_lost["data_available"] is False
        assert "Pérdida de comunicación" in live_lost["status_message"]


def test_06_ai_service_strict_anti_fabrication_without_trained_model(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verifica que cuando no existe modelo entrenado y AI_AUTO_TRAIN=false, jamás se inventan probabilidades."""
    from fastapi.testclient import TestClient

    if str(AI_DIR) not in sys.path:
        sys.path.insert(0, str(AI_DIR))
    import app.main as ai_main  # type: ignore[import-not-found]

    missing_joblib = tmp_path / "nonexistent_model.joblib"
    monkeypatch.setenv("AI_AUTO_TRAIN", "false")
    monkeypatch.setenv("MODEL_PATH", str(missing_joblib))
    ai_main.runtime_state.loaded_path = None
    ai_main.runtime_state.bundle = None

    try:
        with TestClient(ai_main.app) as client:
            h = client.get("/health").json()
            assert h["model_loaded"] is False
            assert h["model_validated"] is False

            r = client.post(
                "/api/v1/predict",
                json={
                    "motor_id": "motor_01",
                    "timestamp": "2026-12-09T01:00:00Z",
                    "sensors": {
                        "temperature_c": 42.0,
                        "vibration_mms": 1.4,
                        "vibration_g": 0.15,
                        "rpm": 1750.0,
                    },
                },
            )
            assert r.status_code == 503
            body = r.json()
            assert body["status"] == "model_not_ready"
            assert body["predicted_class"] is None
            assert body["probabilities"] is None
            assert body["confidence"] is None
            assert body["health_score"] is None
    finally:
        monkeypatch.delenv("MODEL_PATH", raising=False)
        monkeypatch.setenv("AI_AUTO_TRAIN", "true")
        ai_main.runtime_state.loaded_path = None
        ai_main.runtime_state.bundle = None

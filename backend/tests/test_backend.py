"""Comprehensive Phase 3 SCADA Backend test suite: real 3-sensor MQTT, gravity removal, FFT, dedup, rpm=0 vs comm loss, honest AI, and CP-04..CP-11."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import sqlite3
import sys
import time
from typing import Any

from fastapi.testclient import TestClient
import httpx
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT_STR := str(BACKEND_ROOT)))

from app.ai_client import AIServiceClient
from app.config import Settings
from app.database import DatabaseManager
from app.main import create_app
from seed import seed_database


class FakeClock:
    """Deterministic controllable monotonic + wall clock for timeout, dedup, thermal rate, and cooldown tests."""

    def __init__(self, initial_wall: float | None = None) -> None:
        self.mono: float = 1000.0
        self.wall: float = (
            initial_wall if initial_wall is not None else (time.time() + 10.0)
        )

    def monotonic(self) -> float:
        return self.mono

    def time(self) -> float:
        return self.wall

    def advance(self, seconds: float) -> None:
        self.mono += seconds
        self.wall += seconds


def make_valid_frame(
    timestamp: str,
    *,
    motor_id: str = "motor-01",
    sequence_id: int = 1001,
    is_buffered: bool = False,
    operating_mode: str = "normal",
    temperature_c: float = 45.2,
    vibration_mms: float = 1.45,
    current_a: float | None = 2.84,
    rpm: float = 1752.0,
    crest_factor: float = 1.62,
    kurtosis: float = 2.98,
    alert_level: str = "normal",
) -> dict[str, Any]:
    vib_g = round(vibration_mms * 0.1103, 4)
    sensors: dict[str, Any] = {
        "temperature_c": temperature_c,
        "vibration_mms": vibration_mms,
        "vibration_g": vib_g,
        "vibration_peak_g": round(vib_g * crest_factor, 4),
        "vibration_crest_factor": crest_factor,
        "vibration_kurtosis": kurtosis,
        "vib_x_g": round(vib_g * 0.62, 4),
        "vib_y_g": round(vib_g * 0.68, 4),
        "vib_z_g": round(0.998 + vib_g * 0.12, 4),
        "rpm": rpm,
    }
    if current_a is not None:
        sensors["current_a"] = current_a
    return {
        "schema_version": "1.0",
        "sequence_id": sequence_id,
        "motor_id": motor_id,
        "timestamp": timestamp,
        "is_buffered": is_buffered,
        "operating_mode": operating_mode,
        "sensors": sensors,
        "local_status": {
            "alert_level": alert_level,
            "led_color": (
                "rojo"
                if alert_level == "critical"
                else ("amarillo" if alert_level == "warning" else "verde")
            ),
            "buzzer_active": alert_level == "critical",
            "relay_cutoff": False,
            "wifi_rssi_dbm": -57,
            "thresholds_version": 1,
        },
    }


@pytest.fixture()
def test_env(tmp_path: Path):
    """Clean Phase 3 environment (`auto_seed_on_startup=False` by default, offline AI -> honest unavailable)."""
    db_file = tmp_path / "test_scada_motors.db"
    outbox_file = tmp_path / "logs" / "notifications_outbox.jsonl"
    clock = FakeClock()

    sim_captured_requests: list[tuple[str, str, Any]] = []

    def sim_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        sim_captured_requests.append((request.method, request.url.path, body))
        if request.url.path == "/status":
            return httpx.Response(
                200,
                json={
                    "motor_id": "motor-01",
                    "running": True,
                    "node_powered": True,
                    "wifi_connected": True,
                    "operating_mode": "normal",
                },
            )
        if request.url.path.startswith("/control/"):
            return httpx.Response(
                200,
                json={"status": "ok", "path": request.url.path, "applied": body},
            )
        return httpx.Response(404, json={"detail": "Not found"})

    sim_client = httpx.AsyncClient(transport=httpx.MockTransport(sim_handler))

    def offline_ai_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(
            "AI service offline in standalone backend test", request=request
        )

    offline_ai_http = httpx.AsyncClient(
        transport=httpx.MockTransport(offline_ai_handler)
    )
    honest_ai_client = AIServiceClient(
        "http://ai-offline.local", http_client=offline_ai_http
    )

    settings = Settings(
        database_url=f"sqlite:///{db_file.as_posix()}",
        ai_service_url="http://ai-offline.local",
        simulator_url="http://simulator.local",
        mqtt_enabled=False,
        node_timeout_seconds=5.0,
        sensor_stale_seconds=10.0,
        watchdog_interval_seconds=60.0,
        notifications_outbox_path=outbox_file,
    )
    assert settings.auto_seed_on_startup is False

    app = create_app(
        settings=settings,
        ai_client=honest_ai_client,
        monotonic_fn=clock.monotonic,
        wall_clock_fn=clock.time,
        simulator_http_client=sim_client,
    )
    with TestClient(app) as client:
        yield {
            "client": client,
            "app": app,
            "clock": clock,
            "outbox": outbox_file,
            "sim_requests": sim_captured_requests,
            "settings": settings,
            "service": app.state.service,
        }


def _send_mqtt(test_env: dict[str, Any], topic: str, payload: dict[str, Any] | bytes) -> tuple[bool, Any]:
    raw = (
        payload
        if isinstance(payload, bytes)
        else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    )
    service = test_env["service"]
    return test_env["client"].portal.call(
        service.mqtt_bridge.process_message_async, topic, raw
    )


def test_clean_startup_no_fake_seed_and_mqtt_status_endpoints(
    test_env: dict[str, Any],
) -> None:
    """Phase 3 Rule: AUTO_SEED_ON_STARTUP defaults to False; /api/v1/mqtt/status & sampling-config work."""
    client: TestClient = test_env["client"]

    health = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert health.status_code == 200
    assert health.headers.get("access-control-allow-origin") == "*"
    h_data = health.json()
    assert h_data["status"] == "ok"
    assert h_data["real_data_active"] is False
    assert h_data["ai_model_validated"] is False

    # History is empty on fresh boot (zero fake simulated rows)
    hist = client.get("/api/v1/history?motor_id=motor_01").json()
    assert hist["total"] == 0
    assert hist["empty_message"] == "Sin registros para los criterios seleccionados"

    # MQTT status endpoint
    mqtt_st = client.get("/api/v1/mqtt/status").json()
    assert mqtt_st["broker_host"] == "localhost"
    assert mqtt_st["broker_port"] == 1883
    assert "motores/+/#" in mqtt_st["subscribed_topics"]
    assert mqtt_st["duplicates_ignored"] == 0
    assert mqtt_st["invalid_json_count"] == 0

    # Sampling config GET & PUT
    samp = client.get("/api/v1/mqtt/sampling-config?motor_id=motor_01").json()
    assert samp["fs_hz"] == 200.0
    assert samp["block_size"] == 64

    upd_samp = client.put(
        "/api/v1/mqtt/sampling-config",
        json={"motor_id": "motor_01", "fs_hz": 400.0, "block_size": 128, "enabled": True},
    )
    assert upd_samp.status_code == 200
    assert upd_samp.json()["fs_hz"] == 400.0
    assert upd_samp.json()["topic"] == "motores/motor_01/config/muestreo"


def test_phase3_real_3sensor_mqtt_gravity_removal_and_fft_block(
    test_env: dict[str, Any],
) -> None:
    """
    Verifies exact per-sensor payloads (`DS18B20`, `ADXL345`, `HALL`), static 1g gravity removal on
    `(0.015, -0.020, 0.998)`, FFT dominant frequency from timed blocks, nullable `current_a`,
    and `motor_01` <-> `motor-01` aliasing.
    """
    client: TestClient = test_env["client"]
    clock: FakeClock = test_env["clock"]

    # 1. Single stationary ADXL345 sample with ~1g static gravity along Z: (0.015, -0.020, 0.998)
    ok_v1, _ = _send_mqtt(
        test_env,
        "motores/motor_01/vibracion",
        {"sensor": "ADXL345", "x": 0.015, "y": -0.020, "z": 0.998, "unidad": "g"},
    )
    assert ok_v1 is True

    # Multiple stationary samples with tiny 1mg jitter around (0.015, -0.020, 0.998)
    for jitter in (0.0005, -0.0005, 0.0003, -0.0003):
        clock.advance(0.25)
        _send_mqtt(
            test_env,
            "motores/motor_01/vibracion",
            {
                "sensor": "ADXL345",
                "x": round(0.015 + jitter, 5),
                "y": round(-0.020 - jitter, 5),
                "z": round(0.998 + jitter, 5),
                "unidad": "g",
            },
        )

    # Query via BOTH motor_01 and motor-01 alias!
    live_stationary = client.get("/api/v1/motors/motor-01/live").json()
    assert live_stationary["real_data_active"] is True
    s_stat = live_stationary["latest_telemetry"]["sensors"]
    # Raw axes preserve exact ADXL345 measurements (z ≈ 0.998 g)
    assert s_stat["vib_z_g"] == pytest.approx(0.998, abs=0.002)
    # Gravity-removed dynamic vibration is ~0 (NOT 1g / 9 mm/s!) -> zero false alarm!
    assert s_stat["vibration_g"] < 0.005
    assert s_stat["vibration_mms"] < 0.05
    assert s_stat["current_a"] is None
    assert live_stationary["latest_telemetry"]["local_status"]["alert_level"] == "normal"

    # Because only 1 of 3 sensors (vibracion) has reported, AI prediction is honestly unavailable
    pred_partial = live_stationary["latest_prediction"]
    assert pred_partial["status"] == "unavailable"
    assert pred_partial["predicted_class"] is None
    assert pred_partial["probabilities"] is None
    assert "Esperando lecturas completas" in pred_partial["diagnostic_status"]

    # 2. Publish DS18B20 temperature & HALL RPM
    clock.advance(0.3)
    ok_t, _ = _send_mqtt(
        test_env,
        "motores/motor_01/temperatura",
        {"sensor": "DS18B20", "temperatura": 28.5, "unidad": "C"},
    )
    clock.advance(0.3)
    ok_r, _ = _send_mqtt(
        test_env,
        "motores/motor_01/rpm",
        {"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"},
    )
    assert ok_t is True and ok_r is True

    # 3. Publish a 64-sample timed vibration block at fs=200 Hz with a 30.0 Hz dynamic oscillation on X/Y + 0.998g static Z
    clock.advance(0.4)
    fs_hz = 200.0
    freq_target_hz = 30.0
    muestras = []
    for n in range(64):
        t_s = n / fs_hz
        muestras.append(
            {
                "t_ms": round(t_s * 1000.0, 2),
                "x": round(0.015 + 0.35 * math.sin(2.0 * math.pi * freq_target_hz * t_s), 5),
                "y": round(-0.020 + 0.25 * math.cos(2.0 * math.pi * freq_target_hz * t_s), 5),
                "z": round(0.998 + 0.04 * math.sin(2.0 * math.pi * freq_target_hz * t_s), 5),
            }
        )
    ok_blk, _ = _send_mqtt(
        test_env,
        "motores/motor_01/vibracion/bloque",
        {"sensor": "ADXL345", "unidad": "g", "fs_hz": fs_hz, "muestras": muestras},
    )
    assert ok_blk is True

    live_full = client.get("/api/v1/live").json()
    assert live_full["connection_status"] == "online"
    assert live_full["motor_state"] == "encendido"
    assert live_full["is_stopped"] is False
    assert live_full["sensor_status"]["temperatura"]["status"] == "online"
    assert live_full["sensor_status"]["vibracion"]["status"] == "online"
    assert live_full["sensor_status"]["rpm"]["status"] == "online"

    sensors_full = live_full["latest_telemetry"]["sensors"]
    assert sensors_full["temperature_c"] == pytest.approx(28.5, abs=0.01)
    assert sensors_full["rpm"] == pytest.approx(1750.0, abs=0.1)
    assert sensors_full["pulsos"] == 29
    assert sensors_full["current_a"] is None
    assert sensors_full["vibration_g"] == pytest.approx(0.305, abs=0.04)
    assert sensors_full["vibration_std_g"] > 0.25
    assert sensors_full["vibration_dominant_freq_hz"] == pytest.approx(30.0, abs=1.5)
    assert live_full["rpm_correlations"]["temp_per_1000_rpm"] == pytest.approx(16.29, abs=0.1)

    # Simulator frames MUST be ignored while real MQTT data is active!
    sim_attempt = client.post(
        "/api/v1/telemetry",
        json=make_valid_frame(
            timestamp="2026-12-09T10:00:00.100Z",
            temperature_c=84.0,
            current_a=9.5,
        ),
    ).json()
    assert sim_attempt["status"] == "ignored_while_real_data_active"
    assert client.get("/api/v1/live").json()["latest_telemetry"]["sensors"]["current_a"] is None


def test_phase3_mqtt_deduplication_and_corrupt_json_handling(
    test_env: dict[str, Any],
) -> None:
    """Verifies <200ms identical-payload dedup, explicit msg_id dedup, and corrupt MQTT JSON rejection."""
    client: TestClient = test_env["client"]
    clock: FakeClock = test_env["clock"]

    payload = {"sensor": "DS18B20", "temperatura": 31.4, "unidad": "C"}
    ok1, res1 = _send_mqtt(test_env, "motores/motor_01/temperatura", payload)
    assert ok1 is True and res1["duplicate_ignored"] is False

    # Re-delivery 50 ms later (< 200 ms dedup window) -> ignored as duplicate!
    clock.advance(0.05)
    ok2, res2 = _send_mqtt(test_env, "motores/motor_01/temperatura", payload)
    assert ok2 is True and res2["duplicate_ignored"] is True

    # Periodic reading 1.0 s later (>= 200 ms) -> accepted normally!
    clock.advance(1.0)
    ok3, res3 = _send_mqtt(test_env, "motores/motor_01/temperatura", payload)
    assert ok3 is True and res3["duplicate_ignored"] is False

    # Explicit msg_id duplicate even after 5 s -> ignored as duplicate!
    clock.advance(1.0)
    ok4, res4 = _send_mqtt(
        test_env,
        "motores/motor_01/rpm",
        {"sensor": "HALL", "rpm": 1740, "pulsos": 29, "unidad": "RPM", "msg_id": "pkt-99"},
    )
    clock.advance(2.0)
    ok5, res5 = _send_mqtt(
        test_env,
        "motores/motor_01/rpm",
        {"sensor": "HALL", "rpm": 1740, "pulsos": 29, "unidad": "RPM", "msg_id": "pkt-99"},
    )
    assert res4["duplicate_ignored"] is False
    assert res5["duplicate_ignored"] is True

    # Invalid MQTT payloads (corrupt JSON, negative RPM, out-of-range accelerometer 50g, bad unit)
    bad_mqtt = [
        ("motores/motor_01/temperatura", b"{corrupt_json"),
        ("motores/motor_01/temperatura", {"sensor": "DS18B20", "temperatura": 250.0, "unidad": "C"}),
        ("motores/motor_01/vibracion", {"sensor": "ADXL345", "x": 45.0, "y": 0.0, "z": 1.0, "unidad": "g"}),
        ("motores/motor_01/rpm", {"sensor": "HALL", "rpm": -10, "pulsos": 5, "unidad": "RPM"}),
        ("motores/motor_01/rpm", {"sensor": "HALL", "rpm": 1500, "pulsos": -2, "unidad": "RPM"}),
    ]
    for topic, bad_p in bad_mqtt:
        ok_bad, _ = _send_mqtt(test_env, topic, bad_p)
        assert ok_bad is False

    mqtt_st = client.get("/api/v1/mqtt/status").json()
    assert mqtt_st["duplicates_ignored"] == 2
    assert mqtt_st["invalid_json_count"] == 5


def test_phase3_rpm_zero_stopped_vs_esp32_communication_loss_and_events(
    test_env: dict[str, Any],
) -> None:
    """
    CRITICAL Phase 3 Rule:
    - ESP32 online + RPM == 0 -> motor_state == 'detenido', is_stopped == True, logs 'parada_motor'.
    - >5s without messages -> motor_state == 'sin_comunicacion' (NEVER 'apagado'!), is_stopped is None,
      logs 'perdida_comunicacion_esp32'.
    - Rapid thermal rise -> abnormal_temp_rise == True, logs 'aumento_termico_anormal'.
    """
    client: TestClient = test_env["client"]
    clock: FakeClock = test_env["clock"]
    service = test_env["service"]

    # Running at 1750 RPM, 30.0 °C
    _send_mqtt(
        test_env,
        "motores/motor_01/temperatura",
        {"sensor": "DS18B20", "temperatura": 30.0, "unidad": "C"},
    )
    _send_mqtt(
        test_env,
        "motores/motor_01/vibracion",
        {"sensor": "ADXL345", "x": 0.012, "y": -0.018, "z": 0.999, "unidad": "g"},
    )
    _send_mqtt(
        test_env,
        "motores/motor_01/rpm",
        {"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"},
    )
    assert client.get("/api/v1/live").json()["motor_state"] == "encendido"

    # Transition to 0 RPM while ESP32 remains online -> 'detenido'
    clock.advance(1.0)
    _send_mqtt(
        test_env,
        "motores/motor_01/rpm",
        {"sensor": "HALL", "rpm": 0, "pulsos": 0, "unidad": "RPM"},
    )
    live_stopped = client.get("/api/v1/live").json()
    assert live_stopped["connection_status"] == "online"
    assert live_stopped["motor_state"] == "detenido"
    assert live_stopped["is_stopped"] is True
    assert live_stopped["data_available"] is True

    # Rapid abnormal thermal surge (+4.5 °C in 15 seconds = +18 °C/min while stopped!)
    clock.advance(15.0)
    # Keep sensor fresh within timeout
    _send_mqtt(
        test_env,
        "motores/motor_01/temperatura",
        {"sensor": "DS18B20", "temperatura": 34.5, "unidad": "C"},
    )
    live_surge = client.get("/api/v1/live").json()
    assert live_surge["abnormal_temp_rise"] is True
    assert live_surge["temperature_rate_c_per_min"] >= 15.0
    assert live_surge["rpm_correlations"]["heating_while_stopped"] is True

    # Now simulate ESP32 communication loss (> 5.0 s silence)
    with client.websocket_connect("/ws/telemetry") as ws:
        _ = ws.receive_json()  # initial snapshot
        clock.advance(5.4)
        client.portal.call(service.watchdog_tick)
        evt_msg = ws.receive_json()
        # Watchdog emits motor_event followed by node_status
        msgs = [evt_msg]
        if evt_msg["type"] == "motor_event":
            msgs.append(ws.receive_json())
        node_msgs = [m for m in msgs if m["type"] == "node_status"]
        assert len(node_msgs) == 1
        assert node_msgs[0]["connection_status"] == "disconnected"
        assert node_msgs[0]["motor_state"] == "sin_comunicacion"
        assert node_msgs[0]["is_stopped"] is None
        assert "desconocido" in node_msgs[0]["status_message"].lower()

    live_lost = client.get("/api/v1/live").json()
    assert live_lost["motor_state"] == "sin_comunicacion"
    assert live_lost["data_available"] is False

    # Verify motor_events endpoint recorded parada_motor, aumento_termico_anormal, calentamiento_motor_detenido, perdida_comunicacion_esp32
    events = client.get("/api/v1/events?motor_id=motor_01&limit=50").json()
    ev_types = {e["event_type"] for e in events["items"]}
    assert {
        "parada_motor",
        "aumento_termico_anormal",
        "calentamiento_motor_detenido",
        "perdida_comunicacion_esp32",
    }.issubset(ev_types)


def test_phase3_honest_ai_no_fabrication_and_validated_3sensor_inference(
    tmp_path: Path,
) -> None:
    """
    CRITICAL Phase 3 Rule:
    - Never invent probabilities when AI returns model_not_ready (503 / model_validated=false) or <3 sensors report.
    - When all 3 real MQTT sensors report and AI model IS validated, pass current_a=None and expose real prediction.
    """
    clock = FakeClock()
    ai_state = {"validated": False}
    captured_ai_payloads: list[dict[str, Any]] = []

    def ai_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(
                200,
                json={
                    "status": "ok",
                    "model_loaded": ai_state["validated"],
                    "model_validated": ai_state["validated"],
                },
            )
        body = json.loads(request.content.decode("utf-8"))
        captured_ai_payloads.append(body)
        if not ai_state["validated"]:
            return httpx.Response(
                503,
                json={
                    "status": "model_not_ready",
                    "model_validated": False,
                    "diagnostic_status": "Modelo de IA no entrenado o no validado",
                    "predicted_class": None,
                    "probabilities": None,
                },
            )
        return httpx.Response(
            200,
            json={
                "motor_id": body["motor_id"],
                "timestamp": body["timestamp"],
                "status": "ok",
                "model_validated": True,
                "model_mode": "3_sensors_mqtt",
                "is_anomaly": True,
                "anomaly_score": 0.78,
                "predicted_class": "desbalance",
                "predicted_label": "Desbalance Mecánico",
                "confidence": 93.4,
                "probabilities": {
                    "normal": 2.6,
                    "desbalance": 93.4,
                    "sobrecalentamiento": 1.2,
                    "sobrecarga": 1.1,
                    "desgaste_rodamiento": 1.7,
                },
                "health_score": 68.5,
                "health_status": "amarillo",
                "rul_hours_estimate": 290,
                "trend": "preventivo",
                "recommendation": "Verificar balanceo dinámico del rotor.",
                "inference_latency_ms": 7.1,
            },
        )

    ai_http = httpx.AsyncClient(transport=httpx.MockTransport(ai_handler))
    ai_client = AIServiceClient("http://ai-3vars.local", http_client=ai_http)
    cfg = Settings(
        database_url=f"sqlite:///{(tmp_path / 'honest_ai.db').as_posix()}",
        mqtt_enabled=False,
        notifications_outbox_path=tmp_path / "outbox_ai.jsonl",
    )
    app = create_app(
        settings=cfg,
        ai_client=ai_client,
        monotonic_fn=clock.monotonic,
        wall_clock_fn=clock.time,
    )

    with TestClient(app) as client:
        svc = app.state.service
        # 1. Send all 3 sensors while model_validated == False -> NO fabricated probabilities!
        client.portal.call(
            svc.mqtt_bridge.process_message_async,
            "motores/motor_01/temperatura",
            b'{"sensor":"DS18B20","temperatura":49.2,"unidad":"C"}',
        )
        client.portal.call(
            svc.mqtt_bridge.process_message_async,
            "motores/motor_01/vibracion",
            b'{"sensor":"ADXL345","x":0.015,"y":-0.020,"z":0.998,"unidad":"g"}',
        )
        client.portal.call(
            svc.mqtt_bridge.process_message_async,
            "motores/motor_01/rpm",
            b'{"sensor":"HALL","rpm":1730,"pulsos":29,"unidad":"RPM"}',
        )

        assert len(captured_ai_payloads) == 1
        assert captured_ai_payloads[0]["sensors"]["current_a"] is None

        live_unready = client.get("/api/v1/live").json()
        assert live_unready["latest_prediction"]["status"] == "unavailable"
        assert live_unready["latest_prediction"]["predicted_class"] is None
        assert live_unready["latest_prediction"]["probabilities"] is None
        assert live_unready["latest_prediction"]["health_score"] is None

        # 2. Enable validated 3-sensor AI model and send next vibration reading
        ai_state["validated"] = True
        clock.advance(0.5)
        client.portal.call(
            svc.mqtt_bridge.process_message_async,
            "motores/motor_01/vibracion",
            b'{"sensor":"ADXL345","x":0.62,"y":-0.58,"z":1.02,"unidad":"g"}',
        )

        live_ready = client.get("/api/v1/live").json()
        pred = live_ready["latest_prediction"]
        assert pred["status"] == "ok"
        assert pred["model_validated"] is True
        assert pred["is_anomaly"] is True
        assert pred["predicted_class"] == "desbalance"
        assert pred["confidence"] == 93.4
        assert pred["health_status"] == "amarillo"

        events = client.get("/api/v1/events?motor_id=motor_01").json()
        assert any(e["event_type"] == "anomalia_ia" for e in events["items"])


def test_cp04_cp05_cp08_cp09_cp10_quality_gates_and_sqlite_migration(
    test_env: dict[str, Any], tmp_path: Path
) -> None:
    """Verifies corrupt rejection (CP-04), 32m batch dedup (CP-05), CSV/filters (CP-08), thresholds (CP-09), cooldown (CP-10), and legacy SQLite migration."""
    client: TestClient = test_env["client"]
    clock: FakeClock = test_env["clock"]
    outbox: Path = test_env["outbox"]

    # CP-04: Corrupt REST frames return 422 and increment rejected_corrupt_frames
    for bad in (
        "{truncated",
        {"motor_id": "", "timestamp": "2026-12-09T00:00:00Z", "sensors": {}},
        '{"motor_id":"motor-01","timestamp":"2026-12-09T00:00:01Z","sensors":{"temperature_c":NaN,"vibration_mms":1.2,"rpm":1750}}',
    ):
        resp = (
            client.post(
                "/api/v1/telemetry",
                content=bad.encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            if isinstance(bad, str)
            else client.post("/api/v1/telemetry", json=bad)
        )
        assert resp.status_code == 422
    assert client.get("/health").json()["rejected_corrupt_frames"] == 3

    # CP-05: 32-minute offline batch (1,920 frames) chronological ordering + dedup in < 1.5s
    base_dt = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
    frames_32m = [
        make_valid_frame(
            timestamp=(base_dt + timedelta(seconds=s)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            sequence_id=s,
            is_buffered=True,
            current_a=None,
            temperature_c=74.5,
            alert_level="critical",
        )
        for s in range(1920)
    ]
    t0 = time.perf_counter()
    b_res = client.post(
        "/api/v1/telemetry/batch",
        json={"motor_id": "motor_01", "frames": list(reversed(frames_32m)) + frames_32m[:5]},
    )
    assert b_res.status_code == 200
    assert (time.perf_counter() - t0) < 1.5
    assert b_res.json() == {
        "status": "ok",
        "received": 1925,
        "inserted": 1920,
        "duplicates_ignored": 5,
    }

    # CP-08: CSV export preserves exact 12 headers and renders empty string for null current_a
    csv_resp = client.get(
        "/api/v1/history/export.csv",
        params={
            "motor_id": "motor-01",
            "start_date": "2026-12-09T12:00:00Z",
            "end_date": "2026-12-09T12:00:09Z",
        },
    )
    assert csv_resp.status_code == 200
    csv_lines = csv_resp.text.strip().splitlines()
    assert (
        csv_lines[0]
        == "timestamp_iso,motor_id,temperature_c,vibration_mms,vibration_g,current_a,rpm,alert_level,predicted_class,confidence_pct,health_score_pct,is_buffered"
    )
    assert len(csv_lines) == 11

    # CP-09: Threshold validation (422 in Spanish) & version increment
    bad_th = client.put(
        "/api/v1/thresholds",
        json={
            "motor_id": "motor_01",
            "thresholds": {
                "temperature_c": {"warning": 75.0, "critical": 65.0},
                "vibration_mms": {"warning": 4.5, "critical": 7.1},
                "rpm": {"warning": 1950.0, "critical": 2200.0},
            },
        },
    )
    assert bad_th.status_code == 422
    assert "estrictamente mayor" in bad_th.json()["detail"]

    ok_th = client.put(
        "/api/v1/thresholds",
        json={
            "motor_id": "motor_01",
            "thresholds": {
                "temperature_c": {"warning": 58.0, "critical": 70.0},
                "vibration_mms": {"warning": 4.2, "critical": 6.8},
                "rpm": {"warning": 1900.0, "critical": 2150.0},
            },
        },
    )
    assert ok_th.status_code == 200
    assert ok_th.json()["version"] == 2

    # CP-10: Anti-spam remote notification cooldown on real MQTT overheating
    _send_mqtt(
        test_env,
        "motores/motor_01/temperatura",
        {"sensor": "DS18B20", "temperatura": 76.5, "unidad": "C"},
    )
    clock.advance(10.0)
    _send_mqtt(
        test_env,
        "motores/motor_01/temperatura",
        {"sensor": "DS18B20", "temperatura": 77.1, "unidad": "C"},
    )
    assert outbox.exists()
    assert len(outbox.read_text(encoding="utf-8").splitlines()) == 1
    notifs = client.get("/api/v1/notifications?motor_id=motor_01").json()
    assert notifs["sent_count"] == 1
    assert notifs["suppressed_count"] == 1

    # Explicit seed.py & legacy SQLite NOT NULL migration verification (CP-11)
    legacy_db = tmp_path / "legacy_phase1.db"
    conn = sqlite3.connect(legacy_db)
    conn.execute(
        "CREATE TABLE telemetry_records (id INTEGER PRIMARY KEY, motor_id TEXT NOT NULL, timestamp_iso TEXT NOT NULL, timestamp_epoch REAL NOT NULL, date_day TEXT NOT NULL, temperature_c REAL NOT NULL, vibration_mms REAL NOT NULL, vibration_g REAL NOT NULL, vibration_peak_g REAL NOT NULL, vibration_crest_factor REAL NOT NULL, vibration_kurtosis REAL NOT NULL, vib_x_g REAL NOT NULL, vib_y_g REAL NOT NULL, vib_z_g REAL NOT NULL, current_a REAL NOT NULL, rpm REAL NOT NULL, alert_level TEXT NOT NULL, led_color TEXT NOT NULL, buzzer_active BOOLEAN NOT NULL, relay_cutoff BOOLEAN NOT NULL, wifi_rssi_dbm INTEGER NOT NULL, thresholds_version INTEGER NOT NULL, predicted_class TEXT NOT NULL, predicted_label TEXT NOT NULL, confidence_pct REAL NOT NULL, probabilities_json TEXT NOT NULL, health_score_pct REAL NOT NULL, health_band TEXT NOT NULL, rul_hours_estimate INTEGER NOT NULL, recommendation TEXT NOT NULL, is_buffered BOOLEAN NOT NULL, operating_mode TEXT NOT NULL, created_at_iso TEXT NOT NULL);"
    )
    conn.commit()
    conn.close()

    migrated_mgr = DatabaseManager(f"sqlite:///{legacy_db.as_posix()}")
    migrated_mgr.create_tables()
    with migrated_mgr.session_factory() as s_mig:
        seeded = seed_database(s_mig, force=True)
        assert seeded["seeded_telemetry"] >= 288
    migrated_mgr.dispose()

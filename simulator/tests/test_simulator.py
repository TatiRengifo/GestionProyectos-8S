"""
Comprehensive Automated Test Suite for the ESP32 Digital Twin & Control API (`simulator/tests/test_simulator.py`)
=================================================================================================================
Covers:
- `contracts/schemas.md` §3.1, §3.2, §5.1, §5.4 contract compliance
- All 5 operating modes (`normal`, `desbalance`, `sobrecalentamiento`, `sobrecarga`, `desgaste_rodamiento`)
- `CP-03` (`HU-02`, `MQ-02`): Autonomous local alert state (`verde|amarillo|rojo`, buzzer, relay) with Wi-Fi OFF
- `CP-04` (`R05`): Injection of 10 malformed / NaN / Infinity / incomplete frames without crashing
- `CP-05` (`HU-08`, `MQ-03`): Persistent `LittleFS` circular buffer (`>= 3,600` capacity, `32 min = 1,920` frames)
  and strict chronological batch resynchronization upon Wi-Fi reconnect with zero loss/duplicates
- `CP-07` (`HU-01`): Node power cutoff (`powered=false`) halting all telemetry transmission
- `CP-09` (`HU-05`, `MQ-07`): Dynamic threshold validation (`HTTP 422` on out-of-range or `critical <= warning`),
  `< 1 s` in-memory application, and periodic `< 5 s` sync from `GET /api/v1/thresholds`
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import httpx
import pytest

from simulator.app import create_app
from simulator.cli import format_status_banner
from simulator.twin import (
    LittleFSCircularBuffer,
    MotorDigitalTwin,
    VALID_OPERATING_MODES,
    parse_utc_iso,
)


class MockBackendRecorder:
    """In-memory mock of Backend (`http://localhost:8000`) recording telemetry, batches, and thresholds."""

    def __init__(self) -> None:
        self.single_frames: list[dict[str, Any]] = []
        self.corrupt_payloads: list[bytes] = []
        self.batch_calls: list[dict[str, Any]] = []
        self.flushed_frames: list[dict[str, Any]] = []
        self.backend_online: bool = True
        self.thresholds_payload: dict[str, Any] = {
            "motor_id": "motor-01",
            "version": 1,
            "thresholds": {
                "temperature_c": {"warning": 60.0, "critical": 72.0},
                "vibration_mms": {"warning": 4.5, "critical": 7.1},
                "current_a": {"warning": 5.5, "critical": 7.5},
                "rpm": {"warning": 1950.0, "critical": 2200.0},
            },
        }

    def handler(self, request: httpx.Request) -> httpx.Response:
        if not self.backend_online:
            raise httpx.ConnectError("Simulated backend down", request=request)

        path = request.url.path
        if path == "/api/v1/telemetry" and request.method == "POST":
            raw = request.content
            try:
                body = json.loads(raw.decode("utf-8"), parse_constant=self._reject_non_finite)
            except Exception:
                self.corrupt_payloads.append(raw)
                return httpx.Response(422, json={"detail": "Invalid JSON or NaN/Infinity"})

            if not self._is_valid_telemetry_frame(body):
                self.corrupt_payloads.append(raw)
                return httpx.Response(422, json={"detail": "Schema or bounds validation failed"})

            self.single_frames.append(body)
            return httpx.Response(200, json={"status": "accepted", "duplicate_ignored": False})

        if path == "/api/v1/telemetry/batch" and request.method == "POST":
            body = json.loads(request.content.decode("utf-8"))
            self.batch_calls.append(body)
            frames = body.get("frames", [])
            self.flushed_frames.extend(frames)
            return httpx.Response(
                200,
                json={
                    "status": "ok",
                    "received": len(frames),
                    "inserted": len(frames),
                    "duplicates_ignored": 0,
                },
            )

        if path == "/api/v1/thresholds" and request.method == "GET":
            return httpx.Response(200, json=self.thresholds_payload)

        return httpx.Response(404, json={"detail": "Not found"})

    @staticmethod
    def _reject_non_finite(token: str) -> Any:
        raise ValueError(f"Non-finite JSON constant disallowed: {token}")

    @staticmethod
    def _is_valid_telemetry_frame(body: Any) -> bool:
        if not isinstance(body, dict):
            return False
        motor_id = body.get("motor_id")
        ts = body.get("timestamp")
        sensors = body.get("sensors")
        if not isinstance(motor_id, str) or not motor_id.strip():
            return False
        if not isinstance(ts, str):
            return False
        try:
            parse_utc_iso(ts)
        except Exception:
            return False
        if not isinstance(sensors, dict):
            return False
        bounds = {
            "temperature_c": (-20.0, 150.0),
            "vibration_mms": (0.0, 100.0),
            "current_a": (0.0, 50.0),
            "rpm": (0.0, 10000.0),
        }
        for key, (lo, hi) in bounds.items():
            val = sensors.get(key)
            if val is None or isinstance(val, bool) or not isinstance(val, (int, float)):
                return False
            if not math.isfinite(float(val)) or float(val) < lo or float(val) > hi:
                return False
        return True


@pytest.fixture
def sim_env(tmp_path: Path):
    recorder = MockBackendRecorder()
    transport = httpx.MockTransport(recorder.handler)
    mock_http = httpx.AsyncClient(transport=transport, base_url="http://localhost:8000")
    buffer_file = tmp_path / "buffer" / "littlefs_ring.jsonl"

    twin = MotorDigitalTwin(
        motor_id="motor-01",
        backend_url="http://localhost:8000",
        mqtt_enabled=False,
        publish_interval_sec=0.5,
        buffer_path=buffer_file,
        buffer_capacity=3600,
        rng_seed=42,
        http_client=mock_http,
    )
    app = create_app(twin=twin, spawn_background_loops=False)
    with TestClient(app) as client:
        yield client, twin, recorder, buffer_file


def test_status_and_canonical_telemetry_contract(sim_env) -> None:
    """Verify `GET /status`, `/health`, CORS `*`, and exact `contracts/schemas.md` §5.1 & §5.4 fields."""
    client, _twin, _recorder, _buf = sim_env

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    res = client.get("/status", headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") in ("*", "http://localhost:5173")

    status = res.json()
    expected_top_keys = {
        "motor_id",
        "running",
        "node_powered",
        "wifi_connected",
        "operating_mode",
        "publish_interval_sec",
        "sequence_id",
        "buffered_frames_count",
        "buffer_capacity_frames",
        "batches_flushed",
        "last_telemetry",
        "local_status",
        "active_thresholds",
    }
    assert expected_top_keys.issubset(status.keys())
    assert status["motor_id"] == "motor-01"
    assert status["buffer_capacity_frames"] == 3600

    frame = status["last_telemetry"]
    assert frame["schema_version"] == "1.0"
    assert frame["motor_id"] == "motor-01"
    assert frame["is_buffered"] is False
    parse_utc_iso(frame["timestamp"])

    sensor_keys = {
        "temperature_c",
        "vibration_mms",
        "vibration_g",
        "vibration_peak_g",
        "vibration_crest_factor",
        "vibration_kurtosis",
        "vib_x_g",
        "vib_y_g",
        "vib_z_g",
        "current_a",
        "rpm",
    }
    assert sensor_keys == set(frame["sensors"].keys())

    banner = format_status_banner(status)
    assert "motor-01" in banner
    assert "VERDE" in banner


def test_all_five_operating_modes_match_physical_profiles(sim_env) -> None:
    """Verify hot-switching across all 5 official modes and physical ranges in `contracts/schemas.md` §3.1."""
    client, _twin, recorder, _buf = sim_env

    envelopes = {
        "normal": {
            "temperature_c": (38.0, 52.0),
            "vibration_mms": (0.8, 2.2),
            "current_a": (2.0, 3.8),
            "rpm": (1720.0, 1780.0),
        },
        "desbalance": {
            "temperature_c": (44.0, 58.0),
            "vibration_mms": (4.8, 9.5),
            "current_a": (3.0, 4.6),
            "rpm": (1680.0, 1750.0),
        },
        "sobrecalentamiento": {
            "temperature_c": (68.0, 84.0),
            "vibration_mms": (1.5, 3.6),
            "current_a": (3.2, 5.2),
            "rpm": (1660.0, 1745.0),
        },
        "sobrecarga": {
            "temperature_c": (56.0, 72.0),
            "vibration_mms": (2.8, 5.2),
            "current_a": (6.2, 9.6),
            "rpm": (1380.0, 1610.0),
        },
        "desgaste_rodamiento": {
            "temperature_c": (52.0, 67.0),
            "vibration_mms": (3.8, 8.2),
            "vibration_peak_g": (1.8, 3.6),
            "vibration_crest_factor": (2.8, 4.8),
            "vibration_kurtosis": (4.5, 9.0),
            "current_a": (3.1, 4.8),
            "rpm": (1670.0, 1740.0),
        },
    }

    for mode in VALID_OPERATING_MODES:
        resp = client.post("/control/mode", json={"mode": mode})
        assert resp.status_code == 200
        body = resp.json()
        assert body["operating_mode"] == mode
        sensors = body["last_telemetry"]["sensors"]
        for field, (lo, hi) in envelopes[mode].items():
            assert lo <= sensors[field] <= hi, f"{mode}.{field}={sensors[field]} outside [{lo}, {hi}]"

    assert len(recorder.single_frames) == len(VALID_OPERATING_MODES)

    # Reject unknown mode with HTTP 422
    bad = client.post("/control/mode", json={"mode": "modo_inexistente"})
    assert bad.status_code == 422


def test_cp03_autonomous_local_alerts_with_wifi_disconnected(sim_env) -> None:
    """
    `CP-03` / `HU-02`: Local LED (`verde|amarillo|rojo`), buzzer, and relay cutoff
    must react immediately (`< 1 s`) even when `wifi_connected == False`.
    """
    client, _twin, recorder, _buf = sim_env

    # Cut Wi-Fi completely
    off_res = client.post("/control/wifi", json={"connected": False})
    assert off_res.status_code == 200
    assert off_res.json()["wifi_connected"] is False
    sent_before = len(recorder.single_frames)

    # 1. Normal mode while offline -> verde, no buzzer, no relay cutoff
    st_norm = client.post("/control/mode", json={"mode": "normal"}).json()["local_status"]
    assert st_norm["alert_level"] == "normal"
    assert st_norm["led_color"] == "verde"
    assert st_norm["buzzer_active"] is False
    assert st_norm["relay_cutoff"] is False

    # 2. Warning state while offline -> amarillo, no buzzer
    # Set temperature warning=40, critical=80 so ~45 °C normal reading enters warning zone
    th_warn = {
        "version": 2,
        "thresholds": {
            "temperature_c": {"warning": 40.0, "critical": 80.0},
            "vibration_mms": {"warning": 4.5, "critical": 7.1},
            "current_a": {"warning": 5.5, "critical": 7.5},
            "rpm": {"warning": 1950.0, "critical": 2200.0},
        },
    }
    st_warn = client.post("/control/thresholds", json=th_warn).json()["local_status"]
    assert st_warn["alert_level"] == "warning"
    assert st_warn["led_color"] == "amarillo"
    assert st_warn["buzzer_active"] is False
    assert st_warn["relay_cutoff"] is False

    # 3. Critical state while offline -> rojo + active buzzer + optocoupled relay cutoff
    st_crit = client.post("/control/mode", json={"mode": "sobrecarga"}).json()["local_status"]
    assert st_crit["alert_level"] == "critical"
    assert st_crit["led_color"] == "rojo"
    assert st_crit["buzzer_active"] is True
    assert st_crit["relay_cutoff"] is True

    # Confirm zero live HTTP frames were transmitted while Wi-Fi was disconnected
    assert len(recorder.single_frames) == sent_before


def test_cp05_offline_32min_burst_persistence_and_chronological_resync(sim_env) -> None:
    """
    `CP-05` / `HU-08` / `MQ-03`:
    - Generate 32 minutes (`1,920` frames >= `1,800` min) while Wi-Fi is disconnected.
    - Verify persistence in `littlefs_ring.jsonl` on disk across reload.
    - Reconnect Wi-Fi and verify strict chronological flush (`0%` loss, `0` duplicates, `is_buffered=True`).
    """
    client, _twin, recorder, buffer_file = sim_env

    client.post("/control/wifi", json={"connected": False})
    burst_res = client.post(
        "/control/simulate-offline-burst",
        json={
            "duration_minutes": 32,
            "sample_every_sec": 1,
            "mode": "sobrecalentamiento",
            "auto_flush": False,
        },
    )
    assert burst_res.status_code == 200
    bdata = burst_res.json()
    assert bdata["generated_frames"] == 1920
    assert bdata["persisted_to_littlefs"] is True
    assert bdata["buffered_frames_count"] == 1920
    assert len(recorder.flushed_frames) == 0

    # Verify disk file actually contains 1,920 valid JSONL lines and survives a cold reload
    reloaded = LittleFSCircularBuffer(file_path=buffer_file, capacity=3600)
    assert len(reloaded) == 1920

    # Reconnect Wi-Fi -> automatic chronological batch resync before resuming live frames
    reconn = client.post("/control/wifi", json={"connected": True})
    assert reconn.status_code == 200
    rdata = reconn.json()
    assert rdata["wifi_connected"] is True
    assert rdata["buffered_frames_count"] == 0
    assert rdata["flushed_on_reconnect"] == 1920
    assert rdata["batches_flushed"] >= 1

    assert len(recorder.flushed_frames) == 1920
    timestamps = [f["timestamp"] for f in recorder.flushed_frames]
    parsed_dts = [parse_utc_iso(ts) for ts in timestamps]
    assert parsed_dts == sorted(parsed_dts), "Buffered frames must replay in strict chronological order"
    assert len(set(timestamps)) == 1920, "Buffered frames must not contain duplicate timestamps"
    assert all(f["is_buffered"] is True for f in recorder.flushed_frames)


def test_littlefs_ring_buffer_wraps_cleanly_at_capacity(tmp_path: Path) -> None:
    """Verify ring buffer evicts oldest entries cleanly if outage exceeds full 60-min (3,600-frame) capacity."""
    ring_path = tmp_path / "wrap_ring.jsonl"
    ring = LittleFSCircularBuffer(file_path=ring_path, capacity=1800)

    frames = [
        {
            "sequence_id": i + 1,
            "motor_id": "motor-01",
            "timestamp": f"2026-12-05T12:{(i // 60) % 60:02d}:{i % 60:02d}.{i // 3600:03d}Z",
            "is_buffered": True,
        }
        for i in range(1850)
    ]
    # Sort timestamps properly across 1850 seconds
    from datetime import datetime, timedelta, timezone

    t0 = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)
    for i, f in enumerate(frames):
        f["timestamp"] = (t0 + timedelta(seconds=i)).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    count = ring.push_many(frames)
    assert count == 1800
    snap = ring.snapshot_all()
    assert snap[0]["sequence_id"] == 51
    assert snap[-1]["sequence_id"] == 1850


@pytest.mark.asyncio
async def test_cp07_power_cutoff_stops_all_transmission(sim_env) -> None:
    """`CP-07`: When `powered=false`, `step_once()` emits nothing so backend triggers 5s timeout."""
    client, twin, recorder, _buf = sim_env

    res_off = client.post("/control/power", json={"powered": False})
    assert res_off.status_code == 200
    assert res_off.json()["node_powered"] is False

    before = len(recorder.single_frames)
    for _ in range(6):
        emitted = await twin.step_once()
        assert emitted is None
    assert len(recorder.single_frames) == before

    res_on = client.post("/control/power", json={"powered": True})
    assert res_on.status_code == 200
    assert res_on.json()["node_powered"] is True
    emitted_live = await twin.step_once()
    assert emitted_live is not None
    assert len(recorder.single_frames) == before + 1


def test_cp04_inject_ten_corrupt_frames(sim_env) -> None:
    """`CP-04`: Inject 10 corrupt/NaN/Infinity/incomplete frames; backend rejects with 422, simulator stays healthy."""
    client, _twin, recorder, _buf = sim_env

    resp = client.post("/control/inject-corrupt", json={"count": 10})
    assert resp.status_code == 200
    data = resp.json()
    assert data["injected_count"] == 10
    assert data["backend_rejected_4xx"] == 10
    assert len(recorder.corrupt_payloads) == 10

    # Simulator continues operating normally immediately afterward
    ok_status = client.get("/status")
    assert ok_status.status_code == 200
    assert ok_status.json()["corrupt_frames_injected"] == 10


@pytest.mark.asyncio
async def test_cp09_dynamic_thresholds_validation_and_periodic_sync(sim_env) -> None:
    """
    `CP-09` / `HU-05` / `MQ-07`:
    - Reject out-of-bounds physical values and `critical <= warning` with HTTP 422.
    - Apply valid thresholds in `< 1 s` without reboot and sync via `GET /api/v1/thresholds`.
    """
    client, twin, recorder, _buf = sim_env

    # 1. Invalid: critical <= warning
    inverted = {
        "thresholds": {
            "temperature_c": {"warning": 75.0, "critical": 65.0},
            "vibration_mms": {"warning": 4.5, "critical": 7.1},
            "current_a": {"warning": 5.5, "critical": 7.5},
            "rpm": {"warning": 1950.0, "critical": 2200.0},
        }
    }
    r_inv = client.post("/control/thresholds", json=inverted)
    assert r_inv.status_code == 422
    assert "estrictamente mayor" in r_inv.json()["detail"]

    # 2. Invalid: out of allowed physical range (temperature max is 85.0 °C)
    out_of_range = {
        "thresholds": {
            "temperature_c": {"warning": 60.0, "critical": 110.0},
            "vibration_mms": {"warning": 4.5, "critical": 7.1},
            "current_a": {"warning": 5.5, "critical": 7.5},
            "rpm": {"warning": 1950.0, "critical": 2200.0},
        }
    }
    r_oor = client.post("/control/thresholds", json=out_of_range)
    assert r_oor.status_code == 422
    assert "rango físico" in r_oor.json()["detail"]

    # 3. Valid direct push -> updates version & local alert status immediately
    valid_push = {
        "motor_id": "motor-01",
        "version": 5,
        "thresholds": {
            "temperature_c": {"warning": 58.0, "critical": 70.0},
            "vibration_mms": {"warning": 4.0, "critical": 6.8},
            "current_a": {"warning": 5.0, "critical": 7.2},
            "rpm": {"warning": 1900.0, "critical": 2150.0},
        },
    }
    r_ok = client.post("/control/thresholds", json=valid_push)
    assert r_ok.status_code == 200
    assert r_ok.json()["local_status"]["thresholds_version"] == 5
    assert r_ok.json()["active_thresholds"]["temperature_c"]["critical"] == 70.0

    # 4. Periodic `< 5 s` pull sync from Backend `GET /api/v1/thresholds`
    recorder.thresholds_payload = {
        "motor_id": "motor-01",
        "version": 6,
        "thresholds": {
            "temperature_c": {"warning": 55.0, "critical": 69.0},
            "vibration_mms": {"warning": 4.2, "critical": 6.9},
            "current_a": {"warning": 5.2, "critical": 7.4},
            "rpm": {"warning": 1920.0, "critical": 2180.0},
        },
    }
    synced = await twin.sync_thresholds_from_backend_once()
    assert synced is True
    assert twin.thresholds_version == 6
    assert twin.active_thresholds["temperature_c"]["warning"] == 55.0


def test_generic_control_proxy_endpoint(sim_env) -> None:
    """Verify `/control` generic action dispatcher works for backend proxy integration."""
    client, _twin, _recorder, _buf = sim_env

    r1 = client.post("/control", json={"action": "mode", "mode": "desgaste_rodamiento"})
    assert r1.status_code == 200
    assert r1.json()["operating_mode"] == "desgaste_rodamiento"

    r2 = client.post("/control", json={"action": "unknown_action"})
    assert r2.status_code == 422

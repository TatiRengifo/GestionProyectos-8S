"""
Unit & Contract Tests for Phase 3 Pure MQTT Sensor Publisher & On-Demand Simulator
==================================================================================
Verifies:
1. Simulator defaults to passive standby (`auto_publish_active == False`) unless explicitly invoked.
2. WeMos D1 R32 firmware files (`platformio.ini`, `pins.h`, `config.h`, `sensors.cpp`, `comms.cpp`, `main.cpp`)
   target `wemos_d1_uno32` + `DS18B20` (`GPIO 4`) + `ADXL345` (`I2C 0x53`, `SDA=21, SCL=22`) + `HALL` (`GPIO 27`)
   and publish exact raw JSON payloads to `motores/motor_01/{temperatura,vibracion,vibracion/bloque,rpm}`.
3. `simulator/mqtt_test_publisher.py` builders, FFT block gravity-superposition physics, all 8 scenarios
   (`normal`, `vibracion`, `sobrecalentamiento`, `parada`, `bloque_fft`, `duplicado`, `corrupto`, `all`),
   and CLI `--dry-run` invocation.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import statistics

from fastapi.testclient import TestClient
import pytest

from simulator.app import create_app
from simulator.mqtt_test_publisher import (
    DEFAULT_STATIC_GRAVITY_G,
    Esp32MqttTestPublisher,
    SUPPORTED_SCENARIOS,
    build_rpm_payload,
    build_temperature_payload,
    build_vibration_block_payload,
    build_vibration_payload,
    main as mqtt_cli_main,
)
from simulator.twin import MotorDigitalTwin

REPO_ROOT = Path(__file__).resolve().parents[2]
FIRMWARE_DIR = REPO_ROOT / "firmware"


def test_simulator_standby_by_default_never_autopublishes_unless_invoked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Simulator must stay passive (`auto_publish_active == False`) by default when `SIMULATOR_AUTO_PUBLISH` is unset."""
    monkeypatch.delenv("SIMULATOR_AUTO_PUBLISH", raising=False)
    twin = MotorDigitalTwin(
        mqtt_enabled=False,
        buffer_path=tmp_path / "standby_ring.jsonl",
    )
    app = create_app(twin=twin)  # default spawn_background_loops=None -> False
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["auto_publish_active"] is False

        st = client.get("/status")
        assert st.status_code == 200
        assert st.json()["auto_publish_active"] is False

        # Explicit on-demand activation and deactivation
        on_res = client.post("/control/auto-publish", json={"enabled": True})
        assert on_res.status_code == 200
        assert on_res.json()["auto_publish_active"] is True

        off_res = client.post("/control/auto-publish", json={"enabled": False})
        assert off_res.status_code == 200
        assert off_res.json()["auto_publish_active"] is False


def test_wemos_d1_r32_firmware_mqtt_contract_and_pins() -> None:
    """Static verification of WeMos D1 R32 pure MQTT firmware configuration and exact topic names."""
    pio_ini = (FIRMWARE_DIR / "platformio.ini").read_text(encoding="utf-8")
    pins_h = (FIRMWARE_DIR / "include" / "pins.h").read_text(encoding="utf-8")
    config_h = (FIRMWARE_DIR / "include" / "config.h").read_text(encoding="utf-8")
    sensors_cpp = (FIRMWARE_DIR / "src" / "sensors.cpp").read_text(encoding="utf-8")
    comms_cpp = (FIRMWARE_DIR / "src" / "comms.cpp").read_text(encoding="utf-8")
    safety_md = (FIRMWARE_DIR / "PINOUT_AND_SAFETY.md").read_text(encoding="utf-8")

    # Board & ADXL345 library in platformio.ini
    assert "board = wemos_d1_uno32" in pio_ini
    assert "Adafruit ADXL345" in pio_ini

    # Exact WeMos D1 R32 3-sensor GPIO assignment
    assert "TEMP_ONEWIRE_DQ   = 4;" in pins_h
    assert "I2C_SDA           = 21;" in pins_h
    assert "I2C_SCL           = 22;" in pins_h
    assert "HALL_RPM_PIN      = 27;" in pins_h

    # Exact Mosquitto MQTT topics in config.h
    assert '"motores/motor_01/temperatura"' in config_h
    assert '"motores/motor_01/vibracion"' in config_h
    assert '"motores/motor_01/vibracion/bloque"' in config_h
    assert '"motores/motor_01/rpm"' in config_h
    assert '"motores/motor_01/config/muestreo"' in config_h

    # ADXL345 0x53 I2C full-res ±4g & raw JSON payload keys
    assert "0x53" in config_h
    assert "ADXL345_REG_DATAX0" in sensors_cpp
    assert '"DS18B20"' in comms_cpp
    assert '"ADXL345"' in comms_cpp
    assert '"HALL"' in comms_cpp
    assert '"pulsos"' in comms_cpp
    assert '"muestras"' in comms_cpp
    assert "WeMos D1 R32" in safety_md


def test_exact_mqtt_payload_builders_and_fft_gravity_superposition() -> None:
    """Verify exact JSON payloads for DS18B20, ADXL345 (with ~0.998g gravity), ADXL345 block, and HALL."""
    t_msg = build_temperature_payload(28.5)
    assert t_msg == {"sensor": "DS18B20", "temperatura": 28.5, "unidad": "C"}

    v_msg = build_vibration_payload(0.015, -0.020, 0.998)
    assert v_msg == {"sensor": "ADXL345", "x": 0.015, "y": -0.02, "z": 0.998, "unidad": "g"}

    r_msg = build_rpm_payload(1750, pulsos=29)
    assert r_msg == {"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"}

    r_stop = build_rpm_payload(0)
    assert r_stop == {"sensor": "HALL", "rpm": 0, "pulsos": 0, "unidad": "RPM"}

    # Verify timed block preserves ~0.998 g static gravity on Z AND embeds measurable 29.17 Hz tone
    block = build_vibration_block_payload(
        fs_hz=200.0,
        block_size=128,
        dominant_freq_hz=31.25,  # exact DFT bin: 20 * (200 / 128) = 31.25 Hz
        amplitude_x_g=0.50,
        amplitude_y_g=0.20,
        amplitude_z_g=0.10,
        noise_std_g=0.001,
    )
    assert block["sensor"] == "ADXL345"
    assert block["unidad"] == "g"
    assert block["fs_hz"] == 200.0
    muestras = block["muestras"]
    assert len(muestras) == 128
    assert muestras[0]["t_ms"] == 0
    assert muestras[1]["t_ms"] == 5

    mean_x = statistics.mean(m["x"] for m in muestras)
    mean_y = statistics.mean(m["y"] for m in muestras)
    mean_z = statistics.mean(m["z"] for m in muestras)
    assert abs(mean_x - DEFAULT_STATIC_GRAVITY_G[0]) < 0.03
    assert abs(mean_y - DEFAULT_STATIC_GRAVITY_G[1]) < 0.03
    assert abs(mean_z - DEFAULT_STATIC_GRAVITY_G[2]) < 0.03  # ~0.998 g static Earth gravity preserved

    # Subtract DC gravity mean and verify DFT bin 20 (31.25 Hz) is the dominant spectral peak
    dyn_x = [m["x"] - mean_x for m in muestras]
    n = len(dyn_x)
    magnitudes: dict[int, float] = {}
    for k in range(1, n // 2):
        re_sum = sum(dyn_x[i] * math.cos(2.0 * math.pi * k * i / n) for i in range(n))
        im_sum = sum(-dyn_x[i] * math.sin(2.0 * math.pi * k * i / n) for i in range(n))
        magnitudes[k] = math.hypot(re_sum, im_sum)
    peak_bin = max(magnitudes, key=lambda b: magnitudes[b])
    detected_hz = peak_bin * (200.0 / n)
    assert math.isclose(detected_hz, 31.25, rel_tol=1e-3)


@pytest.mark.parametrize("scenario", list(SUPPORTED_SCENARIOS))
def test_all_mqtt_test_publisher_scenarios(scenario: str) -> None:
    """Verify every CLI scenario emits expected MQTT topics and payloads via callback transport."""
    captured: list[tuple[str, str, int, bool]] = []

    def _record(topic: str, raw: str, qos: int, retain: bool) -> None:
        captured.append((topic, raw, qos, retain))

    with Esp32MqttTestPublisher(
        motor_id="motor_01",
        publish_callback=_record,
        rng_seed=99,
    ) as pub:
        report = pub.run_scenario(scenario=scenario, cycles=4, interval_sec=0.0, freq_hz=29.17)

    assert report.messages_published == len(captured)
    assert report.messages_published > 0

    if scenario != "corrupto" and scenario != "all":
        # Every non-corrupt scenario must emit 100% valid JSON dictionaries
        for topic, raw, _qos, _retain in captured:
            assert topic.startswith("motores/motor_01/")
            parsed = json.loads(raw)
            assert isinstance(parsed, dict)
            assert parsed["sensor"] in ("DS18B20", "ADXL345", "HALL")

    if scenario == "parada":
        rpm_msgs = [json.loads(raw) for t, raw, _, _ in captured if t.endswith("/rpm")]
        assert rpm_msgs[0]["rpm"] == 1750
        assert rpm_msgs[-1]["rpm"] == 0
        assert rpm_msgs[-1]["pulsos"] == 0

    if scenario == "duplicado":
        assert len(captured) == 6
        assert captured[0][1] == captured[1][1]
        assert captured[2][1] == captured[3][1]
        assert captured[4][1] == captured[5][1]

    if scenario == "all":
        assert set(report.scenarios_executed) == {
            "normal",
            "bloque_fft",
            "vibracion",
            "sobrecalentamiento",
            "parada",
            "duplicado",
            "corrupto",
        }


def test_mqtt_test_publisher_cli_dry_run(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI entrypoint `--dry-run` works cleanly without a live Mosquitto broker."""
    exit_code = mqtt_cli_main(["--scenario", "normal", "--cycles", "2", "--interval", "0", "--dry-run"])
    assert exit_code == 0
    stdout = capsys.readouterr().out
    assert "motores/motor_01/temperatura" in stdout
    assert "motores/motor_01/vibracion" in stdout
    assert "motores/motor_01/rpm" in stdout

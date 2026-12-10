"""
On-Demand Mosquitto MQTT Sensor Test Publisher (`simulator/mqtt_test_publisher.py`)
===================================================================================
Phase 3 Pre-Hardware Verification Tool (Section 10):
Publishes exact raw ESP32 (WeMos D1 R32) MQTT sensor payloads ONLY when explicitly invoked:

Topics (`motor_01` by default):
  - `motores/motor_01/temperatura`       -> `{"sensor": "DS18B20", "temperatura": 28.5, "unidad": "C"}`
  - `motores/motor_01/vibracion`         -> `{"sensor": "ADXL345", "x": 0.015, "y": -0.020, "z": 0.998, "unidad": "g"}`
  - `motores/motor_01/vibracion/bloque`  -> `{"sensor": "ADXL345", "unidad": "g", "fs_hz": 200.0, "muestras": [...]}`
  - `motores/motor_01/rpm`               -> `{"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"}`

CLI Examples:
  python -m simulator.mqtt_test_publisher --scenario normal
  python -m simulator.mqtt_test_publisher --scenario vibracion --host localhost --port 1883
  python -m simulator.mqtt_test_publisher --scenario sobrecalentamiento
  python -m simulator.mqtt_test_publisher --scenario parada
  python -m simulator.mqtt_test_publisher --scenario bloque_fft --freq-hz 29.17
  python -m simulator.mqtt_test_publisher --scenario duplicado
  python -m simulator.mqtt_test_publisher --scenario corrupto
  python -m simulator.mqtt_test_publisher --scenario all
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
import os
import random
import sys
import time
from typing import Any, Callable

try:
    import paho.mqtt.client as mqtt
except ImportError:  # pragma: no cover
    mqtt = None  # type: ignore[assignment]

SUPPORTED_SCENARIOS: tuple[str, ...] = (
    "normal",
    "vibracion",
    "sobrecalentamiento",
    "parada",
    "bloque_fft",
    "duplicado",
    "corrupto",
    "all",
)

# Static Earth gravity bias measured on horizontal ADXL345 mounted on motor housing (`z ≈ +0.998 g`)
DEFAULT_STATIC_GRAVITY_G: tuple[float, float, float] = (0.015, -0.020, 0.998)

PublishCallback = Callable[[str, str, int, bool], None]


@dataclass
class PublishedMqttRecord:
    topic: str
    raw_payload: str
    qos: int = 1
    retain: bool = False


@dataclass
class ScenarioRunReport:
    motor_id: str
    scenarios_executed: list[str] = field(default_factory=list)
    messages_published: int = 0
    per_topic_counts: dict[str, int] = field(default_factory=dict)
    records: list[PublishedMqttRecord] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "motor_id": self.motor_id,
            "scenarios_executed": list(self.scenarios_executed),
            "messages_published": self.messages_published,
            "per_topic_counts": dict(self.per_topic_counts),
        }


# -----------------------------------------------------------------------------
# Pure JSON payload builders matching the exact ESP32 firmware contract
# -----------------------------------------------------------------------------
def build_temperature_payload(temperatura_c: float, unidad: str = "C") -> dict[str, Any]:
    """Build exact `DS18B20` payload: `{"sensor": "DS18B20", "temperatura": 28.5, "unidad": "C"}`."""
    return {
        "sensor": "DS18B20",
        "temperatura": round(float(temperatura_c), 2),
        "unidad": unidad,
    }


def build_vibration_payload(
    x_g: float = 0.015,
    y_g: float = -0.020,
    z_g: float = 0.998,
    unidad: str = "g",
) -> dict[str, Any]:
    """Build exact `ADXL345` single-sample payload including static gravity (`z ≈ 0.998 g`)."""
    return {
        "sensor": "ADXL345",
        "x": round(float(x_g), 3),
        "y": round(float(y_g), 3),
        "z": round(float(z_g), 3),
        "unidad": unidad,
    }


def build_vibration_block_payload(
    fs_hz: float = 200.0,
    block_size: int = 64,
    dominant_freq_hz: float = 29.17,
    amplitude_x_g: float = 0.04,
    amplitude_y_g: float = 0.035,
    amplitude_z_g: float = 0.02,
    static_gravity_g: tuple[float, float, float] = DEFAULT_STATIC_GRAVITY_G,
    noise_std_g: float = 0.004,
    rng_seed: int = 42,
) -> dict[str, Any]:
    """
    Build timed `ADXL345` block payload for backend gravity subtraction + FFT frequency analysis:
    `{"sensor": "ADXL345", "unidad": "g", "fs_hz": 200.0, "muestras": [{"t_ms": ..., "x": ..., "y": ..., "z": ...}]}`
    """
    if fs_hz <= 0:
        raise ValueError("fs_hz must be > 0")
    if block_size < 1:
        raise ValueError("block_size must be >= 1")

    rng = random.Random(rng_seed)
    gx, gy, gz = static_gravity_g
    dt_sec = 1.0 / float(fs_hz)
    omega = 2.0 * math.pi * float(dominant_freq_hz)

    muestras: list[dict[str, Any]] = []
    for idx in range(block_size):
        t_sec = idx * dt_sec
        t_ms = round(t_sec * 1000.0, 2)
        # Superpose dynamic mechanical vibration + secondary harmonic onto static 1g gravity vector
        dx = amplitude_x_g * math.sin(omega * t_sec) + rng.gauss(0.0, noise_std_g)
        dy = amplitude_y_g * math.cos(omega * t_sec) + rng.gauss(0.0, noise_std_g)
        dz = amplitude_z_g * math.sin(2.0 * omega * t_sec + 0.4) + rng.gauss(0.0, noise_std_g)
        muestras.append(
            {
                "t_ms": int(t_ms) if float(t_ms).is_integer() else t_ms,
                "x": round(gx + dx, 3),
                "y": round(gy + dy, 3),
                "z": round(gz + dz, 3),
            }
        )

    return {
        "sensor": "ADXL345",
        "unidad": "g",
        "fs_hz": round(float(fs_hz), 1),
        "muestras": muestras,
    }


def build_rpm_payload(rpm: int, pulsos: int | None = None, magnets_per_rev: int = 1) -> dict[str, Any]:
    """Build exact `HALL` payload: `{"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"}`."""
    clean_rpm = max(0, int(round(rpm)))
    if pulsos is None:
        clean_pulsos = 0 if clean_rpm == 0 else max(1, int(round((clean_rpm / 60.0) * magnets_per_rev)))
    else:
        clean_pulsos = max(0, int(pulsos))
    return {
        "sensor": "HALL",
        "rpm": clean_rpm,
        "pulsos": clean_pulsos,
        "unidad": "RPM",
    }


class Esp32MqttTestPublisher:
    """
    Explicit on-demand MQTT publisher emulating physical WeMos D1 R32 sensor messages
    for pre-hardware end-to-end validation of Mosquitto -> Backend -> DB -> AI -> Dashboard.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 1883,
        motor_id: str = "motor_01",
        username: str | None = None,
        password: str | None = None,
        qos: int = 1,
        dry_run: bool = False,
        publish_callback: PublishCallback | None = None,
        rng_seed: int = 2026,
    ) -> None:
        self.host = host
        self.port = int(port)
        self.motor_id = motor_id.strip() or "motor_01"
        self.username = username or ""
        self.password = password or ""
        self.qos = int(qos)
        self.dry_run = dry_run
        self._publish_callback = publish_callback
        self._rng = random.Random(rng_seed)
        self._client: Any | None = None

        self.topic_temperatura = f"motores/{self.motor_id}/temperatura"
        self.topic_vibracion = f"motores/{self.motor_id}/vibracion"
        self.topic_vibracion_bloque = f"motores/{self.motor_id}/vibracion/bloque"
        self.topic_rpm = f"motores/{self.motor_id}/rpm"

    def connect(self, timeout_sec: float = 5.0) -> None:
        if self.dry_run or self._publish_callback is not None:
            return
        if mqtt is None:  # pragma: no cover
            raise RuntimeError("paho-mqtt no está instalado en este entorno Python.")

        connected_flag = {"ok": False, "rc": None}

        def _on_connect(_client: Any, _userdata: Any, _flags: Any, reason_code: Any, _props: Any = None) -> None:
            rc = getattr(reason_code, "value", reason_code)
            connected_flag["rc"] = rc
            connected_flag["ok"] = rc == 0

        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"mqtt-test-pub-{self.motor_id}-{random.randint(1000, 9999)}",
        )
        if self.username:
            client.username_pw_set(self.username, self.password)
        client.on_connect = _on_connect
        client.connect(self.host, self.port, keepalive=30)
        client.loop_start()

        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline and not connected_flag["ok"]:
            time.sleep(0.05)

        if not connected_flag["ok"]:
            client.loop_stop()
            raise ConnectionError(
                f"No se pudo conectar al broker Mosquitto en {self.host}:{self.port} (rc={connected_flag['rc']})."
            )
        self._client = client

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            finally:
                self._client = None

    def __enter__(self) -> "Esp32MqttTestPublisher":
        self.connect()
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()

    def _emit_raw(
        self,
        report: ScenarioRunReport,
        topic: str,
        payload: dict[str, Any] | str,
        retain: bool = False,
    ) -> None:
        raw_str = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)

        if self._publish_callback is not None:
            self._publish_callback(topic, raw_str, self.qos, retain)
        elif self.dry_run:
            print(f"[DRY-RUN MQTT] {topic} -> {raw_str}")
        elif self._client is not None:
            info = self._client.publish(topic, raw_str.encode("utf-8"), qos=self.qos, retain=retain)
            info.wait_for_publish(timeout=3.0)
        else:  # pragma: no cover
            raise RuntimeError("El publicador MQTT no está conectado; invoque connect() primero.")

        report.messages_published += 1
        report.per_topic_counts[topic] = report.per_topic_counts.get(topic, 0) + 1
        report.records.append(PublishedMqttRecord(topic=topic, raw_payload=raw_str, qos=self.qos, retain=retain))

    # -------------------------------------------------------------------------
    # Individual test scenarios (Section 10)
    # -------------------------------------------------------------------------
    def _run_normal(self, report: ScenarioRunReport, cycles: int, interval_sec: float) -> None:
        report.scenarios_executed.append("normal")
        gx, gy, gz = DEFAULT_STATIC_GRAVITY_G
        # Canonical exact reference payloads on first step
        self._emit_raw(report, self.topic_temperatura, build_temperature_payload(28.5))
        self._emit_raw(report, self.topic_vibracion, build_vibration_payload(gx, gy, gz))
        self._emit_raw(report, self.topic_rpm, build_rpm_payload(1750, pulsos=29))

        steps = max(4, cycles)
        for step in range(steps):
            phase = 0.65 * step
            dx = 0.018 * math.sin(phase) + self._rng.gauss(0.0, 0.003)
            dy = 0.016 * math.cos(phase) + self._rng.gauss(0.0, 0.003)
            dz = 0.010 * math.sin(2.0 * phase) + self._rng.gauss(0.0, 0.003)
            self._emit_raw(report, self.topic_vibracion, build_vibration_payload(gx + dx, gy + dy, gz + dz))
            if step % 2 == 1:
                temp = 42.5 + 0.35 * math.sin(phase)
                rpm = 1748 + (step % 5)
                self._emit_raw(report, self.topic_temperatura, build_temperature_payload(temp))
                self._emit_raw(report, self.topic_rpm, build_rpm_payload(rpm, pulsos=29))
            if interval_sec > 0:
                time.sleep(interval_sec)

        # Include nominal 64-sample block at 200 Hz
        self._emit_raw(
            report,
            self.topic_vibracion_bloque,
            build_vibration_block_payload(
                fs_hz=200.0,
                block_size=64,
                dominant_freq_hz=29.17,
                amplitude_x_g=0.025,
                amplitude_y_g=0.022,
                amplitude_z_g=0.012,
                rng_seed=101,
            ),
        )

    def _run_vibracion(self, report: ScenarioRunReport, cycles: int, interval_sec: float, freq_hz: float) -> None:
        report.scenarios_executed.append("vibracion")
        gx, gy, gz = DEFAULT_STATIC_GRAVITY_G
        steps = max(12, cycles * 3)
        for step in range(steps):
            t = step / 200.0
            omega = 2.0 * math.pi * freq_hz
            # High radial dynamic unbalance (~0.85 g peak) superposed on static Z ~ 0.998 g
            dx = 0.85 * math.sin(omega * t) + self._rng.gauss(0.0, 0.015)
            dy = 0.78 * math.cos(omega * t) + self._rng.gauss(0.0, 0.015)
            dz = 0.24 * math.sin(2.0 * omega * t) + self._rng.gauss(0.0, 0.012)
            self._emit_raw(report, self.topic_vibracion, build_vibration_payload(gx + dx, gy + dy, gz + dz))
            if interval_sec > 0:
                time.sleep(min(interval_sec, 0.05))

        self._emit_raw(report, self.topic_temperatura, build_temperature_payload(52.4))
        self._emit_raw(report, self.topic_rpm, build_rpm_payload(1715, pulsos=29))
        self._emit_raw(
            report,
            self.topic_vibracion_bloque,
            build_vibration_block_payload(
                fs_hz=200.0,
                block_size=64,
                dominant_freq_hz=freq_hz,
                amplitude_x_g=0.86,
                amplitude_y_g=0.79,
                amplitude_z_g=0.25,
                rng_seed=202,
            ),
        )

    def _run_sobrecalentamiento(self, report: ScenarioRunReport, interval_sec: float) -> None:
        report.scenarios_executed.append("sobrecalentamiento")
        gx, gy, gz = DEFAULT_STATIC_GRAVITY_G
        thermal_ramp = [48.5, 57.2, 65.8, 73.6, 78.9]
        for idx, temp_c in enumerate(thermal_ramp):
            self._emit_raw(report, self.topic_temperatura, build_temperature_payload(temp_c))
            dx = 0.09 * math.sin(0.8 * idx)
            dy = 0.08 * math.cos(0.8 * idx)
            self._emit_raw(report, self.topic_vibracion, build_vibration_payload(gx + dx, gy + dy, gz + 0.03))
            self._emit_raw(report, self.topic_rpm, build_rpm_payload(1704 - idx * 3, pulsos=28))
            if interval_sec > 0:
                time.sleep(interval_sec)

    def _run_parada(self, report: ScenarioRunReport, interval_sec: float) -> None:
        """
        Verify distinction between motor stopped (`rpm = 0` while ESP32 continues publishing)
        versus ESP32 communication loss.
        """
        report.scenarios_executed.append("parada")
        gx, gy, gz = DEFAULT_STATIC_GRAVITY_G
        # 1. Running frame prior to stop transition
        self._emit_raw(report, self.topic_temperatura, build_temperature_payload(44.2))
        self._emit_raw(report, self.topic_vibracion, build_vibration_payload(gx + 0.03, gy - 0.02, gz + 0.01))
        self._emit_raw(report, self.topic_rpm, build_rpm_payload(1750, pulsos=29))
        if interval_sec > 0:
            time.sleep(interval_sec)

        # 2. Motor physically stopped: 0 RPM, 0 pulses, pure static 1g gravity, ESP32 still online
        for _ in range(3):
            self._emit_raw(report, self.topic_rpm, build_rpm_payload(0, pulsos=0))
            self._emit_raw(report, self.topic_vibracion, build_vibration_payload(gx, gy, gz))
            self._emit_raw(report, self.topic_temperatura, build_temperature_payload(43.6))
            if interval_sec > 0:
                time.sleep(interval_sec)

    def _run_bloque_fft(self, report: ScenarioRunReport, freq_hz: float) -> None:
        report.scenarios_executed.append("bloque_fft")
        self._emit_raw(report, self.topic_temperatura, build_temperature_payload(46.0))
        self._emit_raw(report, self.topic_rpm, build_rpm_payload(1750, pulsos=29))
        self._emit_raw(
            report,
            self.topic_vibracion_bloque,
            build_vibration_block_payload(
                fs_hz=200.0,
                block_size=128,
                dominant_freq_hz=freq_hz,
                amplitude_x_g=0.45,
                amplitude_y_g=0.40,
                amplitude_z_g=0.18,
                noise_std_g=0.005,
                rng_seed=303,
            ),
        )

    def _run_duplicado(self, report: ScenarioRunReport) -> None:
        """Emit identical payloads back-to-back (< 10 ms) to test backend QoS-1 deduplication."""
        report.scenarios_executed.append("duplicado")
        dup_temp = {"sensor": "DS18B20", "temperatura": 39.75, "unidad": "C", "msg_id": "dup-temp-001"}
        dup_vib = {"sensor": "ADXL345", "x": 0.015, "y": -0.020, "z": 0.998, "unidad": "g", "msg_id": "dup-vib-001"}
        dup_rpm = {"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM", "msg_id": "dup-rpm-001"}

        for topic, msg in (
            (self.topic_temperatura, dup_temp),
            (self.topic_vibracion, dup_vib),
            (self.topic_rpm, dup_rpm),
        ):
            self._emit_raw(report, topic, msg)
            self._emit_raw(report, topic, msg)

    def _run_corrupto(self, report: ScenarioRunReport) -> None:
        """Emit malformed JSON, NaN, missing keys, and out-of-range values to test backend resilience."""
        report.scenarios_executed.append("corrupto")
        corrupt_cases = [
            (self.topic_temperatura, '{"sensor":"DS18B20","temperatura":NaN,"unidad":"C"}'),
            (self.topic_temperatura, '{"sensor":"DS18B20","temperatura":999.9,"unidad":"C"}'),
            (self.topic_vibracion, '{"sensor":"ADXL345","x":0.015,"y":-0.020'),
            (self.topic_vibracion, '{"sensor":"ADXL345","x":85.0,"y":0.0,"z":1.0,"unidad":"g"}'),
            (self.topic_rpm, '{"sensor":"HALL","rpm":-250,"pulsos":-4,"unidad":"RPM"}'),
            (self.topic_rpm, '{"sensor":"HALL","unidad":"RPM"}'),
        ]
        for topic, raw in corrupt_cases:
            self._emit_raw(report, topic, raw)

    def run_scenario(
        self,
        scenario: str = "normal",
        cycles: int = 4,
        interval_sec: float = 0.05,
        freq_hz: float = 29.17,
    ) -> ScenarioRunReport:
        clean = scenario.strip().lower()
        if clean not in SUPPORTED_SCENARIOS:
            raise ValueError(
                f"Escenario '{scenario}' no soportado. Use uno de: {', '.join(SUPPORTED_SCENARIOS)}."
            )

        report = ScenarioRunReport(motor_id=self.motor_id)
        if clean == "normal":
            self._run_normal(report, cycles=cycles, interval_sec=interval_sec)
        elif clean == "vibracion":
            self._run_vibracion(report, cycles=cycles, interval_sec=interval_sec, freq_hz=freq_hz)
        elif clean == "sobrecalentamiento":
            self._run_sobrecalentamiento(report, interval_sec=interval_sec)
        elif clean == "parada":
            self._run_parada(report, interval_sec=interval_sec)
        elif clean == "bloque_fft":
            self._run_bloque_fft(report, freq_hz=freq_hz)
        elif clean == "duplicado":
            self._run_duplicado(report)
        elif clean == "corrupto":
            self._run_corrupto(report)
        elif clean == "all":
            self._run_normal(report, cycles=cycles, interval_sec=interval_sec)
            self._run_bloque_fft(report, freq_hz=freq_hz)
            self._run_vibracion(report, cycles=cycles, interval_sec=interval_sec, freq_hz=freq_hz)
            self._run_sobrecalentamiento(report, interval_sec=interval_sec)
            self._run_parada(report, interval_sec=interval_sec)
            self._run_duplicado(report)
            self._run_corrupto(report)

        return report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Publicador MQTT bajo demanda para probar sensores reales ESP32 (DS18B20, ADXL345, HALL)."
    )
    parser.add_argument(
        "--scenario",
        choices=list(SUPPORTED_SCENARIOS),
        default="normal",
        help="Escenario de prueba MQTT a ejecutar (default: normal)",
    )
    parser.add_argument("--host", default=os.getenv("MQTT_HOST", "localhost"), help="Host del broker Mosquitto")
    parser.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")), help="Puerto Mosquitto")
    parser.add_argument("--motor-id", default=os.getenv("MOTOR_ID", "motor_01"), help="ID del motor en tópico MQTT")
    parser.add_argument("--username", default=os.getenv("MQTT_USERNAME", ""), help="Usuario MQTT opcional")
    parser.add_argument("--password", default=os.getenv("MQTT_PASSWORD", ""), help="Contraseña MQTT opcional")
    parser.add_argument("--cycles", type=int, default=4, help="Iteraciones por escenario (default: 4)")
    parser.add_argument("--interval", type=float, default=0.1, help="Pausa entre mensajes en segundos (default: 0.1)")
    parser.add_argument(
        "--freq-hz",
        type=float,
        default=29.17,
        help="Frecuencia dominante en Hz para bloques ADXL345 FFT (default: 29.17 Hz ~ 1750 RPM)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Imprime las tramas JSON sin requerir broker Mosquitto activo",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        with Esp32MqttTestPublisher(
            host=args.host,
            port=args.port,
            motor_id=args.motor_id,
            username=args.username,
            password=args.password,
            dry_run=args.dry_run,
        ) as publisher:
            report = publisher.run_scenario(
                scenario=args.scenario,
                cycles=args.cycles,
                interval_sec=args.interval,
                freq_hz=args.freq_hz,
            )
            print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(f"[MQTT-TEST-PUBLISHER ERROR] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

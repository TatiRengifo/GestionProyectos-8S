"""Centralized configuration, physical limits, and class catalog for Backend Core (Phase 3 Real MQTT)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "iot_motors.db"
DEFAULT_OUTBOX_PATH = BACKEND_DIR / "logs" / "notifications_outbox.jsonl"

PRIMARY_MOTOR_ID = "motor_01"

DEFAULT_THRESHOLDS: dict[str, dict[str, float]] = {
    "temperature_c": {"warning": 60.0, "critical": 72.0},
    "vibration_mms": {"warning": 4.5, "critical": 7.1},
    "current_a": {"warning": 5.5, "critical": 7.5},
    "rpm": {"warning": 1950.0, "critical": 2200.0},
}

DEFAULT_SAMPLING_CONFIG: dict[str, Any] = {
    "fs_hz": 200.0,
    "block_size": 64,
    "enabled": True,
}

PHYSICAL_THRESHOLD_LIMITS: dict[str, dict[str, Any]] = {
    "temperature_c": {
        "min": 20.0,
        "max": 85.0,
        "unit": "°C",
        "label": "Temperatura",
    },
    "vibration_mms": {
        "min": 0.1,
        "max": 25.0,
        "unit": "mm/s",
        "label": "Vibración RMS",
    },
    "current_a": {
        "min": 0.2,
        "max": 10.0,
        "unit": "A",
        "label": "Corriente RMS",
    },
    "rpm": {
        "min": 300.0,
        "max": 3600.0,
        "unit": "RPM",
        "label": "Velocidad",
    },
}

# Broad sanity bounds for incoming telemetry frames & per-sensor MQTT messages
TELEMETRY_SANITY_BOUNDS: dict[str, tuple[float, float]] = {
    "temperature_c": (-40.0, 150.0),
    "vibration_mms": (0.0, 100.0),
    "vibration_axis_g": (-16.0, 16.0),
    "current_a": (0.0, 50.0),
    "rpm": (0.0, 15000.0),
}

# Official 5-class catalog from contracts/schemas.md section 3.1
CLASS_CATALOG: dict[str, dict[str, str]] = {
    "normal": {
        "label": "Operación Normal",
        "severity": "normal",
        "recommendation": (
            "Mantener rutina estándar de inspección preventiva; parámetros dentro de banda nominal."
        ),
    },
    "desbalance": {
        "label": "Desbalance Mecánico",
        "severity": "warning",
        "recommendation": (
            "Verificar fijación de base, balanceo dinámico del rotor, estado del acople y alineación de eje."
        ),
    },
    "sobrecalentamiento": {
        "label": "Sobrecalentamiento Térmico",
        "severity": "critical",
        "recommendation": (
            "Inspeccionar ventilación forzada, limpieza de aletas disipadoras, temperatura ambiente y aislamiento de devanados."
        ),
    },
    "sobrecarga": {
        "label": "Sobrecarga Eléctrica / Mecánica",
        "severity": "critical",
        "recommendation": (
            "Reducir carga mecánica acoplada, revisar atascos en transmisión y verificar consumo frente a corriente nominal."
        ),
    },
    "desgaste_rodamiento": {
        "label": "Desgaste de Rodamiento",
        "severity": "warning",
        "recommendation": (
            "Programar lubricación o reemplazo de rodamientos e inspeccionar holgura radial/axial y sellos."
        ),
    },
}

SPANISH_MONTHS_SHORT = {
    1: "Ene",
    2: "Feb",
    3: "Mar",
    4: "Abr",
    5: "May",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Sep",
    10: "Oct",
    11: "Nov",
    12: "Dic",
}


def motor_alias_key(motor_id: str | None) -> str:
    """Normalize motor-01 / motor_01 into a shared canonical internal group key (`motor_01`)."""
    raw = (motor_id or PRIMARY_MOTOR_ID).strip()
    if not raw:
        return PRIMARY_MOTOR_ID
    return raw.replace("-", "_")


def motor_id_variants(motor_id: str | None) -> tuple[str, ...]:
    """Return both underscore and hyphenated motor ID forms so DB queries match seamlessly."""
    raw = (motor_id or PRIMARY_MOTOR_ID).strip() or PRIMARY_MOTOR_ID
    under = raw.replace("-", "_")
    hyph = raw.replace("_", "-")
    ordered: list[str] = []
    for candidate in (raw, under, hyph):
        if candidate not in ordered:
            ordered.append(candidate)
    return tuple(ordered)


def _parse_bool(val: str | None, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    database_url: str = field(
        default_factory=lambda: f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    )
    ai_service_url: str = "http://localhost:8001"
    simulator_url: str = "http://localhost:8002"
    mqtt_enabled: bool = True
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_keepalive: int = 30
    mqtt_reconnect_min_sec: int = 1
    mqtt_reconnect_max_sec: int = 30
    mqtt_dedup_window_ms: float = 200.0
    node_timeout_seconds: float = 5.0
    sensor_stale_seconds: float = 10.0
    watchdog_interval_seconds: float = 1.0
    temp_rate_warning_c_per_min: float = 4.0
    rpm_min_operating: float = 300.0
    vibration_window_size: int = 128
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "alertas@iot-motores.local"
    alert_default_recipient: str = "mantenimiento@planta.local"
    default_cooldown_seconds: int = 300
    notifications_outbox_path: Path = field(default_factory=lambda: DEFAULT_OUTBOX_PATH)
    # Phase 3 rule: never create fake/simulated rows by default on startup
    auto_seed_on_startup: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        raw_db_url = os.getenv("DATABASE_URL", "").strip()
        if not raw_db_url:
            raw_db_url = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"

        raw_outbox = os.getenv("NOTIFICATIONS_OUTBOX_PATH", "").strip()
        outbox_path = Path(raw_outbox) if raw_outbox else DEFAULT_OUTBOX_PATH

        return cls(
            backend_host=os.getenv("BACKEND_HOST", "0.0.0.0"),
            backend_port=int(os.getenv("BACKEND_PORT", "8000")),
            database_url=raw_db_url,
            ai_service_url=os.getenv("AI_SERVICE_URL", "http://localhost:8001").rstrip("/"),
            simulator_url=os.getenv("SIMULATOR_URL", "http://localhost:8002").rstrip("/"),
            mqtt_enabled=_parse_bool(os.getenv("MQTT_ENABLED"), default=True),
            mqtt_host=os.getenv("MQTT_HOST", "localhost"),
            mqtt_port=int(os.getenv("MQTT_PORT", "1883")),
            mqtt_username=os.getenv("MQTT_USERNAME", "").strip(),
            mqtt_password=os.getenv("MQTT_PASSWORD", ""),
            mqtt_keepalive=int(os.getenv("MQTT_KEEPALIVE", "30")),
            mqtt_reconnect_min_sec=int(os.getenv("MQTT_RECONNECT_MIN_SEC", "1")),
            mqtt_reconnect_max_sec=int(os.getenv("MQTT_RECONNECT_MAX_SEC", "30")),
            mqtt_dedup_window_ms=float(os.getenv("MQTT_DEDUP_WINDOW_MS", "200.0")),
            node_timeout_seconds=float(os.getenv("NODE_TIMEOUT_SECONDS", "5.0")),
            sensor_stale_seconds=float(os.getenv("SENSOR_STALE_SECONDS", "10.0")),
            watchdog_interval_seconds=float(os.getenv("WATCHDOG_INTERVAL_SECONDS", "1.0")),
            temp_rate_warning_c_per_min=float(
                os.getenv("TEMP_RATE_WARNING_C_PER_MIN", "4.0")
            ),
            rpm_min_operating=float(os.getenv("RPM_MIN_OPERATING", "300.0")),
            vibration_window_size=int(os.getenv("VIBRATION_WINDOW_SIZE", "128")),
            smtp_host=os.getenv("SMTP_HOST", "").strip(),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_user=os.getenv("SMTP_USER", "").strip(),
            smtp_password=os.getenv("SMTP_PASSWORD", ""),
            smtp_from=os.getenv("SMTP_FROM", "alertas@iot-motores.local"),
            alert_default_recipient=os.getenv(
                "ALERT_DEFAULT_RECIPIENT", "mantenimiento@planta.local"
            ),
            default_cooldown_seconds=int(os.getenv("ALERT_COOLDOWN_SECONDS", "300")),
            notifications_outbox_path=outbox_path,
            auto_seed_on_startup=_parse_bool(
                os.getenv("AUTO_SEED_ON_STARTUP"), default=False
            ),
        )

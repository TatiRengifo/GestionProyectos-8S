"""Strict Pydantic v2 schemas for real 3-sensor MQTT payloads, legacy telemetry, and thresholds."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import PHYSICAL_THRESHOLD_LIMITS, PRIMARY_MOTOR_ID, TELEMETRY_SANITY_BOUNDS


def _coerce_finite_float(value: Any, field_name: str) -> float:
    if value is None or isinstance(value, bool):
        raise ValueError(
            f"El campo '{field_name}' es obligatorio y debe ser un número finito."
        )
    if isinstance(value, (int, float)):
        fval = float(value)
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"El campo '{field_name}' no puede estar vacío.")
        try:
            fval = float(stripped)
        except ValueError as exc:
            raise ValueError(
                f"El campo '{field_name}' contiene un valor no numérico: {value!r}."
            ) from exc
    else:
        raise ValueError(f"Tipo inválido para '{field_name}': {type(value).__name__}.")

    if not math.isfinite(fval):
        raise ValueError(
            f"El campo '{field_name}' no permite valores NaN o Infinity."
        )
    return fval


def _coerce_non_negative_int(value: Any, field_name: str) -> int:
    if value is None or isinstance(value, bool):
        raise ValueError(
            f"El campo '{field_name}' es obligatorio y debe ser un entero >= 0."
        )
    if isinstance(value, int):
        ival = value
    elif isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError(f"El campo '{field_name}' debe ser un entero exacto.")
        ival = int(value)
    elif isinstance(value, str) and value.strip():
        try:
            ival = int(value.strip())
        except ValueError as exc:
            raise ValueError(f"El campo '{field_name}' debe ser entero: {value!r}.") from exc
    else:
        raise ValueError(f"Tipo inválido para '{field_name}': {type(value).__name__}.")

    if ival < 0:
        raise ValueError(f"El campo '{field_name}' no puede ser negativo ({ival}).")
    return ival


def parse_iso_timestamp(
    raw_ts: Any, *, end_of_day_if_date_only: bool = False
) -> tuple[str, float, str]:
    """Parse ISO 8601 string into (canonical_utc_iso, epoch_seconds, yyyy_mm_dd)."""
    if not isinstance(raw_ts, str):
        raise ValueError("El campo 'timestamp' debe ser una cadena ISO 8601 válida.")
    text = raw_ts.strip()
    if not text:
        raise ValueError("El campo 'timestamp' no puede estar vacío.")

    date_only = len(text) == 10 and text[4] == "-" and text[7] == "-"
    normalized = text
    if normalized.endswith("Z") or normalized.endswith("z"):
        normalized = normalized[:-1] + "+00:00"

    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Marca temporal ISO 8601 inválida: {raw_ts!r}.") from exc

    if date_only and end_of_day_if_date_only:
        dt = dt.replace(hour=23, minute=59, second=59, microsecond=999000)

    if dt.tzinfo is None:
        dt_utc = dt.replace(tzinfo=timezone.utc)
    else:
        dt_utc = dt.astimezone(timezone.utc)

    if dt_utc.microsecond == 0:
        iso_str = dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    elif dt_utc.microsecond % 1000 == 0:
        ms = dt_utc.microsecond // 1000
        iso_str = f"{dt_utc.strftime('%Y-%m-%dT%H:%M:%S')}.{ms:03d}Z"
    else:
        iso_str = dt_utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    return iso_str, dt_utc.timestamp(), dt_utc.strftime("%Y-%m-%d")


def format_utc_now() -> str:
    now = datetime.now(timezone.utc)
    ms = now.microsecond // 1000
    return f"{now.strftime('%Y-%m-%dT%H:%M:%S')}.{ms:03d}Z"


def epoch_to_iso_and_day(epoch_s: float) -> tuple[str, str]:
    dt_utc = datetime.fromtimestamp(epoch_s, tz=timezone.utc)
    ms = dt_utc.microsecond // 1000
    iso_str = f"{dt_utc.strftime('%Y-%m-%dT%H:%M:%S')}.{ms:03d}Z"
    return iso_str, dt_utc.strftime("%Y-%m-%d")


# =============================================================================
# Phase 3 Real ESP32 Per-Sensor MQTT Schemas (motores/<id>/{temperatura,vibracion,rpm})
# =============================================================================


class MqttTemperaturaPayload(BaseModel):
    """Exact payload for `motores/<id>/temperatura` (DS18B20)."""

    model_config = ConfigDict(extra="ignore")

    sensor: str = "DS18B20"
    temperatura: float
    unidad: str = "C"
    msg_id: str | int | None = None
    timestamp: str | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_raw(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("El mensaje MQTT de temperatura debe ser un objeto JSON.")
        if "temperatura" not in data:
            raise ValueError("Falta el campo obligatorio 'temperatura'.")
        temp_val = _coerce_finite_float(data["temperatura"], "temperatura")
        lo, hi = TELEMETRY_SANITY_BOUNDS["temperature_c"]
        if temp_val < lo or temp_val > hi:
            raise ValueError(
                f"Temperatura fuera de rango físico permitido [{lo}, {hi}] °C: {temp_val}."
            )
        sensor_name = data.get("sensor", "DS18B20")
        if not isinstance(sensor_name, str) or not sensor_name.strip():
            raise ValueError("El campo 'sensor' debe ser un texto no vacío.")
        unidad_raw = data.get("unidad", "C")
        if not isinstance(unidad_raw, str) or unidad_raw.strip().lower() not in (
            "c",
            "°c",
            "celsius",
        ):
            raise ValueError(
                f"Unidad inválida para temperatura: {unidad_raw!r} (esperado 'C' o '°C')."
            )
        cleaned = dict(data)
        cleaned["sensor"] = sensor_name.strip()
        cleaned["temperatura"] = temp_val
        cleaned["unidad"] = "C"
        return cleaned


class MqttVibracionSamplePayload(BaseModel):
    """Exact payload for `motores/<id>/vibracion` single triaxial sample (ADXL345)."""

    model_config = ConfigDict(extra="ignore")

    sensor: str = "ADXL345"
    x: float
    y: float
    z: float
    unidad: str = "g"
    t_ms: float | None = None
    t_us: float | None = None
    msg_id: str | int | None = None
    timestamp: str | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_raw(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("El mensaje MQTT de vibración debe ser un objeto JSON.")
        lo, hi = TELEMETRY_SANITY_BOUNDS["vibration_axis_g"]
        cleaned = dict(data)
        for axis in ("x", "y", "z"):
            if axis not in data:
                raise ValueError(f"Falta el eje obligatorio '{axis}' en vibración.")
            aval = _coerce_finite_float(data[axis], axis)
            if aval < lo or aval > hi:
                raise ValueError(
                    f"Eje '{axis}' fuera del rango del acelerómetro [{lo}, {hi}] g: {aval}."
                )
            cleaned[axis] = aval

        sensor_name = data.get("sensor", "ADXL345")
        if not isinstance(sensor_name, str) or not sensor_name.strip():
            raise ValueError("El campo 'sensor' debe ser un texto no vacío.")
        unidad_raw = data.get("unidad", "g")
        if not isinstance(unidad_raw, str) or unidad_raw.strip().lower() != "g":
            raise ValueError(
                f"Unidad inválida para vibración: {unidad_raw!r} (esperado 'g')."
            )
        if data.get("t_ms") is not None:
            cleaned["t_ms"] = _coerce_finite_float(data["t_ms"], "t_ms")
        if data.get("t_us") is not None:
            cleaned["t_us"] = _coerce_finite_float(data["t_us"], "t_us")
        cleaned["sensor"] = sensor_name.strip()
        cleaned["unidad"] = "g"
        return cleaned


class VibracionBlockPoint(BaseModel):
    """Single timed XYZ sample inside `motores/<id>/vibracion/bloque`."""

    model_config = ConfigDict(extra="ignore")

    x: float
    y: float
    z: float
    t_ms: float | None = None
    t_us: float | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_point(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("Cada muestra del bloque debe ser un objeto JSON.")
        lo, hi = TELEMETRY_SANITY_BOUNDS["vibration_axis_g"]
        cleaned = dict(data)
        for axis in ("x", "y", "z"):
            if axis not in data:
                raise ValueError(f"Falta '{axis}' en muestra de bloque.")
            aval = _coerce_finite_float(data[axis], f"muestra.{axis}")
            if aval < lo or aval > hi:
                raise ValueError(
                    f"Muestra '{axis}' fuera de rango [{lo}, {hi}] g: {aval}."
                )
            cleaned[axis] = aval
        if data.get("t_ms") is not None:
            cleaned["t_ms"] = _coerce_finite_float(data["t_ms"], "muestra.t_ms")
        if data.get("t_us") is not None:
            cleaned["t_us"] = _coerce_finite_float(data["t_us"], "muestra.t_us")
        return cleaned


class MqttVibracionBlockPayload(BaseModel):
    """Timed triaxial block payload for frequency/FFT analysis (`motores/<id>/vibracion/bloque`)."""

    model_config = ConfigDict(extra="ignore")

    sensor: str = "ADXL345"
    unidad: str = "g"
    fs_hz: float | None = None
    muestras: list[VibracionBlockPoint]
    timestamps_ms: list[float] | None = None
    msg_id: str | int | None = None
    timestamp: str | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_block(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("El bloque MQTT de vibración debe ser un objeto JSON.")
        cleaned = dict(data)
        if "muestras" not in cleaned and "samples" in cleaned:
            cleaned["muestras"] = cleaned["samples"]
        raw_samples = cleaned.get("muestras")
        if not isinstance(raw_samples, list) or len(raw_samples) == 0:
            raise ValueError(
                "El campo 'muestras' es obligatorio y debe contener al menos 1 muestra."
            )
        if len(raw_samples) > 4096:
            raise ValueError("El bloque excede el límite máximo de 4096 muestras.")

        sensor_name = data.get("sensor", "ADXL345")
        if not isinstance(sensor_name, str) or not sensor_name.strip():
            raise ValueError("El campo 'sensor' debe ser un texto no vacío.")
        unidad_raw = data.get("unidad", "g")
        if not isinstance(unidad_raw, str) or unidad_raw.strip().lower() != "g":
            raise ValueError(f"Unidad inválida en bloque de vibración: {unidad_raw!r}.")

        if data.get("fs_hz") is not None:
            fs_val = _coerce_finite_float(data["fs_hz"], "fs_hz")
            if fs_val < 1.0 or fs_val > 5000.0:
                raise ValueError(f"Frecuencia de muestreo 'fs_hz' fuera de rango: {fs_val}.")
            cleaned["fs_hz"] = fs_val

        if data.get("timestamps_ms") is not None:
            raw_ts_list = data["timestamps_ms"]
            if not isinstance(raw_ts_list, list) or len(raw_ts_list) != len(raw_samples):
                raise ValueError(
                    "'timestamps_ms' debe ser una lista de igual longitud que 'muestras'."
                )
            cleaned["timestamps_ms"] = [
                _coerce_finite_float(v, "timestamps_ms") for v in raw_ts_list
            ]

        cleaned["sensor"] = sensor_name.strip()
        cleaned["unidad"] = "g"
        return cleaned


class MqttRpmPayload(BaseModel):
    """Exact payload for `motores/<id>/rpm` (HALL sensor)."""

    model_config = ConfigDict(extra="ignore")

    sensor: str = "HALL"
    rpm: float
    pulsos: int
    unidad: str = "RPM"
    msg_id: str | int | None = None
    timestamp: str | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_raw(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("El mensaje MQTT de RPM debe ser un objeto JSON.")
        if "rpm" not in data:
            raise ValueError("Falta el campo obligatorio 'rpm'.")
        if "pulsos" not in data:
            raise ValueError("Falta el campo obligatorio 'pulsos'.")

        rpm_val = _coerce_finite_float(data["rpm"], "rpm")
        lo, hi = TELEMETRY_SANITY_BOUNDS["rpm"]
        if rpm_val < lo or rpm_val > hi:
            raise ValueError(f"RPM fuera de límites válidos [{lo}, {hi}]: {rpm_val}.")

        pulsos_val = _coerce_non_negative_int(data["pulsos"], "pulsos")

        sensor_name = data.get("sensor", "HALL")
        if not isinstance(sensor_name, str) or not sensor_name.strip():
            raise ValueError("El campo 'sensor' debe ser un texto no vacío.")
        unidad_raw = data.get("unidad", "RPM")
        if not isinstance(unidad_raw, str) or unidad_raw.strip().upper() != "RPM":
            raise ValueError(
                f"Unidad inválida para velocidad: {unidad_raw!r} (esperado 'RPM')."
            )
        cleaned = dict(data)
        cleaned["sensor"] = sensor_name.strip()
        cleaned["rpm"] = rpm_val
        cleaned["pulsos"] = pulsos_val
        cleaned["unidad"] = "RPM"
        return cleaned


class SamplingConfigUpdateRequest(BaseModel):
    """PUT /api/v1/mqtt/sampling-config request body."""

    model_config = ConfigDict(extra="ignore")

    motor_id: str = PRIMARY_MOTOR_ID
    fs_hz: float = 200.0
    block_size: int = 64
    enabled: bool = True

    @field_validator("motor_id")
    @classmethod
    def validate_motor(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("El campo 'motor_id' no puede estar vacío.")
        return cleaned

    @field_validator("fs_hz")
    @classmethod
    def validate_fs(cls, v: float) -> float:
        fval = _coerce_finite_float(v, "fs_hz")
        if fval < 10.0 or fval > 3200.0:
            raise ValueError(
                "La frecuencia de muestreo ('fs_hz') debe estar entre 10 y 3200 Hz."
            )
        return round(fval, 1)

    @field_validator("block_size")
    @classmethod
    def validate_block_size(cls, v: int) -> int:
        if isinstance(v, bool) or v < 16 or v > 1024:
            raise ValueError(
                "El tamaño de bloque ('block_size') debe estar entre 16 y 1024 muestras."
            )
        return int(v)


# =============================================================================
# Legacy / Unified Telemetry Frame Schemas (current_a is now optional / nullable!)
# =============================================================================


class SensorsPayload(BaseModel):
    """Sensor readings inside a consolidated telemetry frame (`current_a` optional for 3-sensor mode)."""

    model_config = ConfigDict(extra="ignore")

    temperature_c: float
    vibration_mms: float
    vibration_g: float | None = None
    vibration_std_g: float | None = None
    vibration_peak_g: float | None = None
    vibration_crest_factor: float | None = None
    vibration_kurtosis: float | None = None
    vibration_dominant_freq_hz: float | None = None
    vib_x_g: float | None = None
    vib_y_g: float | None = None
    vib_z_g: float | None = None
    current_a: float | None = None
    rpm: float
    pulsos: int | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_raw_sensors(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("El objeto 'sensors' es obligatorio y debe ser un diccionario JSON.")

        required_fields = ("temperature_c", "vibration_mms", "rpm")
        cleaned = dict(data)
        for req in required_fields:
            if req not in cleaned:
                raise ValueError(f"Falta el campo obligatorio 'sensors.{req}'.")
            val = _coerce_finite_float(cleaned[req], f"sensors.{req}")
            lo, hi = TELEMETRY_SANITY_BOUNDS[req]
            if val < lo or val > hi:
                raise ValueError(
                    f"Valor fuera de límites físicos razonables en 'sensors.{req}': {val} "
                    f"(permitido {lo}..{hi})."
                )
            cleaned[req] = val

        # current_a is optional (None when 3-sensor node has no current transducer),
        # but if explicitly provided in JSON as null/NaN/out-of-range, validate strictly!
        if "current_a" in cleaned and cleaned["current_a"] is not None:
            c_val = _coerce_finite_float(cleaned["current_a"], "sensors.current_a")
            c_lo, c_hi = TELEMETRY_SANITY_BOUNDS["current_a"]
            if c_val < c_lo or c_val > c_hi:
                raise ValueError(
                    f"Valor fuera de límites físicos en 'sensors.current_a': {c_val}."
                )
            cleaned["current_a"] = c_val
        else:
            cleaned["current_a"] = None

        optional_floats = (
            "vibration_g",
            "vibration_std_g",
            "vibration_peak_g",
            "vibration_crest_factor",
            "vibration_kurtosis",
            "vibration_dominant_freq_hz",
            "vib_x_g",
            "vib_y_g",
            "vib_z_g",
        )
        for opt in optional_floats:
            if opt in cleaned and cleaned[opt] is not None:
                opt_val = _coerce_finite_float(cleaned[opt], f"sensors.{opt}")
                if opt_val < -100.0 or opt_val > 5000.0:
                    raise ValueError(f"Valor fuera de rango en 'sensors.{opt}': {opt_val}.")
                cleaned[opt] = opt_val

        if "pulsos" in cleaned and cleaned["pulsos"] is not None:
            cleaned["pulsos"] = _coerce_non_negative_int(cleaned["pulsos"], "sensors.pulsos")

        vib_mms = cleaned["vibration_mms"]
        vib_g = cleaned.get("vibration_g")
        if vib_g is None:
            vib_g = round(vib_mms * 0.1103, 4)
            cleaned["vibration_g"] = vib_g

        vib_peak = cleaned.get("vibration_peak_g")
        if vib_peak is None:
            vib_peak = round(max(vib_g * 1.62, 0.0) if vib_g > 0 else 0.0, 4)
            cleaned["vibration_peak_g"] = vib_peak

        if cleaned.get("vibration_crest_factor") is None:
            cleaned["vibration_crest_factor"] = (
                round(vib_peak / vib_g, 3) if vib_g > 1e-4 else 1.414
            )

        if cleaned.get("vibration_kurtosis") is None:
            cleaned["vibration_kurtosis"] = 2.98

        if cleaned.get("vib_x_g") is None:
            cleaned["vib_x_g"] = round(vib_g * 0.62, 4)
        if cleaned.get("vib_y_g") is None:
            cleaned["vib_y_g"] = round(vib_g * 0.68, 4)
        if cleaned.get("vib_z_g") is None:
            cleaned["vib_z_g"] = round(vib_g * 0.38, 4)

        return cleaned

    def to_enriched_dict(self) -> dict[str, Any]:
        return {
            "temperature_c": round(float(self.temperature_c), 3),
            "vibration_mms": round(float(self.vibration_mms), 3),
            "vibration_g": round(float(self.vibration_g or 0.0), 4),
            "vibration_std_g": (
                round(float(self.vibration_std_g), 4)
                if self.vibration_std_g is not None
                else round(float(self.vibration_g or 0.0), 4)
            ),
            "vibration_peak_g": round(float(self.vibration_peak_g or 0.0), 4),
            "vibration_crest_factor": round(float(self.vibration_crest_factor or 1.414), 3),
            "vibration_kurtosis": round(float(self.vibration_kurtosis or 2.98), 3),
            "vibration_dominant_freq_hz": (
                round(float(self.vibration_dominant_freq_hz), 2)
                if self.vibration_dominant_freq_hz is not None
                else None
            ),
            "vib_x_g": round(float(self.vib_x_g or 0.0), 4),
            "vib_y_g": round(float(self.vib_y_g or 0.0), 4),
            "vib_z_g": round(float(self.vib_z_g or 0.0), 4),
            "current_a": (
                round(float(self.current_a), 3) if self.current_a is not None else None
            ),
            "rpm": round(float(self.rpm), 2),
            "pulsos": int(self.pulsos) if self.pulsos is not None else None,
        }


class LocalStatusPayload(BaseModel):
    """Autonomous ESP32/Simulator local alarm status."""

    model_config = ConfigDict(extra="ignore")

    alert_level: str = "normal"
    led_color: str = "verde"
    buzzer_active: bool = False
    relay_cutoff: bool = False
    wifi_rssi_dbm: int = -58
    thresholds_version: int = 1

    @field_validator("alert_level")
    @classmethod
    def validate_alert_level(cls, v: str) -> str:
        norm = v.strip().lower()
        mapping = {
            "normal": "normal",
            "warning": "warning",
            "advertencia": "warning",
            "critical": "critical",
            "critico": "critical",
            "crítico": "critical",
        }
        if norm not in mapping:
            raise ValueError(f"Nivel de alerta inválido: {v!r}.")
        return mapping[norm]


class TelemetryFrame(BaseModel):
    """Consolidated telemetry frame (supports backward compatibility with `motors/+/telemetry`)."""

    model_config = ConfigDict(extra="ignore")

    schema_version: str = "1.0"
    sequence_id: int | None = None
    motor_id: str
    timestamp: str
    is_buffered: bool = False
    operating_mode: str = "normal"
    sensors: SensorsPayload
    local_status: LocalStatusPayload | None = None

    timestamp_epoch: float = Field(default=0.0, exclude=True)
    date_day: str = Field(default="", exclude=True)

    @model_validator(mode="before")
    @classmethod
    def check_frame_structure(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("La trama de telemetría debe ser un objeto JSON.")
        raw_motor = data.get("motor_id")
        if not isinstance(raw_motor, str) or not raw_motor.strip():
            raise ValueError("El campo 'motor_id' es obligatorio y no puede estar vacío.")
        raw_ts = data.get("timestamp")
        if not isinstance(raw_ts, str) or not raw_ts.strip():
            raise ValueError("El campo 'timestamp' es obligatorio y debe ser ISO 8601.")
        if "T" not in raw_ts and "t" not in raw_ts and " " not in raw_ts.strip():
            raise ValueError(
                f"El campo 'timestamp' debe incluir fecha y hora ISO 8601: {raw_ts!r}."
            )
        if "sensors" not in data or data["sensors"] is None:
            raise ValueError("El objeto 'sensors' es obligatorio.")
        if "sequence_id" in data and data["sequence_id"] is not None:
            if isinstance(data["sequence_id"], bool) or not isinstance(
                data["sequence_id"], int
            ):
                raise ValueError("'sequence_id' debe ser un entero.")
        return data

    @model_validator(mode="after")
    def normalize_fields(self) -> "TelemetryFrame":
        self.motor_id = self.motor_id.strip()
        iso_str, epoch, day_str = parse_iso_timestamp(self.timestamp)
        self.timestamp = iso_str
        self.timestamp_epoch = epoch
        self.date_day = day_str
        return self


class TelemetryBatchRequest(BaseModel):
    """Offline resynchronization batch payload."""

    model_config = ConfigDict(extra="ignore")

    motor_id: str = "motor-01"
    frames: list[TelemetryFrame]

    @model_validator(mode="before")
    @classmethod
    def propagate_motor_id(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("El lote de telemetría debe ser un objeto JSON.")
        motor_id = data.get("motor_id", "motor-01")
        if not isinstance(motor_id, str) or not motor_id.strip():
            raise ValueError("El campo 'motor_id' del lote no puede estar vacío.")
        raw_frames = data.get("frames")
        if not isinstance(raw_frames, list):
            raise ValueError("El campo 'frames' es obligatorio y debe ser una lista.")
        injected = []
        for item in raw_frames:
            if isinstance(item, dict) and not item.get("motor_id"):
                merged = dict(item)
                merged["motor_id"] = motor_id.strip()
                injected.append(merged)
            else:
                injected.append(item)
        return {"motor_id": motor_id.strip(), "frames": injected}


class VariableThresholdPair(BaseModel):
    """Warning & critical pair for a single physical variable."""

    model_config = ConfigDict(extra="forbid")

    warning: float
    critical: float

    @model_validator(mode="before")
    @classmethod
    def check_finite_numbers(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("Cada umbral debe ser un objeto { 'warning': float, 'critical': float }.")
        if "warning" not in data or "critical" not in data:
            raise ValueError("Cada variable debe incluir los umbrales 'warning' y 'critical'.")
        return {
            "warning": _coerce_finite_float(data["warning"], "warning"),
            "critical": _coerce_finite_float(data["critical"], "critical"),
        }


class ThresholdsMap(BaseModel):
    """Thresholds for monitored motor variables (CP-09; current_a optional if omitted in 3-sensor UI)."""

    model_config = ConfigDict(extra="forbid")

    temperature_c: VariableThresholdPair
    vibration_mms: VariableThresholdPair
    current_a: VariableThresholdPair = Field(
        default_factory=lambda: VariableThresholdPair(warning=5.5, critical=7.5)
    )
    rpm: VariableThresholdPair

    @model_validator(mode="after")
    def enforce_physical_ranges_and_order(self) -> "ThresholdsMap":
        for var_key, limits in PHYSICAL_THRESHOLD_LIMITS.items():
            pair: VariableThresholdPair = getattr(self, var_key)
            min_v = limits["min"]
            max_v = limits["max"]
            unit = limits["unit"]
            label = limits["label"]

            if pair.warning < min_v or pair.warning > max_v:
                raise ValueError(
                    f"Regla incumplida en {label} ({var_key}): el umbral de advertencia "
                    f"({pair.warning} {unit}) está fuera del rango físico permitido "
                    f"[{min_v}, {max_v}] {unit}."
                )
            if pair.critical < min_v or pair.critical > max_v:
                raise ValueError(
                    f"Regla incumplida en {label} ({var_key}): el umbral crítico "
                    f"({pair.critical} {unit}) está fuera del rango físico permitido "
                    f"[{min_v}, {max_v}] {unit}."
                )
            if pair.critical <= pair.warning:
                raise ValueError(
                    f"Regla incumplida en {label} ({var_key}): el umbral crítico "
                    f"({pair.critical} {unit}) debe ser estrictamente mayor que el "
                    f"umbral de advertencia ({pair.warning} {unit})."
                )
        return self

    def to_dict(self) -> dict[str, dict[str, float]]:
        return {
            "temperature_c": {
                "warning": round(self.temperature_c.warning, 2),
                "critical": round(self.temperature_c.critical, 2),
            },
            "vibration_mms": {
                "warning": round(self.vibration_mms.warning, 2),
                "critical": round(self.vibration_mms.critical, 2),
            },
            "current_a": {
                "warning": round(self.current_a.warning, 2),
                "critical": round(self.current_a.critical, 2),
            },
            "rpm": {
                "warning": round(self.rpm.warning, 2),
                "critical": round(self.rpm.critical, 2),
            },
        }


class NotificationConfigPayload(BaseModel):
    """Remote notification & anti-spam configuration."""

    model_config = ConfigDict(extra="ignore")

    recipient_email: str = "mantenimiento@planta.local"
    cooldown_seconds: int = 300
    smtp_enabled: bool | None = None

    @field_validator("recipient_email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        email = v.strip()
        if not email or "@" not in email:
            raise ValueError(
                "El correo destinatario ('recipient_email') debe tener un formato válido con '@'."
            )
        return email

    @field_validator("cooldown_seconds")
    @classmethod
    def validate_cooldown(cls, v: int) -> int:
        if isinstance(v, bool) or v < 0 or v > 86400:
            raise ValueError(
                "La ventana anti-spam ('cooldown_seconds') debe estar entre 0 y 86400 segundos."
            )
        return int(v)


class ThresholdsUpdateRequest(BaseModel):
    """PUT /api/v1/thresholds request body."""

    model_config = ConfigDict(extra="ignore")

    motor_id: str = PRIMARY_MOTOR_ID
    thresholds: ThresholdsMap
    notification_config: NotificationConfigPayload | None = None

    @field_validator("motor_id")
    @classmethod
    def validate_motor(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("El campo 'motor_id' no puede estar vacío.")
        return cleaned

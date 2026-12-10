"""Deterministic multivariable motor dataset & domain feature engineering (Phase 3: 3-Sensor MQTT).

Supports:
1. Primary **3-Sensor Real MQTT Mode** (`DS18B20` temperature + `ADXL345` gravity-removed
   triaxial vibration + `HALL` RPM — NO `current_a` required).
2. Full **4-Sensor Compatibility Mode** when `current_a` is also provided.

Guarantees:
- Fixed deterministic seed (`SEED = 42`).
- Gravity removal on raw triaxial accelerometer blocks (`x, y, z` in `g` where static
  Earth gravity ~1.0 g is subtracted per axis before computing dynamic RMS, std, peak,
  crest factor, kurtosis, and dynamic axis energy ratios).
- Strict validation distinguishing missing/`null`/`NaN` sensor inputs (`InsufficientSensorDataError`)
  from out-of-range/corrupt sensor inputs (`SensorValidationError`).
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

import numpy as np

SEED: int = 42

# Official 5 classes from contracts/schemas.md section 3.1
CLASS_NAMES: list[str] = [
    "normal",
    "desbalance",
    "sobrecalentamiento",
    "sobrecarga",
    "desgaste_rodamiento",
]

CLASS_TO_INDEX: dict[str, int] = {name: idx for idx, name in enumerate(CLASS_NAMES)}
INDEX_TO_CLASS: dict[int, str] = {idx: name for idx, name in enumerate(CLASS_NAMES)}

CLASS_METADATA: dict[str, dict[str, str]] = {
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
            "Reducir carga mecánica acoplada, revisar atascos en transmisión y verificar deslizamiento de velocidad del rotor."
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

# Broad physical sanity bounds (DS18B20 -40..150 C catches -127 C wire-fault; ADXL345 +/-16g; Hall 0..10000 RPM)
SANITY_LIMITS: dict[str, tuple[float, float]] = {
    "temperature_c": (-40.0, 150.0),
    "vibration_mms": (0.0, 100.0),
    "vibration_g": (0.0, 50.0),
    "vibration_std_g": (0.0, 50.0),
    "vibration_peak_g": (0.0, 150.0),
    "vibration_crest_factor": (0.5, 40.0),
    "vibration_kurtosis": (0.5, 60.0),
    "vibration_dominant_freq_hz": (0.0, 5000.0),
    "vib_x_g": (-50.0, 50.0),
    "vib_y_g": (-50.0, 50.0),
    "vib_z_g": (-50.0, 50.0),
    "vib_dynamic_x_g": (-50.0, 50.0),
    "vib_dynamic_y_g": (-50.0, 50.0),
    "vib_dynamic_z_g": (-50.0, 50.0),
    "rpm": (0.0, 10000.0),
    "current_a": (0.0, 50.0),
}

# Primary 20-feature domain vector for 3-Sensor MQTT mode (NO current_a!)
FEATURE_NAMES_3VARS: list[str] = [
    "temperature_c",
    "vibration_mms",
    "vibration_g",
    "vibration_std_g",
    "vibration_peak_g",
    "vibration_crest_factor",
    "vibration_kurtosis",
    "vib_dyn_x_g",
    "vib_dyn_y_g",
    "vib_dyn_z_g",
    "radial_vibration_ratio",
    "axial_to_radial_ratio",
    "impulsiveness_index",
    "rpm",
    "slip_ratio",
    "speed_deviation_ratio",
    "temp_per_rpm_ratio",
    "vib_per_rpm_ratio",
    "slip_vibration_load_index",
    "freq_to_shaft_ratio",
]

# Extended 23-feature domain vector when optional `current_a` IS provided (4-Sensor mode)
FEATURE_NAMES_4VARS: list[str] = FEATURE_NAMES_3VARS + [
    "current_a",
    "thermal_per_amp",
    "electromechanical_load_proxy",
]

# Backward-compatible alias pointing to primary 3-sensor features
FEATURE_NAMES: list[str] = FEATURE_NAMES_3VARS

SYNCHRONOUS_RPM: float = 1800.0
NOMINAL_RATED_RPM: float = 1750.0
AMBIENT_TEMP_C: float = 25.0

# Broadband velocity/acceleration conversion (~0.112 g per mm/s around 28-30 Hz motor frame band)
G_PER_MMS_RATIO: float = 0.112


class SensorValidationError(ValueError):
    """Raised when sensor telemetry contains corrupt types, Infinity, or out-of-bounds values."""


class InsufficientSensorDataError(SensorValidationError):
    """Raised when any of the 3 required core sensor inputs (Temp, dynamic Vib, RPM) is missing/null/NaN."""


def _is_nan_token(value: Any) -> bool:
    if isinstance(value, (float, np.floating)) and math.isnan(float(value)):
        return True
    if isinstance(value, str) and value.strip().lower() in {"nan", "-nan", "+nan", "null", "none", ""}:
        return True
    return False


def _validate_numeric(
    name: str,
    value: Any,
    bounds: tuple[float, float],
    *,
    is_core_required: bool = False,
) -> float:
    """Validate finite numeric value within physical sanity bounds."""
    if value is None or _is_nan_token(value):
        if is_core_required:
            raise InsufficientSensorDataError(
                f"Variable requerida '{name}' faltante, nula o NaN."
            )
        raise SensorValidationError(f"El campo '{name}' contiene un valor nulo o NaN.")

    if isinstance(value, bool) or not isinstance(value, (int, float, np.number)):
        raise SensorValidationError(
            f"El campo '{name}' tiene tipo inválido ({type(value).__name__}); se requiere valor numérico."
        )

    numeric = float(value)
    if math.isnan(numeric):
        if is_core_required:
            raise InsufficientSensorDataError(f"Variable requerida '{name}' contiene NaN.")
        raise SensorValidationError(f"El campo '{name}' contiene NaN.")
    if not math.isfinite(numeric):
        raise SensorValidationError(f"El campo '{name}' contiene Infinity.")

    low, high = bounds
    if numeric < low or numeric > high:
        raise SensorValidationError(
            f"El campo '{name}' ({numeric}) está fuera de los límites físicos [{low}, {high}]."
        )
    return numeric


def compute_gravity_removed_window_stats(
    samples: Sequence[Mapping[str, Any]],
    fs_hz: float | None = None,
) -> dict[str, float] | None:
    """Compute gravity-removed dynamic vibration metrics from >= 2 raw triaxial ADXL345 samples.

    Subtracts per-axis DC mean (static Earth gravity ~1g, e.g. z ~ 0.998 g) so static orientation
    is never confused with mechanical vibration.
    """
    xyz_rows: list[tuple[float, float, float]] = []
    timestamps_ms: list[float] = []

    for item in samples:
        if not isinstance(item, Mapping):
            continue
        src = item.get("sensors", item)
        if not isinstance(src, Mapping):
            continue

        rx = src.get("vib_dynamic_x_g", src.get("vib_x_g", src.get("x")))
        ry = src.get("vib_dynamic_y_g", src.get("vib_y_g", src.get("y")))
        rz = src.get("vib_dynamic_z_g", src.get("vib_z_g", src.get("z")))
        if rx is None or ry is None or rz is None:
            continue

        vx = _validate_numeric("vib_x_g", rx, (-50.0, 50.0))
        vy = _validate_numeric("vib_y_g", ry, (-50.0, 50.0))
        vz = _validate_numeric("vib_z_g", rz, (-50.0, 50.0))
        xyz_rows.append((vx, vy, vz))

        t_ms = src.get("t_ms")
        if isinstance(t_ms, (int, float)) and not isinstance(t_ms, bool) and math.isfinite(float(t_ms)):
            timestamps_ms.append(float(t_ms))

    if len(xyz_rows) < 2:
        return None

    arr = np.asarray(xyz_rows, dtype=np.float64)  # shape (N, 3)
    # Subtract per-axis mean (static 1g gravity component)
    dyn = arr - np.mean(arr, axis=0, keepdims=True)

    dx_rms = float(np.sqrt(np.mean(dyn[:, 0] ** 2)))
    dy_rms = float(np.sqrt(np.mean(dyn[:, 1] ** 2)))
    dz_rms = float(np.sqrt(np.mean(dyn[:, 2] ** 2)))

    mag = np.sqrt(np.sum(dyn ** 2, axis=1))
    vib_g = float(np.sqrt(np.mean(mag ** 2)))
    vib_std_g = float(np.std(dyn, ddof=0) * math.sqrt(3.0))
    peak_g = float(np.max(mag))
    crest = float(np.clip(peak_g / max(vib_g, 1e-5), 1.0, 25.0))

    # Average axial excess->Pearson kurtosis across dynamic axes (Gaussian ~ 3.0)
    axis_kurts: list[float] = []
    for col in range(3):
        s = float(np.std(dyn[:, col]))
        if s > 1e-6:
            k = float(np.mean(((dyn[:, col] - np.mean(dyn[:, col])) / s) ** 4))
            axis_kurts.append(float(np.clip(k, 1.2, 30.0)))
    kurtosis = float(np.mean(axis_kurts)) if axis_kurts else 2.98

    dom_freq_hz: float | None = None
    eff_fs = fs_hz
    if eff_fs is None and len(timestamps_ms) == len(xyz_rows) and len(timestamps_ms) >= 16:
        dt_ms = float(np.median(np.diff(timestamps_ms)))
        if dt_ms > 0.05:
            eff_fs = 1000.0 / dt_ms

    if eff_fs is not None and eff_fs > 1.0 and len(xyz_rows) >= 16:
        dominant_axis = int(np.argmax([dx_rms, dy_rms, dz_rms]))
        sig = dyn[:, dominant_axis]
        spec = np.abs(np.fft.rfft(sig * np.hanning(len(sig))))
        freqs = np.fft.rfftfreq(len(sig), d=1.0 / eff_fs)
        if len(spec) > 1:
            spec[0] = 0.0
            peak_bin = int(np.argmax(spec))
            if spec[peak_bin] > 1e-5:
                dom_freq_hz = float(freqs[peak_bin])

    result: dict[str, float] = {
        "vibration_g": vib_g,
        "vibration_std_g": max(vib_std_g, vib_g * 0.85),
        "vibration_mms": vib_g / G_PER_MMS_RATIO,
        "vibration_peak_g": max(peak_g, vib_g * 1.05),
        "vibration_crest_factor": crest,
        "vibration_kurtosis": kurtosis,
        "vib_dyn_x_g": dx_rms,
        "vib_dyn_y_g": dy_rms,
        "vib_dyn_z_g": dz_rms,
    }
    if dom_freq_hz is not None:
        result["vibration_dominant_freq_hz"] = dom_freq_hz
    return result


def validate_and_enrich_sensors(
    raw_sensors: Mapping[str, Any],
    window: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, float | None]:
    """Validate 3 required core modalities (Temperature, Dynamic Vibration, RPM) + optional Current.

    Raises:
    - `InsufficientSensorDataError` (HTTP 422 `insufficient_data`) if `temperature_c`, `rpm`, or
      dynamic vibration (`vibration_g` / `vibration_mms` / `>=2`-sample triaxial `window`) is missing,
      `None`, or `NaN`.
    - `SensorValidationError` (HTTP 422) if any provided field has corrupt type, `Infinity`, or is
      outside broad physical sanity bounds.
    """
    if not isinstance(raw_sensors, Mapping):
        raise InsufficientSensorDataError(
            "El objeto 'sensors' es nulo o no fue proporcionado."
        )

    # 1. Temperature (accept `temperature_c` or raw MQTT `temperatura`)
    raw_temp = (
        raw_sensors["temperature_c"]
        if "temperature_c" in raw_sensors
        else raw_sensors.get("temperatura")
    )
    temperature_c = _validate_numeric(
        "temperature_c",
        raw_temp,
        SANITY_LIMITS["temperature_c"],
        is_core_required=True,
    )

    # 2. Rotational Speed (RPM)
    if "rpm" not in raw_sensors:
        raise InsufficientSensorDataError("Variable requerida 'rpm' faltante en 'sensors'.")
    rpm = _validate_numeric(
        "rpm",
        raw_sensors.get("rpm"),
        SANITY_LIMITS["rpm"],
        is_core_required=True,
    )

    # 3. Optional Current (`current_a` is optional/nullable in 3-sensor MQTT mode!)
    current_a: float | None = None
    if "current_a" in raw_sensors and raw_sensors.get("current_a") is not None:
        if _is_nan_token(raw_sensors.get("current_a")):
            raise SensorValidationError("El campo opcional 'current_a' contiene NaN.")
        current_a = _validate_numeric(
            "current_a",
            raw_sensors.get("current_a"),
            SANITY_LIMITS["current_a"],
            is_core_required=False,
        )

    # Reject explicit NaN on primary vibration fields immediately
    for vib_key in ("vibration_g", "vibration_mms", "vibration_std_g"):
        if vib_key in raw_sensors and raw_sensors.get(vib_key) is not None:
            if _is_nan_token(raw_sensors.get(vib_key)):
                raise InsufficientSensorDataError(
                    f"Variable de vibración '{vib_key}' contiene NaN."
                )

    has_vib_g = raw_sensors.get("vibration_g") is not None
    has_vib_mms = raw_sensors.get("vibration_mms") is not None

    # Validate window items if provided
    window_xyz_stats: dict[str, float] | None = None
    if window:
        fs_hint = raw_sensors.get("fs_hz")
        fs_val = (
            float(fs_hint)
            if isinstance(fs_hint, (int, float)) and not isinstance(fs_hint, bool) and fs_hint > 0
            else None
        )
        window_xyz_stats = compute_gravity_removed_window_stats(window, fs_hz=fs_val)

    if not has_vib_g and not has_vib_mms and window_xyz_stats is None:
        raise InsufficientSensorDataError(
            "Falta medición de vibración dinámica ('vibration_g', 'vibration_mms' o ventana 'window' >= 2 muestras)."
        )

    vib_g_val: float | None = None
    vib_mms_val: float | None = None

    if has_vib_g:
        vib_g_val = _validate_numeric(
            "vibration_g",
            raw_sensors.get("vibration_g"),
            SANITY_LIMITS["vibration_g"],
            is_core_required=True,
        )
    if has_vib_mms:
        vib_mms_val = _validate_numeric(
            "vibration_mms",
            raw_sensors.get("vibration_mms"),
            SANITY_LIMITS["vibration_mms"],
            is_core_required=True,
        )

    if vib_g_val is None and vib_mms_val is not None:
        vib_g_val = vib_mms_val * G_PER_MMS_RATIO
    elif vib_mms_val is None and vib_g_val is not None:
        vib_mms_val = vib_g_val / G_PER_MMS_RATIO
    elif vib_g_val is None and vib_mms_val is None and window_xyz_stats is not None:
        vib_g_val = window_xyz_stats["vibration_g"]
        vib_mms_val = window_xyz_stats["vibration_mms"]

    assert vib_g_val is not None and vib_mms_val is not None

    # Validate remaining optional vibration scalars if present
    opt_vals: dict[str, float | None] = {}
    for opt_field in (
        "vibration_std_g",
        "vibration_peak_g",
        "vibration_crest_factor",
        "vibration_kurtosis",
        "vibration_dominant_freq_hz",
        "vib_x_g",
        "vib_y_g",
        "vib_z_g",
        "vib_dynamic_x_g",
        "vib_dynamic_y_g",
        "vib_dynamic_z_g",
    ):
        rv = raw_sensors.get(opt_field)
        if rv is None:
            opt_vals[opt_field] = None
        else:
            opt_vals[opt_field] = _validate_numeric(
                opt_field, rv, SANITY_LIMITS[opt_field], is_core_required=False
            )

    vib_std_g = (
        opt_vals["vibration_std_g"]
        if opt_vals["vibration_std_g"] is not None
        else (
            window_xyz_stats["vibration_std_g"]
            if window_xyz_stats is not None
            else vib_g_val * 0.96
        )
    )

    if opt_vals["vibration_crest_factor"] is not None:
        crest = opt_vals["vibration_crest_factor"]
        peak_g = (
            opt_vals["vibration_peak_g"]
            if opt_vals["vibration_peak_g"] is not None
            else vib_g_val * crest
        )
    elif opt_vals["vibration_peak_g"] is not None:
        peak_g = opt_vals["vibration_peak_g"]
        crest = float(np.clip(peak_g / max(vib_g_val, 1e-4), 1.0, 25.0))
    elif window_xyz_stats is not None:
        crest = window_xyz_stats["vibration_crest_factor"]
        peak_g = window_xyz_stats["vibration_peak_g"]
    else:
        crest = 1.64
        peak_g = vib_g_val * crest

    kurtosis = (
        opt_vals["vibration_kurtosis"]
        if opt_vals["vibration_kurtosis"] is not None
        else (
            window_xyz_stats["vibration_kurtosis"]
            if window_xyz_stats is not None
            else 2.98
        )
    )

    # Gravity-safe dynamic triaxial decomposition:
    # 1. Prefer explicit `vib_dynamic_{x,y,z}_g` from backend gravity filter.
    # 2. Else use gravity-removed window stats if available.
    # 3. Else inspect `vib_{x,y,z}_g`: if vector norm ~1.0g while dynamic `vib_g_val` is small,
    #    raw static gravity is present -> DO NOT feed 1g gravity as dynamic vibration!
    if (
        opt_vals["vib_dynamic_x_g"] is not None
        and opt_vals["vib_dynamic_y_g"] is not None
        and opt_vals["vib_dynamic_z_g"] is not None
    ):
        dx_g = abs(opt_vals["vib_dynamic_x_g"])
        dy_g = abs(opt_vals["vib_dynamic_y_g"])
        dz_g = abs(opt_vals["vib_dynamic_z_g"])
    elif window_xyz_stats is not None:
        dx_g = window_xyz_stats["vib_dyn_x_g"]
        dy_g = window_xyz_stats["vib_dyn_y_g"]
        dz_g = window_xyz_stats["vib_dyn_z_g"]
    elif (
        opt_vals["vib_x_g"] is not None
        and opt_vals["vib_y_g"] is not None
        and opt_vals["vib_z_g"] is not None
    ):
        rx = float(opt_vals["vib_x_g"])
        ry = float(opt_vals["vib_y_g"])
        rz = float(opt_vals["vib_z_g"])
        raw_norm = math.sqrt(rx * rx + ry * ry + rz * rz)
        if 0.72 <= raw_norm <= 1.30 and vib_g_val < 0.55 * raw_norm:
            # Raw ADXL345 frame carrying static ~1g Earth gravity -> use dynamic decomposition
            dx_g = vib_g_val * 0.62
            dy_g = vib_g_val * 0.68
            dz_g = vib_g_val * 0.39
        else:
            dx_g = abs(rx)
            dy_g = abs(ry)
            dz_g = abs(rz)
    else:
        dx_g = vib_g_val * 0.62
        dy_g = vib_g_val * 0.68
        dz_g = vib_g_val * 0.39

    dom_freq = (
        opt_vals["vibration_dominant_freq_hz"]
        if opt_vals["vibration_dominant_freq_hz"] is not None
        else (
            window_xyz_stats.get("vibration_dominant_freq_hz")
            if window_xyz_stats is not None
            else None
        )
    )

    return {
        "temperature_c": temperature_c,
        "vibration_mms": vib_mms_val,
        "vibration_g": vib_g_val,
        "vibration_std_g": vib_std_g,
        "vibration_peak_g": peak_g,
        "vibration_crest_factor": crest,
        "vibration_kurtosis": kurtosis,
        "vib_dyn_x_g": dx_g,
        "vib_dyn_y_g": dy_g,
        "vib_dyn_z_g": dz_g,
        "vibration_dominant_freq_hz": dom_freq,
        "rpm": rpm,
        "current_a": current_a,
    }


def extract_features_3vars(enriched: Mapping[str, Any]) -> np.ndarray:
    """Compute the primary 20-feature 3-sensor domain vector (Temperature + Dynamic Vib + RPM)."""
    temp_c = float(enriched["temperature_c"])
    vib_mms = float(enriched["vibration_mms"])
    vib_g = float(enriched["vibration_g"])
    vib_std_g = float(enriched.get("vibration_std_g", vib_g * 0.96))
    peak_g = float(enriched["vibration_peak_g"])
    crest = float(enriched["vibration_crest_factor"])
    kurtosis = float(enriched["vibration_kurtosis"])
    dx = abs(float(enriched.get("vib_dyn_x_g", enriched.get("vib_x_g", vib_g * 0.62))))
    dy = abs(float(enriched.get("vib_dyn_y_g", enriched.get("vib_y_g", vib_g * 0.68))))
    dz = abs(float(enriched.get("vib_dyn_z_g", enriched.get("vib_z_g", vib_g * 0.39))))
    rpm = float(enriched["rpm"])

    triaxial_energy = dx * dx + dy * dy + dz * dz + 1e-6
    radial_energy = dx * dx + dy * dy
    radial_ratio = radial_energy / triaxial_energy
    axial_to_radial = dz / (math.sqrt(radial_energy) + 1e-4)
    impulsiveness = crest * kurtosis

    slip_ratio = max(0.0, (SYNCHRONOUS_RPM - rpm) / SYNCHRONOUS_RPM)
    speed_dev_ratio = (NOMINAL_RATED_RPM - rpm) / NOMINAL_RATED_RPM

    temp_per_rpm = temp_c / (rpm + 1.0)
    vib_per_rpm = vib_mms / (rpm + 1.0)
    slip_vib_load_index = vib_mms * (1.0 + 6.0 * max(0.0, speed_dev_ratio))

    shaft_freq_hz = max(rpm / 60.0, 1.0)
    dom_freq = enriched.get("vibration_dominant_freq_hz")
    if dom_freq is not None and float(dom_freq) > 0.0:
        freq_to_shaft_ratio = float(np.clip(float(dom_freq) / shaft_freq_hz, 0.2, 18.0))
    else:
        # Neutral physics-consistent harmonic proxy when single-sample telemetry has no FFT block
        freq_to_shaft_ratio = float(
            np.clip(1.0 + 0.55 * max(0.0, kurtosis - 3.3) + 0.45 * max(0.0, crest - 2.3), 0.8, 12.0)
        )

    return np.array(
        [
            temp_c,
            vib_mms,
            vib_g,
            vib_std_g,
            peak_g,
            crest,
            kurtosis,
            dx,
            dy,
            dz,
            radial_ratio,
            axial_to_radial,
            impulsiveness,
            rpm,
            slip_ratio,
            speed_dev_ratio,
            temp_per_rpm,
            vib_per_rpm,
            slip_vib_load_index,
            freq_to_shaft_ratio,
        ],
        dtype=np.float64,
    )


def extract_features_4vars(enriched: Mapping[str, Any]) -> np.ndarray:
    """Compute the extended 23-feature 4-sensor domain vector when `current_a` is provided."""
    base_3 = extract_features_3vars(enriched)
    temp_c = float(enriched["temperature_c"])
    rpm = float(enriched["rpm"])
    current_a = float(enriched["current_a"])
    speed_dev_ratio = (NOMINAL_RATED_RPM - rpm) / NOMINAL_RATED_RPM
    safe_curr = max(current_a, 0.35)
    thermal_per_amp = temp_c / safe_curr
    load_proxy = current_a * (1.0 + 4.0 * max(0.0, speed_dev_ratio))
    extra = np.array([current_a, thermal_per_amp, load_proxy], dtype=np.float64)
    return np.concatenate([base_3, extra])


def extract_features(
    raw_sensors: Mapping[str, Any],
    window: Sequence[Mapping[str, Any]] | None = None,
) -> tuple[np.ndarray, np.ndarray | None, dict[str, Any], list[dict[str, Any]]]:
    """Validate `sensors` + optional `window` and extract 3-sensor (and optional 4-sensor) features."""
    if window is not None and not isinstance(window, Sequence):
        raise SensorValidationError("El campo 'window' debe ser una lista de lecturas.")

    current_enriched = validate_and_enrich_sensors(raw_sensors, window=window)
    enriched_window: list[dict[str, Any]] = []

    if window:
        for item in list(window)[-20:]:
            candidate = item.get("sensors", item) if isinstance(item, Mapping) else item
            if isinstance(candidate, Mapping) and (
                "temperature_c" in candidate or "temperatura" in candidate
            ) and "rpm" in candidate and (
                "vibration_g" in candidate or "vibration_mms" in candidate
            ):
                enriched_window.append(validate_and_enrich_sensors(candidate))

    if enriched_window:
        blended: dict[str, Any] = dict(current_enriched)
        numeric_keys = (
            "temperature_c",
            "vibration_mms",
            "vibration_g",
            "vibration_std_g",
            "vibration_peak_g",
            "vibration_crest_factor",
            "vibration_kurtosis",
            "vib_dyn_x_g",
            "vib_dyn_y_g",
            "vib_dyn_z_g",
            "rpm",
        )
        for key in numeric_keys:
            latest_val = float(current_enriched[key])
            win_mean = float(np.mean([float(w[key]) for w in enriched_window]))
            blended[key] = 0.72 * latest_val + 0.28 * win_mean
        if current_enriched.get("current_a") is not None and all(
            w.get("current_a") is not None for w in enriched_window
        ):
            win_curr = float(np.mean([float(w["current_a"]) for w in enriched_window]))
            blended["current_a"] = 0.72 * float(current_enriched["current_a"]) + 0.28 * win_curr
        target_for_features = blended
    else:
        target_for_features = current_enriched

    features_3 = extract_features_3vars(target_for_features)
    features_4 = (
        extract_features_4vars(target_for_features)
        if target_for_features.get("current_a") is not None
        else None
    )
    return features_3, features_4, current_enriched, enriched_window


def _apply_r02_sensor_noise(
    rng: np.random.Generator,
    sample: dict[str, float | None],
    noise_scale: float = 1.0,
) -> dict[str, float | None]:
    """Apply realistic metrological sensor tolerances (DS18B20 +/-1C, ADXL345 +/-8%, Hall +/-2%)."""
    temp_c = float(
        np.clip(float(sample["temperature_c"]) + rng.normal(0.0, 0.48 * noise_scale), 18.0, 96.0)
    )
    vib_rel = 1.0 + rng.normal(0.0, 0.038 * noise_scale)
    vib_mms = float(np.clip(float(sample["vibration_mms"]) * vib_rel, 0.04, 22.0))
    vib_g = float(
        np.clip(
            float(sample["vibration_g"]) * (1.0 + rng.normal(0.0, 0.042 * noise_scale)),
            0.004,
            4.0,
        )
    )
    vib_std_g = float(
        np.clip(vib_g * rng.uniform(0.91, 1.04), 0.003, 4.0)
    )
    crest = float(
        np.clip(
            float(sample["vibration_crest_factor"]) + rng.normal(0.0, 0.11 * noise_scale),
            1.15,
            6.5,
        )
    )
    peak_g = float(
        np.clip(
            vib_g * crest * (1.0 + rng.normal(0.0, 0.03 * noise_scale)),
            vib_g * 1.05,
            8.0,
        )
    )
    kurtosis = float(
        np.clip(
            float(sample["vibration_kurtosis"]) + rng.normal(0.0, 0.22 * noise_scale),
            1.8,
            14.0,
        )
    )
    dx = float(np.clip(float(sample["vib_dyn_x_g"]) * (1.0 + rng.normal(0.0, 0.045 * noise_scale)), 0.002, 3.5))
    dy = float(np.clip(float(sample["vib_dyn_y_g"]) * (1.0 + rng.normal(0.0, 0.045 * noise_scale)), 0.002, 3.5))
    dz = float(np.clip(float(sample["vib_dyn_z_g"]) * (1.0 + rng.normal(0.0, 0.045 * noise_scale)), 0.002, 3.5))
    current_a = float(
        np.clip(
            float(sample["current_a"]) * (1.0 + rng.normal(0.0, 0.024 * noise_scale)),
            0.25,
            12.5,
        )
    )
    rpm = float(
        np.clip(
            float(sample["rpm"]) * (1.0 + rng.normal(0.0, 0.009 * noise_scale)),
            300.0,
            3550.0,
        )
    )

    dom_freq = sample.get("vibration_dominant_freq_hz")
    if dom_freq is not None:
        dom_freq = round(float(np.clip(float(dom_freq) * (1.0 + rng.normal(0.0, 0.02)), 2.0, 1000.0)), 2)

    return {
        "temperature_c": round(temp_c, 3),
        "vibration_mms": round(vib_mms, 3),
        "vibration_g": round(vib_g, 4),
        "vibration_std_g": round(vib_std_g, 4),
        "vibration_peak_g": round(peak_g, 4),
        "vibration_crest_factor": round(crest, 3),
        "vibration_kurtosis": round(kurtosis, 3),
        "vib_dyn_x_g": round(dx, 4),
        "vib_dyn_y_g": round(dy, 4),
        "vib_dyn_z_g": round(dz, 4),
        "vibration_dominant_freq_hz": dom_freq,
        "current_a": round(current_a, 3),
        "rpm": round(rpm, 2),
    }


def _decompose_triaxial(
    rng: np.random.Generator,
    vib_g: float,
    z_energy_share: float,
) -> tuple[float, float, float]:
    z_share = float(np.clip(z_energy_share, 0.03, 0.72))
    radial_share = 1.0 - z_share
    x_frac_of_radial = float(rng.uniform(0.38, 0.62))
    dx = vib_g * math.sqrt(radial_share * x_frac_of_radial)
    dy = vib_g * math.sqrt(radial_share * (1.0 - x_frac_of_radial))
    dz = vib_g * math.sqrt(z_share)
    return dx, dy, dz


def _sample_single_class_record(
    rng: np.random.Generator,
    class_name: str,
    regime_roll: float,
) -> dict[str, float | None]:
    """Sample one realistic physical motor state across 3-sensor & 4-sensor variables."""
    has_fft = bool(rng.random() < 0.50)

    if class_name == "normal":
        if regime_roll < 0.54:
            # Nominal steady-state operation (`contracts/schemas.md` §3.1: 38-52 C, 0.8-2.2 mm/s)
            temp_c = rng.uniform(38.0, 52.0)
            vib_mms = rng.uniform(0.8, 2.2)
            vib_g = vib_mms * rng.uniform(0.102, 0.122)
            crest = rng.uniform(1.40, 1.82)
            kurtosis = rng.uniform(2.70, 3.32)
            current_a = rng.uniform(2.0, 3.8)
            rpm = rng.uniform(1720.0, 1780.0)
            z_share = rng.uniform(0.11, 0.21)
        elif regime_roll < 0.74:
            # Cool bench / startup steady operation (e.g. real ESP32 lab temp 22-38 C, quiet sinusoidal-to-Gaussian vib)
            temp_c = rng.uniform(22.0, 38.0)
            vib_mms = rng.uniform(0.05, 1.35)
            vib_g = vib_mms * rng.uniform(0.104, 0.122)
            crest = rng.uniform(1.32, 1.82)
            kurtosis = rng.uniform(1.48, 3.28)
            current_a = rng.uniform(1.8, 3.1)
            rpm = rng.uniform(1725.0, 1785.0)
            z_share = rng.uniform(0.10, 0.24)
        elif regime_roll < 0.89:
            # Warm ambient / transient sensor noise near static scalar thresholds
            sub = rng.integers(0, 2)
            if sub == 0:
                temp_c = rng.uniform(58.5, 62.5)
                vib_mms = rng.uniform(1.0, 2.4)
                current_a = rng.uniform(3.1, 4.2)
                rpm = rng.uniform(1718.0, 1765.0)
            else:
                temp_c = rng.uniform(41.0, 53.5)
                vib_mms = rng.uniform(4.45, 4.90)
                current_a = rng.uniform(2.5, 3.8)
                rpm = rng.uniform(1722.0, 1770.0)
            vib_g = vib_mms * rng.uniform(0.102, 0.120)
            crest = rng.uniform(1.42, 1.85)
            kurtosis = rng.uniform(2.72, 3.30)
            z_share = rng.uniform(0.12, 0.21)
        else:
            # Coupled heavy-duty transition boundary (~6% realistic inter-class overlap)
            mode = rng.integers(0, 4)
            if mode == 0:
                temp_c = rng.uniform(60.5, 65.5)
                vib_mms = rng.uniform(1.9, 3.3)
                current_a = rng.uniform(3.5, 4.6)
                rpm = rng.uniform(1698.0, 1745.0)
                crest = rng.uniform(1.55, 2.02)
                kurtosis = rng.uniform(2.8, 3.5)
                z_share = rng.uniform(0.12, 0.22)
            elif mode == 1:
                temp_c = rng.uniform(45.0, 55.5)
                vib_mms = rng.uniform(4.1, 5.2)
                current_a = rng.uniform(3.0, 4.2)
                rpm = rng.uniform(1702.0, 1750.0)
                crest = rng.uniform(1.55, 2.08)
                kurtosis = rng.uniform(2.7, 3.4)
                z_share = rng.uniform(0.07, 0.14)
            elif mode == 2:
                temp_c = rng.uniform(54.0, 61.5)
                vib_mms = rng.uniform(2.6, 4.0)
                current_a = rng.uniform(5.4, 6.3)
                rpm = rng.uniform(1595.0, 1665.0)
                crest = rng.uniform(1.55, 2.05)
                kurtosis = rng.uniform(2.8, 3.5)
                z_share = rng.uniform(0.12, 0.22)
            else:
                temp_c = rng.uniform(49.0, 57.5)
                vib_mms = rng.uniform(3.2, 4.3)
                current_a = rng.uniform(3.0, 4.1)
                rpm = rng.uniform(1695.0, 1745.0)
                crest = rng.uniform(2.45, 3.00)
                kurtosis = rng.uniform(3.8, 4.7)
                z_share = rng.uniform(0.24, 0.35)
            vib_g = vib_mms * rng.uniform(0.105, 0.125)
        freq_mult = rng.uniform(0.95, 1.08)

    elif class_name == "desbalance":
        if regime_roll < 0.75:
            temp_c = rng.uniform(42.0, 58.0)
            vib_mms = rng.uniform(4.8, 9.5)
            vib_g = vib_mms * rng.uniform(0.112, 0.132)
            crest = rng.uniform(1.50, 2.20)
            kurtosis = rng.uniform(2.50, 3.40)
            current_a = rng.uniform(3.0, 4.6)
            rpm = rng.uniform(1680.0, 1750.0)
            z_share = rng.uniform(0.04, 0.12)
        elif regime_roll < 0.90:
            temp_c = rng.uniform(41.0, 54.5)
            vib_mms = rng.uniform(3.60, 4.75)
            vib_g = vib_mms * rng.uniform(0.110, 0.128)
            crest = rng.uniform(1.55, 2.15)
            kurtosis = rng.uniform(2.55, 3.35)
            current_a = rng.uniform(2.9, 4.2)
            rpm = rng.uniform(1692.0, 1748.0)
            z_share = rng.uniform(0.04, 0.11)
        else:
            temp_c = rng.uniform(54.0, 64.5)
            vib_mms = rng.uniform(4.5, 7.5)
            vib_g = vib_mms * rng.uniform(0.115, 0.135)
            crest = rng.uniform(2.35, 3.05)
            kurtosis = rng.uniform(3.65, 4.95)
            current_a = rng.uniform(3.4, 5.0)
            rpm = rng.uniform(1668.0, 1735.0)
            z_share = rng.uniform(0.18, 0.30)
        freq_mult = rng.uniform(0.96, 1.05)  # 1x shaft rotational frequency

    elif class_name == "sobrecalentamiento":
        if regime_roll < 0.75:
            temp_c = rng.uniform(68.0, 84.0)
            vib_mms = rng.uniform(1.3, 3.5)
            vib_g = vib_mms * rng.uniform(0.100, 0.118)
            crest = rng.uniform(1.45, 2.05)
            kurtosis = rng.uniform(2.65, 3.55)
            current_a = rng.uniform(3.2, 5.2)
            rpm = rng.uniform(1665.0, 1748.0)
            z_share = rng.uniform(0.12, 0.22)
        elif regime_roll < 0.90:
            temp_c = rng.uniform(60.0, 67.8)
            vib_mms = rng.uniform(1.2, 2.9)
            vib_g = vib_mms * rng.uniform(0.100, 0.118)
            crest = rng.uniform(1.45, 1.95)
            kurtosis = rng.uniform(2.70, 3.45)
            current_a = rng.uniform(2.6, 3.8)
            rpm = rng.uniform(1690.0, 1750.0)
            z_share = rng.uniform(0.12, 0.22)
        else:
            temp_c = rng.uniform(65.0, 73.5)
            vib_mms = rng.uniform(2.9, 4.5)
            vib_g = vib_mms * rng.uniform(0.108, 0.125)
            crest = rng.uniform(1.65, 2.30)
            kurtosis = rng.uniform(2.85, 3.85)
            current_a = rng.uniform(5.2, 6.5)
            rpm = rng.uniform(1585.0, 1655.0)
            z_share = rng.uniform(0.13, 0.24)
        freq_mult = rng.uniform(0.95, 1.25)

    elif class_name == "sobrecarga":
        if regime_roll < 0.75:
            # High torque load causes characteristic induction slip (1380-1610 RPM) + elevated load vib
            temp_c = rng.uniform(55.0, 72.0)
            vib_mms = rng.uniform(2.8, 5.2)
            vib_g = vib_mms * rng.uniform(0.106, 0.122)
            crest = rng.uniform(1.50, 2.25)
            kurtosis = rng.uniform(2.70, 3.65)
            current_a = rng.uniform(6.2, 9.6)
            rpm = rng.uniform(1380.0, 1605.0)
            z_share = rng.uniform(0.14, 0.25)
        elif regime_roll < 0.90:
            temp_c = rng.uniform(51.5, 63.0)
            vib_mms = rng.uniform(2.5, 4.3)
            vib_g = vib_mms * rng.uniform(0.106, 0.122)
            crest = rng.uniform(1.50, 2.15)
            kurtosis = rng.uniform(2.70, 3.55)
            current_a = rng.uniform(5.0, 6.2)
            rpm = rng.uniform(1560.0, 1640.0)
            z_share = rng.uniform(0.14, 0.24)
        else:
            temp_c = rng.uniform(67.0, 77.5)
            vib_mms = rng.uniform(3.1, 5.5)
            vib_g = vib_mms * rng.uniform(0.108, 0.126)
            crest = rng.uniform(1.65, 2.35)
            kurtosis = rng.uniform(2.85, 3.85)
            current_a = rng.uniform(5.4, 6.6)
            rpm = rng.uniform(1595.0, 1670.0)
            z_share = rng.uniform(0.13, 0.24)
        freq_mult = rng.uniform(0.95, 2.05)  # 1x-2x slip/line torque ripple

    elif class_name == "desgaste_rodamiento":
        if regime_roll < 0.75:
            temp_c = rng.uniform(51.0, 67.0)
            vib_mms = rng.uniform(3.8, 8.2)
            vib_g = vib_mms * rng.uniform(0.118, 0.145)
            crest = rng.uniform(2.80, 4.80)
            kurtosis = rng.uniform(4.50, 9.00)
            current_a = rng.uniform(3.1, 4.8)
            rpm = rng.uniform(1670.0, 1740.0)
            z_share = rng.uniform(0.30, 0.54)
        elif regime_roll < 0.90:
            temp_c = rng.uniform(47.0, 59.5)
            vib_mms = rng.uniform(2.55, 4.35)
            vib_g = vib_mms * rng.uniform(0.116, 0.142)
            crest = rng.uniform(2.65, 4.10)
            kurtosis = rng.uniform(4.35, 7.40)
            current_a = rng.uniform(2.9, 4.3)
            rpm = rng.uniform(1685.0, 1745.0)
            z_share = rng.uniform(0.28, 0.48)
        else:
            temp_c = rng.uniform(58.0, 69.5)
            vib_mms = rng.uniform(4.5, 7.4)
            vib_g = vib_mms * rng.uniform(0.115, 0.136)
            crest = rng.uniform(2.20, 2.95)
            kurtosis = rng.uniform(3.50, 4.70)
            current_a = rng.uniform(3.4, 5.0)
            rpm = rng.uniform(1665.0, 1735.0)
            z_share = rng.uniform(0.17, 0.30)
        freq_mult = rng.uniform(3.1, 7.2)  # BPFO / BPFI high-frequency bearing harmonics
    else:
        raise ValueError(f"Unknown class_name: {class_name}")

    dx, dy, dz = _decompose_triaxial(rng, vib_g, z_share)
    dom_freq = (rpm / 60.0) * freq_mult if has_fft else None
    raw: dict[str, float | None] = {
        "temperature_c": temp_c,
        "vibration_mms": vib_mms,
        "vibration_g": vib_g,
        "vibration_std_g": vib_g * 0.96,
        "vibration_peak_g": vib_g * crest,
        "vibration_crest_factor": crest,
        "vibration_kurtosis": kurtosis,
        "vib_dyn_x_g": dx,
        "vib_dyn_y_g": dy,
        "vib_dyn_z_g": dz,
        "vibration_dominant_freq_hz": dom_freq,
        "current_a": current_a,
        "rpm": rpm,
    }
    return _apply_r02_sensor_noise(rng, raw, noise_scale=1.0)


def generate_dataset(
    samples_per_class: int = 750,
    seed: int = SEED,
) -> dict[str, Any]:
    """Generate a deterministic, balanced dataset (>= 3,000 samples) with BOTH 3-var and 4-var matrices."""
    if samples_per_class < 600:
        raise ValueError("samples_per_class must be >= 600 (>= 3,000 total samples required).")

    rng = np.random.default_rng(seed)
    records: list[dict[str, float | None]] = []
    labels_idx: list[int] = []
    labels_str: list[str] = []

    for class_idx, class_name in enumerate(CLASS_NAMES):
        for _ in range(samples_per_class):
            regime_roll = float(rng.random())
            sensor_record = _sample_single_class_record(rng, class_name, regime_roll)
            records.append(sensor_record)
            labels_idx.append(class_idx)
            labels_str.append(class_name)

    perm = rng.permutation(len(records))
    shuffled_records = [records[i] for i in perm]
    X_3vars = np.vstack([extract_features_3vars(r) for r in shuffled_records])
    X_4vars = np.vstack([extract_features_4vars(r) for r in shuffled_records])
    y = np.array([labels_idx[i] for i in perm], dtype=np.int64)
    y_names = [labels_str[i] for i in perm]

    class_counts = {
        name: int(np.sum(y == CLASS_TO_INDEX[name])) for name in CLASS_NAMES
    }

    return {
        "seed": seed,
        "total_samples": int(len(shuffled_records)),
        "samples_per_class": samples_per_class,
        "class_names": list(CLASS_NAMES),
        "class_counts": class_counts,
        "feature_names": list(FEATURE_NAMES_3VARS),
        "feature_names_3vars": list(FEATURE_NAMES_3VARS),
        "feature_names_4vars": list(FEATURE_NAMES_4VARS),
        "records": shuffled_records,
        "X": X_3vars,
        "X_3vars": X_3vars,
        "X_4vars": X_4vars,
        "y": y,
        "y_names": y_names,
    }

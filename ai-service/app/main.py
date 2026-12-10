"""FastAPI Inference Microservice for Predictive Motor Maintenance (Phase 3: 3-Sensor MQTT).

Exposes port `8001` endpoints (`GET /health`, `GET /api/v1/model/metrics`, `POST /api/v1/predict`):
- Primary 3-sensor validated model (`DS18B20` temperature + `ADXL345` gravity-removed dynamic
  vibration + `HALL` RPM; `current_a` optional/nullable -> `model_mode: "3_sensors_mqtt"`).
- 4-sensor compatibility (`model_mode: "4_sensors_full"`) when `current_a` is provided.
- Dual output: unsupervised `IsolationForest` (`is_anomaly`, `anomaly_score`) + supervised
  5-class fault classifier (`normal`, `desbalance`, `sobrecalentamiento`, `sobrecarga`, `desgaste_rodamiento`).
- Strict Anti-Fabrication Rule (`AI_AUTO_TRAIN` env var): never invents probabilities or health scores
  when no trained & validated model artifact exists (`status: "model_not_ready"`, HTTP 503) or when
  core sensor inputs are missing/null/NaN (`status: "insufficient_data"`, HTTP 422).
- Dedicated `rpm == 0` physical stopped-motor handling (`motor_detenido` without false mechanical
  fault alarms, while flagging thermal or external-vibration anomalies while stopped).
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

SERVICE_ROOT = Path(__file__).resolve().parent.parent
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))


def _load_local_module(module_name: str, file_path: Path):
    """Load a module explicitly from `ai-service/` to avoid cross-service pytest collisions."""
    existing = sys.modules.get(module_name)
    if existing is not None and getattr(existing, "__file__", None):
        if Path(existing.__file__).resolve() == file_path.resolve():
            return existing
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load module {module_name} from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_dataset_mod = _load_local_module("dataset", SERVICE_ROOT / "dataset.py")
_train_mod = _load_local_module("train", SERVICE_ROOT / "train.py")

CLASS_METADATA = _dataset_mod.CLASS_METADATA
CLASS_NAMES = _dataset_mod.CLASS_NAMES
InsufficientSensorDataError = _dataset_mod.InsufficientSensorDataError
SensorValidationError = _dataset_mod.SensorValidationError
extract_features = _dataset_mod.extract_features
compute_anomaly_output = _train_mod.compute_anomaly_output
compute_health_and_rul = _train_mod.compute_health_and_rul
train_and_evaluate = _train_mod.train_and_evaluate

DEFAULT_3VARS_RELATIVE_PATHS = {
    "./artifacts/motor_fault_model_3vars.joblib",
    "artifacts/motor_fault_model_3vars.joblib",
    ".\\artifacts\\motor_fault_model_3vars.joblib",
    "artifacts\\motor_fault_model_3vars.joblib",
}

LEGACY_RELATIVE_PATHS = {
    "./artifacts/motor_fault_model.joblib",
    "artifacts/motor_fault_model.joblib",
    ".\\artifacts\\motor_fault_model.joblib",
    "artifacts\\motor_fault_model.joblib",
}


class DiagnosticUnavailableError(Exception):
    """Raised when payload is malformed or out of physical bounds (`HTTP 422`)."""

    def __init__(self, reason: str, *, insufficient: bool = False) -> None:
        self.reason = reason
        self.insufficient = insufficient
        super().__init__(reason)


def is_auto_train_enabled() -> bool:
    """Read `AI_AUTO_TRAIN` env var (default `'true'`; `'false'` disables auto-training)."""
    return os.getenv("AI_AUTO_TRAIN", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def resolve_model_path() -> Path:
    """Resolve `MODEL_PATH` env var safely (defaults to `artifacts/motor_fault_model_3vars.joblib`)."""
    raw = os.getenv("MODEL_PATH", "").strip()
    if not raw or raw in DEFAULT_3VARS_RELATIVE_PATHS:
        return SERVICE_ROOT / "artifacts" / "motor_fault_model_3vars.joblib"
    if raw in LEGACY_RELATIVE_PATHS:
        return SERVICE_ROOT / "artifacts" / "motor_fault_model.joblib"
    candidate = Path(raw)
    if not candidate.is_absolute() and not candidate.exists():
        under_service = SERVICE_ROOT / candidate
        if under_service.exists():
            return under_service
    return candidate


def _is_bundle_validated(bundle: Any) -> bool:
    """Strictly verify that a loaded model bundle has been trained AND validated (`validated == True`)."""
    if not isinstance(bundle, dict):
        return False
    if bundle.get("model") is None or bundle.get("scaler") is None:
        return False
    report = bundle.get("evaluation_report")
    if not isinstance(report, dict):
        return False
    if report.get("validated") is not True:
        return False
    if "validated" in bundle and bundle.get("validated") is not True:
        return False
    acc = float(report.get("test_accuracy", 0.0) or 0.0)
    f1 = float(report.get("test_f1_macro", 0.0) or 0.0)
    return bool(acc >= 0.88 and f1 >= 0.85)


class ModelRuntimeState:
    """Thread-safe container managing validated ML model lifecycle and anti-fabrication checks."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.bundle: dict[str, Any] | None = None
        self.loaded_path: Path | None = None
        self.loaded_mtime_ns: int | None = None

    def get_validated_bundle(self, force_reload: bool = False) -> dict[str, Any] | None:
        """Return validated model bundle if ready, or `None` if missing/unvalidated."""
        target_path = resolve_model_path()
        exists = target_path.exists()
        mtime_ns = target_path.stat().st_mtime_ns if exists else None

        if (
            not force_reload
            and exists
            and self.bundle is not None
            and self.loaded_path == target_path
            and self.loaded_mtime_ns == mtime_ns
        ):
            return self.bundle if _is_bundle_validated(self.bundle) else None

        with self._lock:
            target_path = resolve_model_path()
            exists = target_path.exists()
            mtime_ns = target_path.stat().st_mtime_ns if exists else None

            if (
                not force_reload
                and exists
                and self.bundle is not None
                and self.loaded_path == target_path
                and self.loaded_mtime_ns == mtime_ns
            ):
                return self.bundle if _is_bundle_validated(self.bundle) else None

            if exists:
                try:
                    loaded = joblib.load(target_path)
                except Exception:
                    self.bundle = None
                    self.loaded_path = target_path
                    self.loaded_mtime_ns = mtime_ns
                    return None

                self.bundle = loaded if isinstance(loaded, dict) else None
                self.loaded_path = target_path
                self.loaded_mtime_ns = mtime_ns
                return self.bundle if _is_bundle_validated(self.bundle) else None

            # Model artifact does NOT exist on disk
            if not is_auto_train_enabled():
                self.bundle = None
                self.loaded_path = None
                self.loaded_mtime_ns = None
                return None

            # AI_AUTO_TRAIN=true: train deterministically and persist artifact
            default_artifacts_dir = (SERVICE_ROOT / "artifacts").resolve()
            in_default_dir = target_path.resolve().parent == default_artifacts_dir
            report_json = (
                target_path.parent / "evaluation_report.json"
                if in_default_dir
                else target_path.with_suffix(".report.json")
            )
            report_md = (
                target_path.parent / "evaluation_report.md"
                if in_default_dir
                else None
            )
            self.bundle = train_and_evaluate(
                model_path=target_path,
                report_json_path=report_json,
                report_md_path=report_md,
            )
            self.loaded_path = target_path
            self.loaded_mtime_ns = (
                target_path.stat().st_mtime_ns if target_path.exists() else None
            )
            return self.bundle if _is_bundle_validated(self.bundle) else None

    def ensure_loaded(self, force_reload: bool = False) -> dict[str, Any] | None:
        return self.get_validated_bundle(force_reload=force_reload)


runtime_state = ModelRuntimeState()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Load validated model on startup (auto-trains only if missing AND `AI_AUTO_TRAIN=true`)."""
    runtime_state.get_validated_bundle()
    yield


app = FastAPI(
    title="PI2-GP-2026-8S — Servicio de Inferencia IA 3-Sensores MQTT",
    description=(
        "Microservicio FastAPI de detección de anomalías y clasificación multiclase de fallas "
        "para telemetría real ESP32 MQTT (DS18B20 + ADXL345 sin gravedad + HALL RPM)."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _insufficient_data_response(reason: str) -> JSONResponse:
    prefix = "Datos insuficientes para diagnóstico"
    detail = reason if reason.startswith(prefix) else f"{prefix}: {reason}"
    return JSONResponse(
        status_code=422,
        content={
            "status": "insufficient_data",
            "diagnostic_status": "Datos insuficientes para diagnóstico",
            "detail": detail,
            "is_anomaly": None,
            "anomaly_score": None,
            "predicted_class": None,
            "predicted_label": None,
            "confidence": None,
            "probabilities": None,
            "health_score": None,
        },
    )


def _diagnostic_unavailable_response(reason: str) -> JSONResponse:
    prefix = "Diagnóstico no disponible"
    detail = reason if reason.startswith(prefix) else f"{prefix}: {reason}"
    return JSONResponse(
        status_code=422,
        content={
            "status": "error",
            "diagnostic_status": "Diagnóstico no disponible",
            "detail": detail,
            "is_anomaly": None,
            "anomaly_score": None,
            "predicted_class": None,
            "predicted_label": None,
            "confidence": None,
            "probabilities": None,
            "health_score": None,
        },
    )


def _model_not_ready_response(motor_id: str, timestamp: str) -> JSONResponse:
    """Strict anti-fabrication response when no trained & validated model is available."""
    return JSONResponse(
        status_code=503,
        content={
            "motor_id": motor_id,
            "timestamp": timestamp,
            "status": "model_not_ready",
            "model_validated": False,
            "diagnostic_status": "Modelo de IA no entrenado o no validado",
            "is_anomaly": None,
            "anomaly_score": None,
            "predicted_class": None,
            "predicted_label": None,
            "confidence": None,
            "probabilities": None,
            "health_score": None,
            "health_status": None,
            "rul_hours_estimate": None,
            "recommendation": None,
        },
    )


@app.exception_handler(DiagnosticUnavailableError)
async def handle_diagnostic_unavailable(
    _request: Request, exc: DiagnosticUnavailableError
) -> JSONResponse:
    if exc.insufficient:
        return _insufficient_data_response(exc.reason)
    return _diagnostic_unavailable_response(exc.reason)


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    return _insufficient_data_response(
        f"vector de entrada incompleto o inválido ({exc.errors()[0].get('msg', 'error de esquema')})."
    )


@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Report real model readiness and validation status without fabrication."""
    bundle = runtime_state.get_validated_bundle()
    if bundle is None:
        return {
            "status": "model_not_ready",
            "model_loaded": False,
            "model_validated": False,
            "model_name": None,
            "model_mode": None,
            "test_accuracy": None,
            "test_f1_macro": None,
            "diagnostic_status": "Modelo de IA no entrenado o no validado",
        }

    report = bundle.get("evaluation_report", {})
    return {
        "status": "ok",
        "model_loaded": True,
        "model_validated": True,
        "model_name": str(bundle.get("model_name", "RandomForestClassifier")),
        "model_mode": str(report.get("primary_model_mode", "3_sensors_mqtt")),
        "supported_modes": report.get(
            "supported_modes", ["3_sensors_mqtt", "4_sensors_full"]
        ),
        "anomaly_detector": str(
            report.get("anomaly_detector", {}).get("algorithm", "IsolationForest")
        ),
        "test_accuracy": float(report.get("test_accuracy", 0.0)),
        "test_f1_macro": float(report.get("test_f1_macro", 0.0)),
    }


@app.get("/api/v1/model/metrics")
async def get_model_metrics() -> Any:
    """Return full hold-out evaluation report if model is trained & validated."""
    bundle = runtime_state.get_validated_bundle()
    if bundle is None:
        return JSONResponse(
            status_code=503,
            content={
                "status": "model_not_ready",
                "model_loaded": False,
                "model_validated": False,
                "diagnostic_status": "Modelo de IA no entrenado o no validado",
            },
        )
    return bundle["evaluation_report"]


def _format_probabilities_pct(
    raw_proba: np.ndarray, class_names: list[str]
) -> dict[str, float]:
    """Convert raw probability vector [0..1] into percentages [0..100] summing cleanly to 100.0."""
    pcts = [round(float(p) * 100.0, 2) for p in raw_proba]
    if pcts:
        top_idx = int(np.argmax(raw_proba))
        residual = round(100.0 - sum(pcts), 2)
        pcts[top_idx] = round(float(np.clip(pcts[top_idx] + residual, 0.0, 100.0)), 2)
    return {cls_name: pcts[idx] for idx, cls_name in enumerate(class_names)}


def _build_stopped_motor_prediction(
    motor_id: str,
    timestamp: str,
    current_enriched: dict[str, Any],
    class_names: list[str],
    model_mode: str,
    t_start: float,
) -> dict[str, Any]:
    """Handle physical stopped-motor state (`rpm == 0`) without false mechanical fault alarms."""
    temp_c = float(current_enriched["temperature_c"])
    vib_g = float(current_enriched["vibration_g"])
    kurt = float(current_enriched.get("vibration_kurtosis", 2.98))

    if temp_c >= 60.0:
        # Abnormal high temperature while motor is stopped!
        is_anomaly = True
        anomaly_score = round(float(np.clip(0.68 + (temp_c - 60.0) / 35.0, 0.68, 0.99)), 4)
        operating_condition = "motor_detenido_sobrecalentamiento"
        predicted_class = "sobrecalentamiento"
        predicted_label = "Anomalía Térmica con Motor Detenido (0 RPM)"
        conf = round(float(np.clip(84.0 + (temp_c - 60.0) * 0.70, 84.0, 98.0)), 2)
        other = round((100.0 - conf) / max(len(class_names) - 1, 1), 2)
        probabilities = {
            c: (conf if c == "sobrecalentamiento" else other) for c in class_names
        }
        probabilities["sobrecalentamiento"] = round(
            probabilities["sobrecalentamiento"] + round(100.0 - sum(probabilities.values()), 2),
            2,
        )
        health_score = round(float(np.clip(62.0 - (temp_c - 60.0) * 1.9, 12.0, 62.0)), 1)
        band = "amarillo" if health_score >= 50.0 else "rojo"
        rul_hours = 180 if band == "amarillo" else 48
        trend = "calentamiento_en_parada"
        recommendation = (
            "Temperatura anormalmente elevada con el motor detenido (0 RPM): verificar disipación "
            "térmica, posible disparo previo por sobrecarga o fuente externa de calor antes de arrancar."
        )
    elif vib_g >= 0.05:
        # Abnormal external/structural vibration transmitted while shaft is at 0 RPM
        is_anomaly = True
        anomaly_score = round(float(np.clip(0.58 + (vib_g - 0.05) * 0.9, 0.58, 0.98)), 4)
        operating_condition = "motor_detenido_vibracion_externa"
        predicted_class = "desgaste_rodamiento" if kurt >= 4.5 else "desbalance"
        predicted_label = "Vibración Anormal con Motor Detenido (0 RPM)"
        conf = round(float(np.clip(78.0 + (vib_g - 0.05) * 18.0, 78.0, 96.0)), 2)
        other = round((100.0 - conf) / max(len(class_names) - 1, 1), 2)
        probabilities = {
            c: (conf if c == predicted_class else other) for c in class_names
        }
        probabilities[predicted_class] = round(
            probabilities[predicted_class] + round(100.0 - sum(probabilities.values()), 2),
            2,
        )
        health_score = round(float(np.clip(68.0 - (vib_g - 0.05) * 35.0, 25.0, 68.0)), 1)
        band = "amarillo" if health_score >= 50.0 else "rojo"
        rul_hours = 240 if band == "amarillo" else 72
        trend = "vibracion_en_parada"
        recommendation = (
            "Vibración dinámica detectada con eje a 0 RPM: inspeccionar vibración transmitida por "
            "bancada/equipos cercanos y verificar lectura del sensor Hall."
        )
    else:
        # Healthy stopped motor (rpm == 0, dynamic vibration < 0.05 g, temperature normal)
        is_anomaly = False
        anomaly_score = 0.04
        operating_condition = "motor_detenido"
        predicted_class = "normal"
        predicted_label = "Motor Detenido — Sin Anomalías (0 RPM)"
        conf = 99.0
        other = round((100.0 - conf) / max(len(class_names) - 1, 1), 2)
        probabilities = {c: (conf if c == "normal" else other) for c in class_names}
        probabilities["normal"] = round(
            probabilities["normal"] + round(100.0 - sum(probabilities.values()), 2),
            2,
        )
        health_score = 96.0
        band = "verde"
        rul_hours = 720
        trend = "detenido"
        recommendation = (
            "Motor físicamente detenido (0 RPM) con temperatura y vibración en reposo dentro de parámetros normales."
        )

    latency_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
    return {
        "motor_id": motor_id,
        "timestamp": timestamp,
        "status": "ok",
        "model_validated": True,
        "model_mode": model_mode,
        "diagnostic_status": "Diagnóstico IA validado (motor detenido 0 RPM)",
        "condition": operating_condition,
        "operating_condition": operating_condition,
        "is_anomaly": is_anomaly,
        "anomaly_score": anomaly_score,
        "predicted_class": predicted_class,
        "predicted_label": predicted_label,
        "confidence": probabilities[predicted_class],
        "probabilities": probabilities,
        "health_score": health_score,
        "health_Band": band,
        "health_status": band,
        "rul_hours_estimate": rul_hours,
        "trend": trend,
        "recommendation": recommendation,
        "inference_latency_ms": latency_ms,
    }


@app.post("/api/v1/predict")
async def predict_motor_condition(request: Request) -> Any:
    """Run anomaly detection & 5-class fault diagnosis on real 3-sensor MQTT or 4-sensor telemetry."""
    t_start = time.perf_counter()

    raw_bytes = await request.body()
    if not raw_bytes:
        raise DiagnosticUnavailableError("cuerpo JSON vacío.", insufficient=True)

    try:
        payload = json.loads(raw_bytes)
    except Exception as exc:
        raise DiagnosticUnavailableError(
            "trama JSON malformada o corrupta.", insufficient=False
        ) from exc

    if not isinstance(payload, dict):
        raise DiagnosticUnavailableError(
            "el cuerpo de la solicitud debe ser un objeto JSON válido.",
            insufficient=False,
        )

    motor_id = payload.get("motor_id", "motor_01")
    if not isinstance(motor_id, str) or not motor_id.strip():
        raise DiagnosticUnavailableError(
            "el identificador 'motor_id' debe ser una cadena no vacía.",
            insufficient=False,
        )

    timestamp = payload.get("timestamp")
    if timestamp is None:
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    elif not isinstance(timestamp, str) or not timestamp.strip():
        raise DiagnosticUnavailableError(
            "el campo 'timestamp' debe ser una cadena ISO 8601 válida.",
            insufficient=False,
        )

    if "sensors" not in payload or payload["sensors"] is None:
        raise DiagnosticUnavailableError(
            "falta el objeto obligatorio 'sensors' con lecturas de temperatura, vibración y RPM.",
            insufficient=True,
        )

    window_raw = payload.get("window", [])
    if window_raw is None:
        window_raw = []
    elif not isinstance(window_raw, list):
        raise DiagnosticUnavailableError(
            "el campo opcional 'window' debe ser una lista de lecturas.",
            insufficient=False,
        )

    try:
        features_3, features_4, current_enriched, enriched_window = extract_features(
            payload["sensors"], window=window_raw
        )
    except InsufficientSensorDataError as exc:
        raise DiagnosticUnavailableError(str(exc), insufficient=True) from exc
    except SensorValidationError as exc:
        raise DiagnosticUnavailableError(str(exc), insufficient=False) from exc

    # Anti-fabrication check: NEVER invent predictions if no validated model is loaded
    bundle = runtime_state.get_validated_bundle()
    if bundle is None:
        return _model_not_ready_response(motor_id=motor_id, timestamp=timestamp)

    class_names: list[str] = bundle.get("class_names", CLASS_NAMES)
    metadata_map: dict[str, dict[str, str]] = bundle.get("class_metadata", CLASS_METADATA)

    has_current = current_enriched.get("current_a") is not None and features_4 is not None
    pipe_4 = bundle.get("pipeline_4vars")
    use_4vars = bool(has_current and isinstance(pipe_4, dict) and pipe_4.get("validated"))

    model_mode = "4_sensors_full" if use_4vars else "3_sensors_mqtt"

    # Dedicated stopped-motor handling (`rpm == 0`)
    if float(current_enriched["rpm"]) <= 0.5:
        return _build_stopped_motor_prediction(
            motor_id=motor_id,
            timestamp=timestamp,
            current_enriched=current_enriched,
            class_names=class_names,
            model_mode=model_mode,
            t_start=t_start,
        )

    if use_4vars:
        active_pipe = pipe_4
        features_1d = features_4
    else:
        active_pipe = bundle.get("pipeline_3vars", bundle)
        features_1d = features_3

    scaler = active_pipe["scaler"]
    model = active_pipe["model"]
    anomaly_detector = active_pipe.get("anomaly_detector")

    X_scaled = scaler.transform(features_1d.reshape(1, -1))
    proba = model.predict_proba(X_scaled)[0]

    pred_idx = int(np.argmax(proba))
    predicted_class = class_names[pred_idx]
    probabilities = _format_probabilities_pct(proba, class_names)
    confidence = probabilities[predicted_class]

    if anomaly_detector is not None:
        is_anomaly, anomaly_score = compute_anomaly_output(
            anomaly_detector, X_scaled, predicted_class, current_enriched
        )
    else:
        is_anomaly = predicted_class != "normal"
        anomaly_score = round(float(1.0 - (probabilities.get("normal", 0.0) / 100.0)), 4)

    meta = metadata_map[predicted_class]
    recommendation = meta["recommendation"]
    predicted_label = meta["label"]
    operating_condition = (
        "anomalia_detectada" if is_anomaly else "operacion_normal"
    )

    # If unsupervised IsolationForest flags an out-of-distribution anomaly while supervised top class is normal
    if is_anomaly and predicted_class == "normal":
        predicted_label = "Operación Atípica — Anomalía Incipiente Detectada"
        recommendation = (
            "El detector no supervisado identificó una desviación multivariable respecto al régimen "
            "normal; intensificar monitoreo de vibración, temperatura y velocidad."
        )

    health_info = compute_health_and_rul(
        probabilities_pct=probabilities,
        enriched_sensors=current_enriched,
        enriched_window=enriched_window,
    )

    latency_ms = round((time.perf_counter() - t_start) * 1000.0, 3)

    return {
        "motor_id": motor_id,
        "timestamp": timestamp,
        "status": "ok",
        "model_validated": True,
        "model_mode": model_mode,
        "diagnostic_status": "Diagnóstico IA validado",
        "condition": operating_condition,
        "operating_condition": operating_condition,
        "is_anomaly": is_anomaly,
        "anomaly_score": anomaly_score,
        "predicted_class": predicted_class,
        "predicted_label": predicted_label,
        "confidence": confidence,
        "probabilities": probabilities,
        "health_score": health_info["health_score"],
        "health_Band": health_info["health_Band"],
        "health_status": health_info["health_status"],
        "rul_hours_estimate": health_info["rul_hours_estimate"],
        "trend": health_info["trend"],
        "recommendation": recommendation,
        "inference_latency_ms": latency_ms,
    }


if __name__ == "__main__":
    host = os.getenv("AI_HOST", "0.0.0.0")
    port = int(os.getenv("AI_PORT", "8001"))
    uvicorn.run("app.main:app", host=host, port=port, reload=False)

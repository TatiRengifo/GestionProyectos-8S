"""Comprehensive test suite for Phase 3 3-Sensor MQTT AI Service (`CP-06`, `MQ-04`..`MQ-06`, `HU-04`, `HU-07`).

Covers:
1. Deterministic 3-sensor & 4-sensor dataset generation (`SEED = 42`, `>= 3,000` samples, `>= 600`/class).
2. Triaxial `ADXL345` static `1g` gravity removal (`z ~ 0.998 g` not mistaken for mechanical vibration).
3. Validated 3-sensor artifacts (`motor_fault_model_3vars.joblib`, `evaluation_report.json`/`.md`),
   `IsolationForest` fitted strictly on `normal` train split, `accuracy >= 0.88`, `f1_macro >= 0.85`,
   and superiority over `StaticThresholdBaseline` (lower FPR, higher F1/recall).
4. `POST /api/v1/predict` in 3-sensor MQTT mode (`current_a=None`/omitted, including cool bench `28.5 °C`
   real ESP32 payloads) AND 4-sensor compatibility mode across all 5 classes + health bands.
5. `rpm == 0` physical stopped-motor handling (`motor_detenido` without false `sobrecarga` alarm, plus
   thermal & external-vibration anomaly detection while stopped).
6. Strict Anti-Fabrication Rule (`AI_AUTO_TRAIN=false` with missing model OR `validated != True` ->
   `GET /health` `model_loaded=False, model_validated=False` and `POST /api/v1/predict` `model_not_ready`
   with strictly `null` probabilities/predictions).
7. `HTTP 422` `insufficient_data` (`Datos insuficientes para diagnóstico`) when any of the 3 core sensor
   modalities (`temperature_c`, dynamic vibration, `rpm`) is missing/`null`/`NaN`, plus corrupt frames.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient

SERVICE_ROOT = Path(__file__).resolve().parent.parent
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))


def _load_service_module(module_name: str, file_path: Path):
    existing = sys.modules.get(module_name)
    if existing is not None and getattr(existing, "__file__", None):
        if Path(existing.__file__).resolve() == file_path.resolve():
            return existing
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


dataset_mod = _load_service_module("dataset", SERVICE_ROOT / "dataset.py")
train_mod = _load_service_module("train", SERVICE_ROOT / "train.py")
main_mod = _load_service_module("ai_service_app_main", SERVICE_ROOT / "app" / "main.py")

app = main_mod.app
runtime_state = main_mod.runtime_state


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


# ---------------------------------------------------------------------------
# 1. Deterministic 3-Sensor Dataset & ADXL345 Gravity Removal
# ---------------------------------------------------------------------------


def test_dataset_3vars_and_4vars_determinism_and_balance():
    ds_a = dataset_mod.generate_dataset(samples_per_class=750, seed=42)
    ds_b = dataset_mod.generate_dataset(samples_per_class=750, seed=42)

    assert ds_a["total_samples"] == 3750
    assert ds_a["class_names"] == [
        "normal",
        "desbalance",
        "sobrecalentamiento",
        "sobrecarga",
        "desgaste_rodamiento",
    ]
    for cls_name, count in ds_a["class_counts"].items():
        assert count == 750, f"Class {cls_name} expected 750 samples"

    assert "current_a" not in dataset_mod.FEATURE_NAMES_3VARS
    assert "current_a" in dataset_mod.FEATURE_NAMES_4VARS

    assert np.array_equal(ds_a["X_3vars"], ds_b["X_3vars"])
    assert np.array_equal(ds_a["X_4vars"], ds_b["X_4vars"])
    assert np.array_equal(ds_a["y"], ds_b["y"])
    assert np.all(np.isfinite(ds_a["X_3vars"]))
    assert np.all(np.isfinite(ds_a["X_4vars"]))


def test_gravity_removal_on_raw_adxl345_samples():
    # Simulate 32 ADXL345 readings @ 200 Hz around static gravity (x=0.015, y=-0.020, z=0.998 g)
    # with tiny 0.015 g mechanical 29 Hz oscillation
    samples = []
    for k in range(32):
        t_ms = k * 5.0
        phase = 2.0 * math.pi * 29.16 * (t_ms / 1000.0)
        samples.append(
            {
                "t_ms": t_ms,
                "x": 0.015 + 0.012 * math.sin(phase),
                "y": -0.020 + 0.012 * math.cos(phase),
                "z": 0.998 + 0.005 * math.sin(phase),
            }
        )

    stats = dataset_mod.compute_gravity_removed_window_stats(samples, fs_hz=200.0)
    assert stats is not None
    # Static ~1.0g Z gravity MUST be removed -> dynamic RMS ~ 0.013 g (NOT ~1.0 g!)
    assert 0.005 < stats["vibration_g"] < 0.04
    assert stats["vib_dyn_z_g"] < 0.02
    assert 20.0 <= stats["vibration_dominant_freq_hz"] <= 40.0


# ---------------------------------------------------------------------------
# 2. Validated 3-Sensor Artifacts, Quality Gates & Anomaly Detector
# ---------------------------------------------------------------------------


def test_3sensor_artifacts_exist_and_meet_mq04_mq05_cp06():
    artifacts_dir = SERVICE_ROOT / "artifacts"
    model_3vars = artifacts_dir / "motor_fault_model_3vars.joblib"
    model_compat = artifacts_dir / "motor_fault_model.joblib"
    report_json = artifacts_dir / "evaluation_report.json"
    report_md = artifacts_dir / "evaluation_report.md"

    assert model_3vars.exists(), "Primary motor_fault_model_3vars.joblib must exist"
    assert model_compat.exists(), "Compatibility motor_fault_model.joblib must exist"
    assert report_json.exists()
    assert report_md.exists()

    report = json.loads(report_json.read_text(encoding="utf-8"))
    assert report["validated"] is True
    assert report["primary_model_mode"] == "3_sensors_mqtt"
    assert report["splits"]["scaler_fitted_on"] == "train_only"
    assert report["quality_gates"]["zero_data_leakage"] is True
    assert report["quality_gates"]["anomaly_detector_fitted_on_normal_train_only"] is True

    # MQ-04 & MQ-05 on 3-sensor test set
    assert report["test_accuracy"] >= 0.88
    assert report["test_f1_macro"] >= 0.85

    # Anomaly detector metadata
    anom = report["anomaly_detector"]
    assert anom["algorithm"] == "IsolationForest"
    assert anom["fitted_on"] == "normal_train_split_only"
    assert anom["normal_train_samples"] > 400

    # Beats 3-var StaticThresholdBaseline
    sel_test = report["selected_model_test_metrics"]
    st_test = report["models"]["StaticThresholdBaseline"]["test"]
    assert sel_test["accuracy"] > st_test["accuracy"]
    assert sel_test["f1_macro"] > st_test["f1_macro"]
    assert sel_test["false_alarm_rate_fpr"] < st_test["false_alarm_rate_fpr"]


# ---------------------------------------------------------------------------
# 3. Health, Metrics & 3-Sensor / 4-Sensor Predictions Across All 5 Classes
# ---------------------------------------------------------------------------


def test_health_metrics_and_cors(client: TestClient):
    res_health = client.get("/health")
    assert res_health.status_code == 200
    h = res_health.json()
    assert h["status"] == "ok"
    assert h["model_loaded"] is True
    assert h["model_validated"] is True
    assert h["model_mode"] == "3_sensors_mqtt"
    assert h["test_accuracy"] >= 0.88
    assert h["test_f1_macro"] >= 0.85

    res_metrics = client.get("/api/v1/model/metrics")
    assert res_metrics.status_code == 200
    m = res_metrics.json()
    assert m["validated"] is True
    assert len(m["confusion_matrix"]) == 5


THREE_SENSOR_CLASS_PAYLOADS: dict[str, dict[str, Any]] = {
    "normal": {
        # Real ESP32 MQTT style: raw ADXL345 axes carry z~0.998g gravity while dynamic RMS is 0.14g
        "temperature_c": 44.5,
        "vibration_mms": 1.35,
        "vibration_g": 0.15,
        "vibration_std_g": 0.14,
        "vibration_peak_g": 0.24,
        "vibration_crest_factor": 1.60,
        "vibration_kurtosis": 2.95,
        "vib_x_g": 0.015,
        "vib_y_g": -0.020,
        "vib_z_g": 0.998,
        "vib_dynamic_x_g": 0.09,
        "vib_dynamic_y_g": 0.10,
        "vib_dynamic_z_g": 0.06,
        "current_a": None,
        "rpm": 1750.0,
    },
    "desbalance": {
        "temperature_c": 50.5,
        "vibration_mms": 6.90,
        "vibration_g": 0.83,
        "vibration_std_g": 0.80,
        "vibration_peak_g": 1.50,
        "vibration_crest_factor": 1.81,
        "vibration_kurtosis": 2.92,
        "vib_dynamic_x_g": 0.58,
        "vib_dynamic_y_g": 0.57,
        "vib_dynamic_z_g": 0.18,
        "vibration_dominant_freq_hz": 28.6,
        "current_a": None,
        "rpm": 1716.0,
    },
    "sobrecalentamiento": {
        "temperature_c": 77.5,
        "vibration_mms": 2.30,
        "vibration_g": 0.25,
        "vibration_std_g": 0.24,
        "vibration_peak_g": 0.43,
        "vibration_crest_factor": 1.72,
        "vibration_kurtosis": 3.05,
        "vib_dynamic_x_g": 0.15,
        "vib_dynamic_y_g": 0.16,
        "vib_dynamic_z_g": 0.11,
        "rpm": 1708.0,
    },
    "sobrecarga": {
        # No current_a! Detected via characteristic induction slip drop (1465 RPM) + load vibration
        "temperature_c": 64.5,
        "vibration_mms": 4.05,
        "vibration_g": 0.46,
        "vibration_std_g": 0.44,
        "vibration_peak_g": 0.85,
        "vibration_crest_factor": 1.85,
        "vibration_kurtosis": 3.18,
        "vib_dynamic_x_g": 0.29,
        "vib_dynamic_y_g": 0.30,
        "vib_dynamic_z_g": 0.20,
        "rpm": 1465.0,
    },
    "desgaste_rodamiento": {
        "temperature_c": 58.0,
        "vibration_mms": 5.65,
        "vibration_g": 0.75,
        "vibration_std_g": 0.72,
        "vibration_peak_g": 2.85,
        "vibration_crest_factor": 3.80,
        "vibration_kurtosis": 6.85,
        "vib_dynamic_x_g": 0.38,
        "vib_dynamic_y_g": 0.39,
        "vib_dynamic_z_g": 0.51,
        "vibration_dominant_freq_hz": 142.0,
        "rpm": 1705.0,
    },
}


@pytest.mark.parametrize("expected_class", list(THREE_SENSOR_CLASS_PAYLOADS.keys()))
def test_predict_3sensors_without_current_all_five_classes(
    client: TestClient, expected_class: str
):
    res = client.post(
        "/api/v1/predict",
        json={
            "motor_id": "motor_01",
            "timestamp": "2026-12-08T15:00:00.000Z",
            "sensors": THREE_SENSOR_CLASS_PAYLOADS[expected_class],
        },
    )
    assert res.status_code == 200
    body = res.json()

    assert body["status"] == "ok"
    assert body["model_validated"] is True
    assert body["model_mode"] == "3_sensors_mqtt"
    assert body["predicted_class"] == expected_class
    assert body["is_anomaly"] is (expected_class != "normal")
    assert isinstance(body["anomaly_score"], float)
    assert 0.0 <= body["anomaly_score"] <= 1.0
    assert 55.0 <= body["confidence"] <= 100.0
    assert abs(sum(body["probabilities"].values()) - 100.0) <= 0.15
    assert 0.0 <= body["inference_latency_ms"] < 300.0


def test_predict_real_esp32_cool_bench_mqtt_payload_and_raw_window(client: TestClient):
    # Exact bench startup conditions: DS18B20 = 28.5 C, ADXL345 z ~ 0.998g static gravity, HALL = 1750 RPM
    res_cool = client.post(
        "/api/v1/predict",
        json={
            "motor_id": "motor_01",
            "sensors": {
                "temperature_c": 28.5,
                "vibration_g": 0.022,
                "vib_x_g": 0.015,
                "vib_y_g": -0.020,
                "vib_z_g": 0.998,
                "rpm": 1750.0,
                "current_a": None,
            },
        },
    )
    assert res_cool.status_code == 200
    b_cool = res_cool.json()
    assert b_cool["predicted_class"] == "normal"
    assert b_cool["is_anomaly"] is False
    assert b_cool["health_status"] == "verde"
    assert b_cool["model_mode"] == "3_sensors_mqtt"

    # Raw triaxial window without precomputed vibration_g / vibration_mms
    raw_window = [
        {
            "t_ms": i * 5,
            "x": 0.015 + 0.014 * math.sin(0.4 * i),
            "y": -0.020 + 0.014 * math.cos(0.4 * i),
            "z": 0.998 + 0.006 * math.sin(0.4 * i),
        }
        for i in range(24)
    ]
    res_win = client.post(
        "/api/v1/predict",
        json={
            "motor_id": "motor_01",
            "sensors": {"temperature_c": 29.2, "rpm": 1750.0},
            "window": raw_window,
        },
    )
    assert res_win.status_code == 200
    assert res_win.json()["predicted_class"] == "normal"
    assert res_win.json()["is_anomaly"] is False


def test_predict_4sensor_compatibility_mode_and_health_bands(client: TestClient):
    sensors_4 = dict(THREE_SENSOR_CLASS_PAYLOADS["normal"], current_a=2.84)
    r_green = client.post(
        "/api/v1/predict", json={"motor_id": "motor-01", "sensors": sensors_4}
    ).json()
    assert r_green["model_mode"] == "4_sensors_full"
    assert r_green["predicted_class"] == "normal"
    assert r_green["health_status"] == "verde" and r_green["health_score"] >= 80.0

    r_yellow = client.post(
        "/api/v1/predict",
        json={"motor_id": "motor_01", "sensors": THREE_SENSOR_CLASS_PAYLOADS["desbalance"]},
    ).json()
    assert r_yellow["health_status"] == "amarillo" and 50.0 <= r_yellow["health_score"] < 80.0

    r_red = client.post(
        "/api/v1/predict",
        json={"motor_id": "motor_01", "sensors": THREE_SENSOR_CLASS_PAYLOADS["sobrecalentamiento"]},
    ).json()
    assert r_red["health_status"] == "rojo" and r_red["health_score"] < 50.0


# ---------------------------------------------------------------------------
# 4. Physical Stopped Motor (`rpm == 0`) Handling
# ---------------------------------------------------------------------------


def test_stopped_motor_rpm_zero_normal_vs_thermal_and_vibration_anomalies(client: TestClient):
    # 1. Healthy stopped motor: rpm=0, dynamic vib < 0.05 g, normal temp -> NO false overload!
    r_stop_ok = client.post(
        "/api/v1/predict",
        json={
            "motor_id": "motor_01",
            "sensors": {
                "temperature_c": 29.5,
                "vibration_g": 0.008,
                "vib_x_g": 0.015,
                "vib_y_g": -0.020,
                "vib_z_g": 0.998,
                "rpm": 0.0,
            },
        },
    )
    assert r_stop_ok.status_code == 200
    b_ok = r_stop_ok.json()
    assert b_ok["condition"] == "motor_detenido"
    assert b_ok["operating_condition"] == "motor_detenido"
    assert b_ok["predicted_class"] == "normal"
    assert b_ok["is_anomaly"] is False
    assert b_ok["health_status"] == "verde"

    # 2. Abnormally high temperature while motor is stopped (rpm=0, temp=74 C) -> anomaly!
    r_stop_hot = client.post(
        "/api/v1/predict",
        json={
            "motor_id": "motor_01",
            "sensors": {
                "temperature_c": 74.0,
                "vibration_g": 0.006,
                "rpm": 0.0,
            },
        },
    )
    assert r_stop_hot.status_code == 200
    b_hot = r_stop_hot.json()
    assert b_hot["is_anomaly"] is True
    assert b_hot["predicted_class"] == "sobrecalentamiento"
    assert "Detenido" in b_hot["predicted_label"]

    # 3. External structural vibration while stopped (rpm=0, vibration_g=0.22 g) -> anomaly!
    r_stop_vib = client.post(
        "/api/v1/predict",
        json={
            "motor_id": "motor_01",
            "sensors": {
                "temperature_c": 31.0,
                "vibration_g": 0.22,
                "rpm": 0.0,
            },
        },
    )
    assert r_stop_vib.status_code == 200
    assert r_stop_vib.json()["is_anomaly"] is True


# ---------------------------------------------------------------------------
# 5. Strict Anti-Fabrication Rule (`AI_AUTO_TRAIN=false` / `validated != True`)
# ---------------------------------------------------------------------------


def test_anti_fabrication_when_model_missing_with_auto_train_false(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    missing_model = tmp_path / "does_not_exist.joblib"
    monkeypatch.setenv("MODEL_PATH", str(missing_model))
    monkeypatch.setenv("AI_AUTO_TRAIN", "false")

    try:
        runtime_state.get_validated_bundle(force_reload=True)
        with TestClient(app) as c:
            h = c.get("/health").json()
            assert h["model_loaded"] is False
            assert h["model_validated"] is False

            r_pred = c.post(
                "/api/v1/predict",
                json={
                    "motor_id": "motor_01",
                    "sensors": {"temperature_c": 30.0, "vibration_g": 0.02, "rpm": 1750.0},
                },
            )
            assert r_pred.status_code in (503, 200)
            body = r_pred.json()
            assert body["status"] == "model_not_ready"
            assert body["model_validated"] is False
            assert body["diagnostic_status"] == "Modelo de IA no entrenado o no validado"
            assert body["is_anomaly"] is None
            assert body["predicted_class"] is None
            assert body["predicted_label"] is None
            assert body["confidence"] is None
            assert body["probabilities"] is None
            assert body["health_score"] is None
            assert not missing_model.exists()
    finally:
        monkeypatch.delenv("MODEL_PATH", raising=False)
        monkeypatch.delenv("AI_AUTO_TRAIN", raising=False)
        runtime_state.get_validated_bundle(force_reload=True)


def test_anti_fabrication_when_saved_model_is_unvalidated(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    unvalidated_path = tmp_path / "unvalidated_model.joblib"
    real_bundle = joblib.load(SERVICE_ROOT / "artifacts" / "motor_fault_model_3vars.joblib")
    tampered = dict(real_bundle)
    tampered["validated"] = False
    tampered["evaluation_report"] = dict(real_bundle["evaluation_report"], validated=False)
    joblib.dump(tampered, unvalidated_path)

    monkeypatch.setenv("MODEL_PATH", str(unvalidated_path))
    monkeypatch.setenv("AI_AUTO_TRAIN", "true")

    try:
        runtime_state.get_validated_bundle(force_reload=True)
        with TestClient(app) as c:
            h = c.get("/health").json()
            assert h["model_loaded"] is False
            assert h["model_validated"] is False

            r_pred = c.post(
                "/api/v1/predict",
                json={
                    "motor_id": "motor_01",
                    "sensors": {"temperature_c": 45.0, "vibration_mms": 1.4, "rpm": 1750.0},
                },
            )
            assert r_pred.status_code in (503, 200)
            body = r_pred.json()
            assert body["status"] == "model_not_ready"
            assert body["model_validated"] is False
            assert body["probabilities"] is None
            assert body["predicted_class"] is None
    finally:
        monkeypatch.delenv("MODEL_PATH", raising=False)
        monkeypatch.delenv("AI_AUTO_TRAIN", raising=False)
        runtime_state.get_validated_bundle(force_reload=True)


# ---------------------------------------------------------------------------
# 6. Insufficient 3-Sensor Inputs & Corrupt Payloads (`HTTP 422`)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "insufficient_payload",
    [
        {"motor_id": "motor_01"},
        {"motor_id": "motor_01", "sensors": None},
        # Missing temperature_c
        {"motor_id": "motor_01", "sensors": {"vibration_g": 0.02, "rpm": 1750.0}},
        {"motor_id": "motor_01", "sensors": {"temperature_c": None, "vibration_g": 0.02, "rpm": 1750.0}},
        {"motor_id": "motor_01", "sensors": {"temperature_c": "NaN", "vibration_g": 0.02, "rpm": 1750.0}},
        # Missing dynamic vibration (neither vibration_g, vibration_mms, nor >=2-sample window)
        {"motor_id": "motor_01", "sensors": {"temperature_c": 28.5, "rpm": 1750.0}},
        {"motor_id": "motor_01", "sensors": {"temperature_c": 28.5, "vib_x_g": 0.015, "vib_y_g": -0.02, "vib_z_g": 0.998, "rpm": 1750.0}},
        {"motor_id": "motor_01", "sensors": {"temperature_c": 28.5, "vibration_g": None, "rpm": 1750.0}},
        {"motor_id": "motor_01", "sensors": {"temperature_c": 28.5, "vibration_g": "NaN", "rpm": 1750.0}},
        # Missing rpm
        {"motor_id": "motor_01", "sensors": {"temperature_c": 28.5, "vibration_g": 0.02}},
        {"motor_id": "motor_01", "sensors": {"temperature_c": 28.5, "vibration_g": 0.02, "rpm": None}},
        {"motor_id": "motor_01", "sensors": {"temperature_c": 28.5, "vibration_g": 0.02, "rpm": "NaN"}},
    ],
)
def test_insufficient_3sensor_inputs_return_422_without_fake_probabilities(
    client: TestClient, insufficient_payload: dict[str, Any]
):
    res = client.post("/api/v1/predict", json=insufficient_payload)
    assert res.status_code == 422
    body = res.json()
    assert body["status"] == "insufficient_data"
    assert body["diagnostic_status"] == "Datos insuficientes para diagnóstico"
    assert body["predicted_class"] is None
    assert body["confidence"] is None
    assert body["probabilities"] is None


@pytest.mark.parametrize(
    "raw_nan_or_corrupt",
    [
        (
            b'{"motor_id":"motor_01","sensors":{"temperature_c":NaN,"vibration_g":0.02,"rpm":1750}}',
            "insufficient_data",
        ),
        (
            b'{"motor_id":"motor_01","sensors":{"temperature_c":30.0,"vibration_g":Infinity,"rpm":1750}}',
            "error",
        ),
        (
            b'{"motor_id":"motor_01","sensors":{"temperature_c":-127.0,"vibration_g":0.02,"rpm":1750}}',
            "error",
        ),
        (
            b'{"motor_id":"motor_01","sensors":{"temperature_c":30.0,"vibration_g":0.02,"rpm":-10}}',
            "error",
        ),
        (b"{corrupt_json", "error"),
    ],
)
def test_raw_nan_and_out_of_bounds_frames_return_422_null_predictions(
    client: TestClient, raw_nan_or_corrupt: tuple[bytes, str]
):
    raw_bytes, expected_status = raw_nan_or_corrupt
    res = client.post(
        "/api/v1/predict",
        content=raw_bytes,
        headers={"Content-Type": "application/json"},
    )
    assert res.status_code == 422
    body = res.json()
    assert body["status"] == expected_status
    assert body["predicted_class"] is None
    assert body["probabilities"] is None


def test_inference_latency_mq06_under_300ms(client: TestClient):
    latencies = []
    for i in range(40):
        cls = dataset_mod.CLASS_NAMES[i % 5]
        t0 = time.perf_counter()
        res = client.post(
            "/api/v1/predict",
            json={"motor_id": "motor_01", "sensors": THREE_SENSOR_CLASS_PAYLOADS[cls]},
        )
        latencies.append((time.perf_counter() - t0) * 1000.0)
        assert res.status_code == 200
    assert float(np.percentile(latencies, 95)) < 300.0

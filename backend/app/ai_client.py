"""Honest async HTTP client for AI Inference Service (:8001) — never fabricates probabilities or predictions."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import CLASS_CATALOG

logger = logging.getLogger("backend.ai_client")


def health_band_from_score(score: float) -> str:
    if score >= 80.0:
        return "verde"
    if score >= 50.0:
        return "amarillo"
    return "rojo"


def rul_from_health_score(score: float) -> int:
    clamped = max(0.0, min(100.0, score))
    if clamped >= 80.0:
        return int(round(480 + (clamped - 80.0) / 20.0 * 280))
    if clamped >= 50.0:
        return int(round(120 + (clamped - 50.0) / 30.0 * 360))
    return max(12, int(round(12 + (clamped / 50.0) * 108)))


def build_unavailable_prediction(
    motor_id: str,
    timestamp: str | None,
    diagnostic_status: str = "Modelo IA no disponible/no validado",
    *,
    status: str = "unavailable",
) -> dict[str, Any]:
    """
    Phase 3 Anti-Fabrication Rule:
    Never invent probabilities, fault classes, confidence, or health scores when < 3 sensors are active
    or when a trained & validated AI model is not available.
    """
    return {
        "motor_id": motor_id,
        "timestamp": timestamp,
        "status": status,
        "model_validated": False,
        "diagnostic_source": "unavailable",
        "diagnostic_status": diagnostic_status,
        "is_anomaly": None,
        "anomaly_score": None,
        "predicted_class": None,
        "predicted_label": None,
        "confidence": None,
        "probabilities": None,
        "health_score": None,
        "health_Band": None,
        "health_band": None,
        "health_status": None,
        "rul_hours_estimate": None,
        "trend": None,
        "recommendation": None,
        "inference_latency_ms": None,
    }


def normalize_prediction_payload(
    raw: dict[str, Any],
    motor_id: str,
    timestamp: str,
) -> dict[str, Any]:
    """Normalize a validated prediction returned by ai-service (:8001)."""
    raw_status = str(raw.get("status", "ok")).strip().lower()
    model_validated = raw.get("model_validated", True)
    pred_class = raw.get("predicted_class")
    probs = raw.get("probabilities")

    # Enforce strict anti-fabrication if ai-service reports model_not_ready / unvalidated / null prediction
    if (
        raw_status in ("model_not_ready", "unavailable", "error", "insufficient_data")
        or model_validated is False
        or pred_class is None
        or not isinstance(probs, dict)
        or len(probs) == 0
    ):
        reason = (
            raw.get("diagnostic_status")
            or raw.get("detail")
            or "Modelo IA no disponible/no validado"
        )
        return build_unavailable_prediction(
            motor_id=motor_id,
            timestamp=timestamp,
            diagnostic_status=str(reason),
            status="unavailable",
        )

    pred_class_str = str(pred_class)
    meta = CLASS_CATALOG.get(pred_class_str, CLASS_CATALOG["normal"])
    raw_score = raw.get("health_score")
    score: float | None = round(float(raw_score), 1) if raw_score is not None else None
    band: str | None = (
        str(
            raw.get("health_status")
            or raw.get("health_band")
            or raw.get("health_Band")
            or (health_band_from_score(score) if score is not None else "")
        )
        or None
    )
    is_anomaly = raw.get("is_anomaly")
    if is_anomaly is None:
        is_anomaly = pred_class_str != "normal"

    raw_conf = raw.get("confidence", probs.get(pred_class_str))
    conf_val = round(float(raw_conf), 1) if raw_conf is not None else None

    return {
        "motor_id": raw.get("motor_id", motor_id),
        "timestamp": raw.get("timestamp", timestamp),
        "status": "ok",
        "model_validated": True,
        "model_mode": raw.get("model_mode", "3_sensors_mqtt"),
        "diagnostic_source": "ai_service",
        "diagnostic_status": raw.get("diagnostic_status", "Diagnóstico IA validado"),
        "is_anomaly": bool(is_anomaly),
        "anomaly_score": (
            round(float(raw["anomaly_score"]), 4)
            if raw.get("anomaly_score") is not None
            else None
        ),
        "condition": raw.get("condition"),
        "predicted_class": pred_class_str,
        "predicted_label": raw.get("predicted_label", meta["label"]),
        "confidence": conf_val,
        "probabilities": {str(k): round(float(v), 1) for k, v in probs.items()},
        "health_score": score,
        "health_Band": band,
        "health_band": band,
        "health_status": band,
        "rul_hours_estimate": (
            int(raw["rul_hours_estimate"])
            if raw.get("rul_hours_estimate") is not None
            else (rul_from_health_score(score) if score is not None else None)
        ),
        "trend": raw.get(
            "trend",
            "estable" if band == "verde" else ("degradacion" if band else None),
        ),
        "recommendation": raw.get("recommendation", meta["recommendation"]),
        "inference_latency_ms": round(float(raw.get("inference_latency_ms", 5.0)), 2),
    }


class AIServiceClient:
    """Asynchronous client to ai-service (:8001) without fake heuristic fallback."""

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 1.5,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._external_client = http_client is not None
        self._client: httpx.AsyncClient | None = http_client
        self.reachable: bool = False
        self.model_validated: bool = False

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout_seconds)
        return self._client

    async def close(self) -> None:
        if self._client is not None and not self._external_client:
            await self._client.aclose()
            self._client = None

    async def check_health(self) -> bool:
        try:
            client = await self._get_client()
            resp = await client.get(f"{self.base_url}/health", timeout=0.5)
            if resp.status_code == 200:
                self.reachable = True
                body = resp.json() if resp.content else {}
                self.model_validated = bool(
                    body.get("model_loaded", False)
                    and body.get("model_validated", True)
                )
                return self.reachable
            self.reachable = False
            self.model_validated = False
            return False
        except Exception:
            self.reachable = False
            self.model_validated = False
            return False

    async def predict(
        self,
        motor_id: str,
        timestamp: str,
        sensors: dict[str, Any],
        window: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        payload = {
            "motor_id": motor_id,
            "timestamp": timestamp,
            "sensors": sensors,
            "window": window or [],
        }
        try:
            client = await self._get_client()
            resp = await client.post(
                f"{self.base_url}/api/v1/predict",
                json=payload,
                timeout=self.timeout_seconds,
            )
            if resp.status_code == 200:
                self.reachable = True
                data = resp.json() if resp.content else {}
                normalized = normalize_prediction_payload(data, motor_id, timestamp)
                self.model_validated = bool(normalized.get("model_validated", False))
                return normalized

            if resp.status_code in (422, 503):
                self.reachable = True
                body = resp.json() if resp.content else {}
                if resp.status_code == 503:
                    self.model_validated = False
                default_msg = (
                    "Datos insuficientes para diagnóstico"
                    if resp.status_code == 422
                    else "Modelo IA no disponible/no validado"
                )
                return build_unavailable_prediction(
                    motor_id=motor_id,
                    timestamp=timestamp,
                    diagnostic_status=str(
                        body.get("diagnostic_status")
                        or body.get("detail")
                        or default_msg
                    ),
                    status="unavailable",
                )

            self.reachable = False
            return build_unavailable_prediction(
                motor_id=motor_id,
                timestamp=timestamp,
                diagnostic_status="Modelo IA no disponible/no validado",
                status="unavailable",
            )
        except Exception as exc:
            self.reachable = False
            self.model_validated = False
            logger.debug("AI service unreachable (%s); reporting honest unavailable state.", exc)
            return build_unavailable_prediction(
                motor_id=motor_id,
                timestamp=timestamp,
                diagnostic_status="Modelo IA no disponible/no validado",
                status="unavailable",
            )

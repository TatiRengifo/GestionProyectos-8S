"""Remote Notification Engine with SMTP + local JSONL outbox and anti-spam cooldown (nullable sensor safe)."""

from __future__ import annotations

import asyncio
from email.message import EmailMessage
import json
import logging
from pathlib import Path
import smtplib
import time
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import CLASS_CATALOG, PHYSICAL_THRESHOLD_LIMITS, Settings, motor_alias_key
from app.models import NotificationLog
from app.schemas import format_utc_now

logger = logging.getLogger("backend.notifications")


def evaluate_threshold_violations(
    sensors: dict[str, Any],
    thresholds: dict[str, dict[str, float]],
    *,
    rpm_min_operating: float = 300.0,
) -> tuple[str, list[dict[str, Any]]]:
    """Check measured variables against warning/critical thresholds (safely skipping None/unmeasured sensors)."""
    severity_rank = {"normal": 0, "warning": 1, "critical": 2}
    highest = "normal"
    violations: list[dict[str, Any]] = []

    for var_key, limits_meta in PHYSICAL_THRESHOLD_LIMITS.items():
        raw_val = sensors.get(var_key)
        if var_key not in thresholds or raw_val is None:
            continue
        val = float(raw_val)
        warn = float(thresholds[var_key]["warning"])
        crit = float(thresholds[var_key]["critical"])
        unit = limits_meta["unit"]
        label = limits_meta["label"]

        if val >= crit:
            lvl = "critical"
        elif val >= warn:
            lvl = "warning"
        else:
            lvl = "normal"

        if lvl != "normal":
            if severity_rank[lvl] > severity_rank[highest]:
                highest = lvl
            violations.append(
                {
                    "variable": var_key,
                    "label": label,
                    "value": round(val, 2),
                    "unit": unit,
                    "threshold": crit if lvl == "critical" else warn,
                    "severity": lvl,
                }
            )

    # Low operating RPM deviation when motor is rotating (> 0 RPM) but below minimum nominal operating speed
    raw_rpm = sensors.get("rpm")
    if raw_rpm is not None:
        rpm_val = float(raw_rpm)
        if 0.0 < rpm_val < rpm_min_operating:
            if severity_rank["warning"] > severity_rank[highest]:
                highest = "warning"
            violations.append(
                {
                    "variable": "rpm",
                    "label": "Velocidad por debajo de banda operativa",
                    "value": round(rpm_val, 2),
                    "unit": "RPM",
                    "threshold": rpm_min_operating,
                    "severity": "warning",
                }
            )
        elif (
            sensors.get("current_a") is not None
            and float(sensors["current_a"]) > 1.0
            and 50.0 <= rpm_val < 1450.0
        ):
            if severity_rank["warning"] > severity_rank[highest]:
                highest = "warning"
            violations.append(
                {
                    "variable": "rpm",
                    "label": "Caída de Velocidad bajo Carga",
                    "value": round(rpm_val, 2),
                    "unit": "RPM",
                    "threshold": 1450.0,
                    "severity": "warning",
                }
            )

    violations.sort(key=lambda item: severity_rank[item["severity"]], reverse=True)
    return highest, violations


def serialize_notification(row: NotificationLog) -> dict[str, Any]:
    return {
        "id": row.id,
        "motor_id": row.motor_id,
        "status": row.status,
        "trigger_source": row.trigger_source,
        "anomaly_key": row.anomaly_key,
        "variable_or_fault": row.variable_or_fault,
        "measured_value": row.measured_value,
        "measured_numeric": row.measured_numeric,
        "severity": row.severity,
        "recipient": row.recipient,
        "cooldown_seconds": row.cooldown_seconds,
        "message": row.message,
        "created_at": row.created_at,
        "dispatch_latency_ms": round(row.dispatch_latency_ms, 2),
    }


class NotificationEngine:
    """Dispatches remote notifications (< 10 s) with resilient local outbox and anti-spam window."""

    def __init__(
        self,
        settings: Settings,
        clock_fn: Callable[[], float] | None = None,
    ) -> None:
        self.settings = settings
        self._clock = clock_fn or time.time
        self._last_sent_epoch: dict[tuple[str, str], float] = {}
        self._hydrated = False
        self._outbox_lock = asyncio.Lock()

    def hydrate_from_db(self, db: Session) -> None:
        if self._hydrated:
            return
        stmt = (
            select(NotificationLog)
            .where(NotificationLog.status != "suppressed_cooldown")
            .order_by(NotificationLog.created_epoch.asc())
        )
        for row in db.scalars(stmt):
            self._last_sent_epoch[(motor_alias_key(row.motor_id), row.anomaly_key)] = float(
                row.created_epoch
            )
        self._hydrated = True

    def reset_cooldown_cache(self) -> None:
        self._last_sent_epoch.clear()

    def _append_local_outbox(self, record: dict[str, Any]) -> None:
        outbox_path: Path = self.settings.notifications_outbox_path
        outbox_path.parent.mkdir(parents=True, exist_ok=True)
        with outbox_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _send_smtp_sync(
        self,
        recipient: str,
        subject: str,
        body: str,
    ) -> bool:
        if not self.settings.smtp_host:
            return False
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.settings.smtp_from
        msg["To"] = recipient
        msg.set_content(body)

        with smtplib.SMTP(
            self.settings.smtp_host,
            self.settings.smtp_port,
            timeout=3.0,
        ) as server:
            if self.settings.smtp_user:
                try:
                    server.starttls()
                except Exception:
                    pass
                server.login(self.settings.smtp_user, self.settings.smtp_password)
            server.send_message(msg)
        return True

    async def evaluate_and_notify(
        self,
        db: Session,
        *,
        motor_id: str,
        telemetry_timestamp: str,
        sensors: dict[str, Any],
        violations: list[dict[str, Any]],
        prediction: dict[str, Any],
        recipient_email: str,
        cooldown_seconds: int,
        smtp_enabled: bool,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        self.hydrate_from_db(db)
        t_start = time.perf_counter()

        raw_pred_class = prediction.get("predicted_class")
        pred_class = str(raw_pred_class) if raw_pred_class is not None else "normal"
        pred_conf = float(prediction.get("confidence") or 0.0)
        pred_status = str(prediction.get("status", "unavailable"))
        ai_anomaly = (
            pred_status == "ok"
            and raw_pred_class is not None
            and (
                (pred_class != "normal" and pred_conf >= 50.0)
                or bool(prediction.get("is_anomaly"))
            )
        )
        has_threshold_violation = len(violations) > 0

        if not has_threshold_violation and not ai_anomaly:
            return [], []

        if has_threshold_violation and ai_anomaly and pred_class != "normal":
            trigger_source = "threshold_and_ai"
            top_v = violations[0]
            fault_meta = CLASS_CATALOG.get(pred_class, CLASS_CATALOG["normal"])
            anomaly_key = pred_class
            variable_or_fault = f"{fault_meta['label']} ({top_v['variable']})"
            measured_value = f"{top_v['value']} {top_v['unit']}"
            measured_numeric = float(top_v["value"])
            severity = (
                "critical"
                if top_v["severity"] == "critical" or fault_meta["severity"] == "critical"
                else "warning"
            )
        elif has_threshold_violation:
            trigger_source = "threshold"
            top_v = violations[0]
            anomaly_key = str(top_v["variable"])
            variable_or_fault = f"{top_v['label']} ({top_v['variable']})"
            measured_value = f"{top_v['value']} {top_v['unit']}"
            measured_numeric = float(top_v["value"])
            severity = str(top_v["severity"])
        else:
            trigger_source = "ai_prediction"
            fault_meta = CLASS_CATALOG.get(pred_class, CLASS_CATALOG["normal"])
            anomaly_key = pred_class if pred_class != "normal" else "anomalia_ia"
            variable_or_fault = (
                fault_meta["label"]
                if pred_class != "normal"
                else "Anomalía Multivariable Detectada por IA"
            )
            if pred_class == "sobrecalentamiento" and sensors.get("temperature_c") is not None:
                measured_numeric = round(float(sensors["temperature_c"]), 2)
                measured_value = f"{measured_numeric} °C"
            elif pred_class == "sobrecarga" and sensors.get("current_a") is not None:
                measured_numeric = round(float(sensors["current_a"]), 2)
                rpm_s = round(float(sensors.get("rpm") or 0.0), 0)
                measured_value = f"{measured_numeric} A ({rpm_s:.0f} RPM)"
            elif pred_class == "sobrecarga" and sensors.get("rpm") is not None:
                measured_numeric = round(float(sensors["rpm"]), 1)
                measured_value = f"{measured_numeric} RPM"
            else:
                measured_numeric = round(float(sensors.get("vibration_mms") or 0.0), 2)
                measured_value = f"{measured_numeric} mm/s"
            severity = (
                "critical" if fault_meta["severity"] == "critical" else "warning"
            )

        now_epoch = float(self._clock())
        created_iso = format_utc_now()
        severity_es = "CRÍTICA" if severity == "critical" else "PREVENTIVA"
        message_text = (
            f"[{severity_es}] Motor {motor_id}: {variable_or_fault} | "
            f"Valor medido: {measured_value} | Trama: {telemetry_timestamp}"
        )

        key = (motor_alias_key(motor_id), anomaly_key)
        last_epoch = self._last_sent_epoch.get(key)
        in_cooldown = (
            cooldown_seconds > 0
            and last_epoch is not None
            and (now_epoch - last_epoch) < float(cooldown_seconds)
        )

        if in_cooldown:
            latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            suppressed_row = NotificationLog(
                motor_id=motor_id,
                status="suppressed_cooldown",
                trigger_source=trigger_source,
                anomaly_key=anomaly_key,
                variable_or_fault=variable_or_fault,
                measured_value=measured_value,
                measured_numeric=measured_numeric,
                severity=severity,
                recipient=recipient_email,
                cooldown_seconds=cooldown_seconds,
                message=f"{message_text} (Suprimida por ventana anti-spam de {cooldown_seconds}s)",
                created_at=created_iso,
                created_epoch=now_epoch,
                dispatch_latency_ms=latency_ms,
            )
            db.add(suppressed_row)
            db.commit()
            db.refresh(suppressed_row)
            serialized = serialize_notification(suppressed_row)
            return [], [serialized]

        status = "logged_local_outbox"
        if smtp_enabled and self.settings.smtp_host:
            subject = f"[IoT Motores] Alerta {severity_es} en {motor_id} — {variable_or_fault}"
            try:
                sent = await asyncio.to_thread(
                    self._send_smtp_sync, recipient_email, subject, message_text
                )
                if sent:
                    status = "sent_smtp"
            except Exception as exc:
                logger.warning(
                    "SMTP dispatch failed (%s); falling back to local outbox (R14).", exc
                )
                status = "logged_local_outbox"

        latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        outbox_payload = {
            "motor_id": motor_id,
            "status": status,
            "trigger_source": trigger_source,
            "anomaly_key": anomaly_key,
            "variable_or_fault": variable_or_fault,
            "measured_value": measured_value,
            "measured_numeric": measured_numeric,
            "severity": severity,
            "recipient": recipient_email,
            "cooldown_seconds": cooldown_seconds,
            "telemetry_timestamp": telemetry_timestamp,
            "created_at": created_iso,
            "dispatch_latency_ms": latency_ms,
            "message": message_text,
        }
        async with self._outbox_lock:
            await asyncio.to_thread(self._append_local_outbox, outbox_payload)

        self._last_sent_epoch[key] = now_epoch
        row = NotificationLog(
            motor_id=motor_id,
            status=status,
            trigger_source=trigger_source,
            anomaly_key=anomaly_key,
            variable_or_fault=variable_or_fault,
            measured_value=measured_value,
            measured_numeric=measured_numeric,
            severity=severity,
            recipient=recipient_email,
            cooldown_seconds=cooldown_seconds,
            message=message_text,
            created_at=created_iso,
            created_epoch=now_epoch,
            dispatch_latency_ms=latency_ms,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        serialized = serialize_notification(row)
        return [serialized], [serialized]

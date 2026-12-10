"""Optional standalone 7-day seed generator (disabled by default on startup in Phase 3; tags rows `data_source='seed'`)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import random
import sys

_BACKEND_ROOT = Path(__file__).resolve().parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai_client import health_band_from_score, rul_from_health_score
from app.config import CLASS_CATALOG, DEFAULT_THRESHOLDS, Settings, motor_id_variants
from app.database import DatabaseManager
from app.models import MotorThresholdConfig, NotificationLog, TelemetryRecord
from app.notifications import evaluate_threshold_violations


def _generate_sensors_for_regime(
    rng: random.Random,
    regime: str,
    intensity: float = 1.0,
) -> dict[str, float]:
    if regime == "desbalance":
        temp = 47.0 + 4.5 * intensity + rng.gauss(0, 0.9)
        vib_mms = 5.4 + 2.4 * intensity + rng.gauss(0, 0.25)
        vib_g = round(vib_mms * 0.118, 4)
        crest = 1.72 + rng.gauss(0, 0.1)
        kurt = 2.95 + rng.gauss(0, 0.14)
        curr = 3.45 + 0.55 * intensity + rng.gauss(0, 0.12)
        rpm = 1722.0 - 18.0 * intensity + rng.gauss(0, 6.0)
        vib_x = round(vib_g * 0.78, 4)
        vib_y = round(vib_g * 0.74, 4)
        vib_z = round(0.998 + vib_g * 0.28, 4)
    elif regime == "desgaste_rodamiento":
        temp = 55.0 + 5.5 * intensity + rng.gauss(0, 1.0)
        vib_mms = 4.6 + 2.1 * intensity + rng.gauss(0, 0.22)
        vib_g = round(vib_mms * 0.125, 4)
        crest = 3.35 + 0.85 * intensity + rng.gauss(0, 0.15)
        kurt = 5.6 + 1.8 * intensity + rng.gauss(0, 0.25)
        curr = 3.65 + 0.5 * intensity + rng.gauss(0, 0.12)
        rpm = 1712.0 - 16.0 * intensity + rng.gauss(0, 6.0)
        vib_x = round(vib_g * 0.52, 4)
        vib_y = round(vib_g * 0.55, 4)
        vib_z = round(0.998 + vib_g * 0.82, 4)
    elif regime == "sobrecarga":
        temp = 61.5 + 6.5 * intensity + rng.gauss(0, 1.1)
        vib_mms = 3.5 + 1.1 * intensity + rng.gauss(0, 0.18)
        vib_g = round(vib_mms * 0.112, 4)
        crest = 1.92 + rng.gauss(0, 0.1)
        kurt = 3.15 + rng.gauss(0, 0.15)
        curr = 7.1 + 1.6 * intensity + rng.gauss(0, 0.18)
        rpm = 1525.0 - 85.0 * intensity + rng.gauss(0, 9.0)
        vib_x = round(vib_g * 0.62, 4)
        vib_y = round(vib_g * 0.66, 4)
        vib_z = round(0.998 + vib_g * 0.42, 4)
    elif regime == "sobrecalentamiento":
        temp = 72.5 + 7.5 * intensity + rng.gauss(0, 1.0)
        vib_mms = 2.3 + 0.7 * intensity + rng.gauss(0, 0.15)
        vib_g = round(vib_mms * 0.11, 4)
        crest = 1.75 + rng.gauss(0, 0.08)
        kurt = 3.05 + rng.gauss(0, 0.12)
        curr = 4.05 + 0.55 * intensity + rng.gauss(0, 0.12)
        rpm = 1705.0 - 15.0 * intensity + rng.gauss(0, 6.0)
        vib_x = round(vib_g * 0.60, 4)
        vib_y = round(vib_g * 0.64, 4)
        vib_z = round(0.998 + vib_g * 0.40, 4)
    else:
        temp = 44.2 + 1.8 * intensity + rng.gauss(0, 0.8)
        vib_mms = 1.35 + 0.25 * intensity + rng.gauss(0, 0.09)
        vib_g = round(max(0.08, vib_mms * 0.1103), 4)
        crest = 1.58 + rng.gauss(0, 0.06)
        kurt = 2.96 + rng.gauss(0, 0.08)
        curr = 2.78 + 0.18 * intensity + rng.gauss(0, 0.08)
        rpm = 1752.0 + rng.gauss(0, 5.5)
        vib_x = round(vib_g * 0.62, 4)
        vib_y = round(vib_g * 0.68, 4)
        vib_z = round(0.998 + vib_g * 0.12, 4)

    vib_peak_g = round(max(0.05, vib_g * crest), 4)
    return {
        "temperature_c": round(temp, 2),
        "vibration_mms": round(max(0.2, vib_mms), 3),
        "vibration_g": round(max(0.02, vib_g), 4),
        "vibration_std_g": round(max(0.02, vib_g * 1.02), 4),
        "vibration_peak_g": vib_peak_g,
        "vibration_crest_factor": round(max(1.1, crest), 3),
        "vibration_kurtosis": round(max(1.8, kurt), 3),
        "vib_x_g": vib_x,
        "vib_y_g": vib_y,
        "vib_z_g": vib_z,
        "current_a": round(max(0.4, curr), 3),
        "rpm": round(max(350.0, rpm), 1),
    }


def _seed_label_bundle(
    rng: random.Random,
    regime: str,
    health_score: float,
) -> dict[str, object]:
    meta = CLASS_CATALOG[regime]
    conf = round(rng.uniform(89.0, 97.2), 1)
    others = [k for k in CLASS_CATALOG if k != regime]
    rem = round(100.0 - conf, 1)
    each = round(rem / len(others), 1)
    probs = {k: each for k in others}
    probs[others[-1]] = round(100.0 - conf - each * (len(others) - 1), 1)
    probs[regime] = conf
    h_clamped = round(max(15.0, min(98.5, health_score)), 1)
    band = health_band_from_score(h_clamped)
    return {
        "predicted_class": regime,
        "predicted_label": meta["label"],
        "confidence": conf,
        "probabilities": probs,
        "health_score": h_clamped,
        "health_band": band,
        "rul_hours_estimate": rul_from_health_score(h_clamped),
        "recommendation": meta["recommendation"],
        "is_anomaly": regime != "normal",
    }


def seed_database(
    db: Session,
    settings: Settings | None = None,
    *,
    motor_id: str = "motor_01",
    force: bool = False,
) -> dict[str, int]:
    """Populate 7 days of explicitly tagged `data_source='seed'` telemetry only when requested."""
    cfg = settings or Settings.from_env()
    variants = motor_id_variants(motor_id)
    existing_count = (
        db.scalar(
            select(func.count(TelemetryRecord.id)).where(
                TelemetryRecord.motor_id.in_(variants)
            )
        )
        or 0
    )

    canonical_key = motor_id.replace("-", "_")
    thresh_cfg = db.get(MotorThresholdConfig, canonical_key)
    if thresh_cfg is None:
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        thresh_cfg = MotorThresholdConfig(
            motor_id=canonical_key,
            version=1,
            updated_at=now_iso,
            thresholds_json=json.dumps(DEFAULT_THRESHOLDS),
            recipient_email=cfg.alert_default_recipient,
            cooldown_seconds=cfg.default_cooldown_seconds,
            smtp_enabled=bool(cfg.smtp_host),
            operating_hours_base=184.5,
        )
        db.add(thresh_cfg)
        db.commit()

    if existing_count > 0 and not force:
        return {
            "seeded_telemetry": 0,
            "seeded_notifications": 0,
            "existing": existing_count,
        }

    rng = random.Random(42)
    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    end_dt = now_utc - timedelta(seconds=45)
    today_midnight = datetime(
        now_utc.year, now_utc.month, now_utc.day, 0, 0, 0, tzinfo=timezone.utc
    )
    start_dt = today_midnight - timedelta(days=6)

    telemetry_rows: list[TelemetryRecord] = []
    notification_rows: list[NotificationLog] = []

    cursor = start_dt
    seq = 1
    while cursor <= end_dt:
        day_index = (cursor.date() - start_dt.date()).days
        hour = cursor.hour

        regime = "normal"
        intensity = 0.15 + 0.1 * math.sin(hour / 24.0 * math.pi)
        target_health = 94.5 + rng.uniform(-1.8, 1.8)

        if day_index == 0:
            regime = "normal"
            target_health = 95.2 + rng.uniform(-1.5, 1.5)
        elif day_index == 1:
            if 10 <= hour <= 15:
                regime = "desbalance"
                intensity = 0.65
                target_health = 78.0 + rng.uniform(-3.0, 3.0)
            else:
                regime = "normal"
                target_health = 89.0 + rng.uniform(-2.0, 2.0)
        elif day_index == 2:
            if 8 <= hour <= 20:
                regime = "desgaste_rodamiento"
                intensity = 0.75
                target_health = 64.5 + rng.uniform(-4.0, 4.0)
            else:
                regime = "desbalance"
                intensity = 0.45
                target_health = 73.0 + rng.uniform(-3.0, 3.0)
        elif day_index == 3:
            if 6 <= hour <= 13:
                regime = "sobrecarga"
                intensity = 0.95
                target_health = 42.5 + rng.uniform(-5.0, 4.0)
            elif 14 <= hour <= 21:
                regime = "sobrecalentamiento"
                intensity = 0.95
                target_health = 39.0 + rng.uniform(-4.5, 4.5)
            else:
                regime = "desgaste_rodamiento"
                intensity = 0.85
                target_health = 48.0 + rng.uniform(-3.0, 3.0)
        elif day_index == 4:
            if hour < 10:
                regime = "desbalance"
                intensity = 0.4
                target_health = 68.0 + rng.uniform(-3.0, 3.0)
            else:
                regime = "normal"
                intensity = 0.45
                target_health = 77.5 + rng.uniform(-2.5, 2.5)
        elif day_index == 5:
            regime = "normal"
            target_health = 92.2 + rng.uniform(-1.8, 1.8)

        sensors = _generate_sensors_for_regime(rng, regime, intensity)
        ts_iso = cursor.strftime("%Y-%m-%dT%H:%M:%SZ")
        ts_epoch = cursor.timestamp()
        day_str = cursor.strftime("%Y-%m-%d")

        pred = _seed_label_bundle(rng, regime, target_health)
        thresh_lvl, _ = evaluate_threshold_violations(sensors, DEFAULT_THRESHOLDS)
        severity_rank = {"normal": 0, "warning": 1, "critical": 2}
        class_sev = CLASS_CATALOG[str(pred["predicted_class"])]["severity"]
        alert_lvl = (
            thresh_lvl
            if severity_rank[thresh_lvl] >= severity_rank[class_sev]
            else class_sev
        )
        led_map = {"normal": "verde", "warning": "amarillo", "critical": "rojo"}

        telemetry_rows.append(
            TelemetryRecord(
                motor_id=motor_id,
                timestamp_iso=ts_iso,
                timestamp_epoch=ts_epoch,
                date_day=day_str,
                data_source="seed",
                sequence_id=seq,
                is_buffered=(day_index == 2 and hour in (14, 15)),
                operating_mode=regime,
                temperature_c=sensors["temperature_c"],
                temperature_rate_c_per_min=0.0,
                vibration_mms=sensors["vibration_mms"],
                vibration_g=sensors["vibration_g"],
                vibration_std_g=sensors["vibration_std_g"],
                vibration_peak_g=sensors["vibration_peak_g"],
                vibration_crest_factor=sensors["vibration_crest_factor"],
                vibration_kurtosis=sensors["vibration_kurtosis"],
                vib_x_g=sensors["vib_x_g"],
                vib_y_g=sensors["vib_y_g"],
                vib_z_g=sensors["vib_z_g"],
                vib_dynamic_x_g=round(sensors["vib_x_g"], 4),
                vib_dynamic_y_g=round(sensors["vib_y_g"], 4),
                vib_dynamic_z_g=round(sensors["vib_z_g"] - 0.998, 4),
                current_a=sensors["current_a"],
                rpm=sensors["rpm"],
                pulsos=max(1, int(round(sensors["rpm"] / 60.0))),
                alert_level=alert_lvl,
                led_color=led_map[alert_lvl],
                buzzer_active=(alert_lvl == "critical"),
                relay_cutoff=(alert_lvl == "critical" and sensors["temperature_c"] > 78.0),
                wifi_rssi_dbm=rng.randint(-66, -51),
                thresholds_version=1,
                is_anomaly=bool(pred["is_anomaly"]),
                predicted_class=str(pred["predicted_class"]),
                predicted_label=str(pred["predicted_label"]),
                confidence_pct=float(pred["confidence"]),
                probabilities_json=json.dumps(pred["probabilities"]),
                health_score_pct=float(pred["health_score"]),
                health_band=str(pred["health_band"]),
                rul_hours_estimate=int(pred["rul_hours_estimate"]),
                recommendation=str(pred["recommendation"]),
                created_at_iso=ts_iso,
            )
        )
        seq += 1
        cursor += timedelta(minutes=30)

    notif_templates = [
        (
            start_dt + timedelta(days=1, hours=11),
            "logged_local_outbox",
            "threshold_and_ai",
            "desbalance",
            "Desbalance Mecánico (vibration_mms)",
            "6.98 mm/s",
            6.98,
            "warning",
            2.1,
        ),
        (
            start_dt + timedelta(days=1, hours=11, minutes=2),
            "suppressed_cooldown",
            "threshold_and_ai",
            "desbalance",
            "Desbalance Mecánico (vibration_mms)",
            "7.04 mm/s",
            7.04,
            "warning",
            0.4,
        ),
        (
            start_dt + timedelta(days=3, hours=15),
            "logged_local_outbox",
            "threshold_and_ai",
            "sobrecalentamiento",
            "Sobrecalentamiento Térmico (temperature_c)",
            "79.6 °C",
            79.6,
            "critical",
            2.8,
        ),
    ]
    for dt_n, st, src, akey, vfault, mval, mnum, sev, lat in notif_templates:
        n_iso = dt_n.strftime("%Y-%m-%dT%H:%M:%SZ")
        sev_es = "CRÍTICA" if sev == "critical" else "PREVENTIVA"
        suffix = (
            f" (Suprimida por ventana anti-spam de {cfg.default_cooldown_seconds}s)"
            if st == "suppressed_cooldown"
            else ""
        )
        notification_rows.append(
            NotificationLog(
                motor_id=motor_id,
                status=st,
                trigger_source=src,
                anomaly_key=akey,
                variable_or_fault=vfault,
                measured_value=mval,
                measured_numeric=mnum,
                severity=sev,
                recipient=cfg.alert_default_recipient,
                cooldown_seconds=cfg.default_cooldown_seconds,
                message=f"[{sev_es}] Motor {motor_id}: {vfault} | Valor medido: {mval} | Trama: {n_iso}{suffix}",
                created_at=n_iso,
                created_epoch=dt_n.timestamp(),
                dispatch_latency_ms=lat,
            )
        )

    db.add_all(telemetry_rows)
    db.add_all(notification_rows)
    db.commit()

    return {
        "seeded_telemetry": len(telemetry_rows),
        "seeded_notifications": len(notification_rows),
        "existing": existing_count,
    }


def main() -> None:
    settings = Settings.from_env()
    db_manager = DatabaseManager(settings.database_url)
    db_manager.create_tables()
    with db_manager.session_factory() as session:
        result = seed_database(session, settings=settings)
    db_manager.dispose()
    print(f"[seed] Completed against {settings.database_url}: {result}")


if __name__ == "__main__":
    main()

"""SQLAlchemy ORM models for raw 3-sensor MQTT measurements, telemetry snapshots, events, thresholds, and alerts."""

from __future__ import annotations

from sqlalchemy import Boolean, Float, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SensorMeasurement(Base):
    """Raw individual per-sensor MQTT payloads from DS18B20, ADXL345, and HALL."""

    __tablename__ = "sensor_measurements"
    __table_args__ = (
        Index("ix_sensor_meas_motor_epoch", "motor_id", "timestamp_epoch"),
        Index("ix_sensor_meas_motor_type", "motor_id", "sensor_type", "timestamp_epoch"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    motor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sensor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    sensor_name: Mapped[str] = mapped_column(String(64), nullable=False)
    topic: Mapped[str] = mapped_column(String(128), nullable=False)
    timestamp_iso: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_epoch: Mapped[float] = mapped_column(Float, nullable=False)

    temperatura_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_x_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_y_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_z_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_dynamic_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_dominant_freq_hz: Mapped[float | None] = mapped_column(Float, nullable=True)
    block_samples_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    pulsos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    raw_payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class TelemetryRecord(Base):
    """Consolidated multivariable telemetry + processed physics + honest AI diagnostic snapshot."""

    __tablename__ = "telemetry_records"
    __table_args__ = (
        UniqueConstraint("motor_id", "timestamp_iso", name="uq_motor_timestamp"),
        Index("ix_telemetry_motor_timestamp", "motor_id", "timestamp_iso"),
        Index("ix_telemetry_motor_epoch", "motor_id", "timestamp_epoch"),
        Index("ix_telemetry_motor_alert", "motor_id", "alert_level"),
        Index("ix_telemetry_motor_class", "motor_id", "predicted_class"),
        Index("ix_telemetry_motor_day", "motor_id", "date_day"),
        Index("ix_telemetry_data_source", "motor_id", "data_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    motor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_iso: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_epoch: Mapped[float] = mapped_column(Float, nullable=False)
    date_day: Mapped[str] = mapped_column(String(10), nullable=False)

    data_source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="mqtt_real"
    )
    sequence_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_buffered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    operating_mode: Mapped[str] = mapped_column(String(64), nullable=False, default="normal")

    # Sensor & processed physical measurements (current_a is strictly None when unmeasured!)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    temperature_rate_c_per_min: Mapped[float | None] = mapped_column(Float, nullable=True)

    vibration_mms: Mapped[float | None] = mapped_column(Float, nullable=True)
    vibration_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vibration_std_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vibration_peak_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vibration_crest_factor: Mapped[float | None] = mapped_column(Float, nullable=True)
    vibration_kurtosis: Mapped[float | None] = mapped_column(Float, nullable=True)
    vibration_dominant_freq_hz: Mapped[float | None] = mapped_column(Float, nullable=True)

    vib_x_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_y_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_z_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_dynamic_x_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_dynamic_y_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    vib_dynamic_z_g: Mapped[float | None] = mapped_column(Float, nullable=True)

    current_a: Mapped[float | None] = mapped_column(Float, nullable=True)
    rpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    pulsos: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Local / threshold alert status
    alert_level: Mapped[str] = mapped_column(String(32), nullable=False, default="normal")
    led_color: Mapped[str] = mapped_column(String(16), nullable=False, default="verde")
    buzzer_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    relay_cutoff: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wifi_rssi_dbm: Mapped[int] = mapped_column(Integer, nullable=False, default=-58)
    thresholds_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Honest AI diagnostic & health score (strictly None when AI model unavailable or <3 sensors!)
    is_anomaly: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    predicted_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    predicted_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    confidence_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    probabilities_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    health_score_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    health_band: Mapped[str | None] = mapped_column(String(16), nullable=True)
    rul_hours_estimate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    recommendation: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at_iso: Mapped[str] = mapped_column(String(64), nullable=False)


class MotorEvent(Base):
    """Operational and abnormal events log (stops, thermal rises, vibration alerts, AI anomalies, ESP32 disconnects)."""

    __tablename__ = "motor_events"
    __table_args__ = (
        Index("ix_motor_events_motor_epoch", "motor_id", "timestamp_epoch"),
        Index("ix_motor_events_type", "motor_id", "event_type", "timestamp_epoch"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    motor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="info")
    sensor: Mapped[str] = mapped_column(String(32), nullable=False, default="ESP32")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    measured_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    timestamp_iso: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_epoch: Mapped[float] = mapped_column(Float, nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class MotorThresholdConfig(Base):
    """Persisted dynamic thresholds & notification config per motor."""

    __tablename__ = "motor_thresholds"

    motor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)
    thresholds_json: Mapped[str] = mapped_column(Text, nullable=False)
    recipient_email: Mapped[str] = mapped_column(
        String(255), nullable=False, default="mantenimiento@planta.local"
    )
    cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    smtp_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    operating_hours_base: Mapped[float] = mapped_column(Float, nullable=False, default=184.5)


class NotificationLog(Base):
    """Audit log of remote notifications sent and suppressed by anti-spam cooldown."""

    __tablename__ = "notifications_log"
    __table_args__ = (
        Index("ix_notifications_motor_created", "motor_id", "created_epoch"),
        Index("ix_notifications_motor_anomaly", "motor_id", "anomaly_key", "created_epoch"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    motor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(48), nullable=False)
    trigger_source: Mapped[str] = mapped_column(String(48), nullable=False)
    anomaly_key: Mapped[str] = mapped_column(String(64), nullable=False)
    variable_or_fault: Mapped[str] = mapped_column(String(128), nullable=False)
    measured_value: Mapped[str] = mapped_column(String(64), nullable=False)
    measured_numeric: Mapped[float | None] = mapped_column(Float, nullable=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)
    created_epoch: Mapped[float] = mapped_column(Float, nullable=False)
    dispatch_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

"""Core SCADA domain service for real 3-sensor ESP32 MQTT ingestion, physics processing, honest AI, and events."""

from __future__ import annotations

import asyncio
from collections import deque
import csv
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import logging
import time
from typing import Any, Callable

import httpx
from sqlalchemy import Select, asc, desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai_client import (
    AIServiceClient,
    build_unavailable_prediction,
    health_band_from_score,
)
from app.config import (
    CLASS_CATALOG,
    DEFAULT_SAMPLING_CONFIG,
    DEFAULT_THRESHOLDS,
    PRIMARY_MOTOR_ID,
    SPANISH_MONTHS_SHORT,
    Settings,
    motor_alias_key,
    motor_id_variants,
)
from app.database import DatabaseManager
from app.models import (
    MotorEvent,
    MotorThresholdConfig,
    NotificationLog,
    SensorMeasurement,
    TelemetryRecord,
)
from app.mqtt_worker import MQTTTelemetryBridge
from app.notifications import (
    NotificationEngine,
    evaluate_threshold_violations,
    serialize_notification,
)
from app.schemas import (
    MqttRpmPayload,
    MqttTemperaturaPayload,
    MqttVibracionBlockPayload,
    MqttVibracionSamplePayload,
    SamplingConfigUpdateRequest,
    TelemetryBatchRequest,
    TelemetryFrame,
    ThresholdsUpdateRequest,
    epoch_to_iso_and_day,
    format_utc_now,
    parse_iso_timestamp,
)
from app.signal_processing import ThermalRateTracker, VibrationWindowProcessor
from app.ws_hub import WebSocketHub

logger = logging.getLogger("backend.service")


@dataclass
class PerSensorState:
    sensor_key: str
    default_name: str
    sensor_name: str
    topic: str | None = None
    last_seen_monotonic: float | None = None
    last_seen_iso: str | None = None
    messages_count: int = 0


@dataclass
class MotorRuntimeState:
    alias_key: str
    display_motor_id: str = PRIMARY_MOTOR_ID
    real_data_active: bool = False
    last_seen_monotonic: float | None = None
    is_online: bool = False
    ever_connected: bool = False
    sequence_counter: int = 0
    live_frames_received: int = 0

    # Latest physical values per real sensor modality
    temperature_c: float | None = None
    temperature_rate_c_per_min: float | None = None
    abnormal_temp_rise: bool = False

    vibration_metrics: dict[str, Any] = field(default_factory=dict)
    rpm: float | None = None
    prev_rpm: float | None = None
    pulsos: int | None = None
    current_a: float | None = None

    # Edge-tracking flags to avoid flooding motor_events table on sustained states
    last_temp_alert_level: str = "normal"
    last_vib_alert_level: str = "normal"
    last_rpm_deviation_state: str = "normal"
    last_abnormal_temp_rise_logged: bool = False
    last_heating_stopped_logged: bool = False
    last_ai_fault_logged: str | None = None

    sensors_meta: dict[str, PerSensorState] = field(
        default_factory=lambda: {
            "temperatura": PerSensorState("temperatura", "DS18B20", "DS18B20"),
            "vibracion": PerSensorState("vibracion", "ADXL345", "ADXL345"),
            "rpm": PerSensorState("rpm", "HALL", "HALL"),
        }
    )

    latest_telemetry: dict[str, Any] | None = None
    latest_prediction: dict[str, Any] | None = None
    recent_alert: dict[str, Any] | None = None
    recent_event: dict[str, Any] | None = None


def serialize_motor_event(row: MotorEvent) -> dict[str, Any]:
    try:
        details = json.loads(row.details_json) if row.details_json else {}
    except Exception:
        details = {}
    return {
        "id": row.id,
        "motor_id": row.motor_id,
        "event_type": row.event_type,
        "severity": row.severity,
        "sensor": row.sensor,
        "title": row.title,
        "description": row.description,
        "measured_value": row.measured_value,
        "unit": row.unit,
        "timestamp": row.timestamp_iso,
        "timestamp_iso": row.timestamp_iso,
        "details": details,
    }


def _record_to_telemetry_dict(row: TelemetryRecord) -> dict[str, Any]:
    return {
        "id": row.id,
        "schema_version": "1.0",
        "sequence_id": row.sequence_id,
        "motor_id": row.motor_id,
        "timestamp": row.timestamp_iso,
        "source": row.data_source,
        "is_buffered": row.is_buffered,
        "operating_mode": row.operating_mode,
        "pulsos": row.pulsos,
        "sensors": {
            "temperature_c": row.temperature_c,
            "temperature_rate_c_per_min": row.temperature_rate_c_per_min,
            "vibration_mms": row.vibration_mms,
            "vibration_g": row.vibration_g,
            "vibration_std_g": row.vibration_std_g,
            "vibration_peak_g": row.vibration_peak_g,
            "vibration_crest_factor": row.vibration_crest_factor,
            "vibration_kurtosis": row.vibration_kurtosis,
            "vibration_dominant_freq_hz": row.vibration_dominant_freq_hz,
            "vib_x_g": row.vib_x_g,
            "vib_y_g": row.vib_y_g,
            "vib_z_g": row.vib_z_g,
            "vib_dynamic_x_g": row.vib_dynamic_x_g,
            "vib_dynamic_y_g": row.vib_dynamic_y_g,
            "vib_dynamic_z_g": row.vib_dynamic_z_g,
            "current_a": row.current_a,
            "rpm": row.rpm,
            "pulsos": row.pulsos,
        },
        "local_status": {
            "alert_level": row.alert_level,
            "led_color": row.led_color,
            "buzzer_active": row.buzzer_active,
            "relay_cutoff": row.relay_cutoff,
            "wifi_rssi_dbm": row.wifi_rssi_dbm,
            "thresholds_version": row.thresholds_version,
        },
    }


def _record_to_prediction_dict(row: TelemetryRecord) -> dict[str, Any]:
    if row.predicted_class is None:
        return build_unavailable_prediction(
            motor_id=row.motor_id,
            timestamp=row.timestamp_iso,
            diagnostic_status=row.recommendation
            or "Modelo IA no disponible/no validado",
        )
    try:
        probs = json.loads(row.probabilities_json) if row.probabilities_json else None
    except Exception:
        probs = None
    if not probs:
        return build_unavailable_prediction(
            motor_id=row.motor_id,
            timestamp=row.timestamp_iso,
            diagnostic_status="Modelo IA no disponible/no validado",
        )
    return {
        "motor_id": row.motor_id,
        "timestamp": row.timestamp_iso,
        "status": "ok",
        "model_validated": True,
        "is_anomaly": row.is_anomaly,
        "anomaly_score": row.anomaly_score,
        "predicted_class": row.predicted_class,
        "predicted_label": row.predicted_label,
        "confidence": row.confidence_pct,
        "probabilities": probs,
        "health_score": row.health_score_pct,
        "health_Band": row.health_band,
        "health_band": row.health_band,
        "health_status": row.health_band,
        "rul_hours_estimate": row.rul_hours_estimate,
        "trend": "estable" if row.health_band == "verde" else "preventivo",
        "recommendation": row.recommendation,
        "inference_latency_ms": 1.0,
    }


def _record_to_history_item(
    row: TelemetryRecord,
    selected_variable: str = "all",
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": row.id,
        "timestamp": row.timestamp_iso,
        "timestamp_iso": row.timestamp_iso,
        "motor_id": row.motor_id,
        "source": row.data_source,
        "sequence_id": row.sequence_id,
        "is_buffered": row.is_buffered,
        "operating_mode": row.operating_mode,
        "temperature_c": row.temperature_c,
        "temperature_rate_c_per_min": row.temperature_rate_c_per_min,
        "vibration_mms": row.vibration_mms,
        "vibration_g": row.vibration_g,
        "vibration_std_g": row.vibration_std_g,
        "vibration_dominant_freq_hz": row.vibration_dominant_freq_hz,
        "vib_x_g": row.vib_x_g,
        "vib_y_g": row.vib_y_g,
        "vib_z_g": row.vib_z_g,
        "vib_dynamic_x_g": row.vib_dynamic_x_g,
        "vib_dynamic_y_g": row.vib_dynamic_y_g,
        "vib_dynamic_z_g": row.vib_dynamic_z_g,
        "current_a": row.current_a,
        "rpm": row.rpm,
        "pulsos": row.pulsos,
        "alert_level": row.alert_level,
        "led_color": row.led_color,
        "is_anomaly": row.is_anomaly,
        "predicted_class": row.predicted_class,
        "predicted_label": row.predicted_label,
        "confidence": row.confidence_pct,
        "confidence_pct": row.confidence_pct,
        "health_score": row.health_score_pct,
        "health_score_pct": row.health_score_pct,
        "health_band": row.health_band,
        "sensors": {
            "temperature_c": row.temperature_c,
            "temperature_rate_c_per_min": row.temperature_rate_c_per_min,
            "vibration_mms": row.vibration_mms,
            "vibration_g": row.vibration_g,
            "vibration_std_g": row.vibration_std_g,
            "vibration_peak_g": row.vibration_peak_g,
            "vibration_crest_factor": row.vibration_crest_factor,
            "vibration_kurtosis": row.vibration_kurtosis,
            "vibration_dominant_freq_hz": row.vibration_dominant_freq_hz,
            "vib_x_g": row.vib_x_g,
            "vib_y_g": row.vib_y_g,
            "vib_z_g": row.vib_z_g,
            "vib_dynamic_x_g": row.vib_dynamic_x_g,
            "vib_dynamic_y_g": row.vib_dynamic_y_g,
            "vib_dynamic_z_g": row.vib_dynamic_z_g,
            "current_a": row.current_a,
            "rpm": row.rpm,
            "pulsos": row.pulsos,
        },
    }
    if selected_variable != "all" and hasattr(row, selected_variable):
        item["selected_variable"] = selected_variable
        item["selected_value"] = getattr(row, selected_variable)
    return item


class BackendCoreService:
    """Central SCADA coordinator for real 3-sensor MQTT telemetry, physics, DB, honest AI, and WebSockets."""

    def __init__(
        self,
        settings: Settings,
        db_manager: DatabaseManager,
        *,
        ai_client: AIServiceClient | None = None,
        monotonic_fn: Callable[[], float] | None = None,
        wall_clock_fn: Callable[[], float] | None = None,
        simulator_http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.db_manager = db_manager
        self._monotonic = monotonic_fn or time.monotonic
        self._wall_clock = wall_clock_fn or time.time
        self.ai_client = ai_client or AIServiceClient(
            base_url=settings.ai_service_url, timeout_seconds=1.5
        )
        self.ws_hub = WebSocketHub()
        self.notification_engine = NotificationEngine(
            settings=settings, clock_fn=self._wall_clock
        )

        self.rejected_corrupt_frames: int = 0
        self.mqtt_duplicates_ignored: int = 0

        self._motor_states: dict[str, MotorRuntimeState] = {
            PRIMARY_MOTOR_ID: MotorRuntimeState(
                alias_key=PRIMARY_MOTOR_ID, display_motor_id=PRIMARY_MOTOR_ID
            )
        }
        self._vib_processors: dict[str, VibrationWindowProcessor] = {}
        self._thermal_trackers: dict[str, ThermalRateTracker] = {}
        self._recent_windows: dict[str, deque[dict[str, Any]]] = {}
        self._threshold_cache: dict[str, dict[str, Any]] = {}
        self._sampling_configs: dict[str, dict[str, Any]] = {
            PRIMARY_MOTOR_ID: {
                "motor_id": PRIMARY_MOTOR_ID,
                **DEFAULT_SAMPLING_CONFIG,
                "updated_at": format_utc_now(),
            }
        }

        # Deduplication tracking for MQTT messages
        self._seen_msg_ids: deque[tuple[str, str, str]] = deque(maxlen=2048)
        self._seen_sensor_ts: deque[tuple[str, str, str]] = deque(maxlen=2048)
        self._recent_payload_hashes: dict[tuple[str, str, str], float] = {}
        self._last_snapshot_epoch_by_motor: dict[str, float] = {}

        self._external_sim_client = simulator_http_client is not None
        self._sim_client: httpx.AsyncClient | None = simulator_http_client
        self._watchdog_task: asyncio.Task | None = None

        self.mqtt_bridge = MQTTTelemetryBridge(
            settings=settings,
            on_telemetry=self.ingest_single_telemetry_async,
            on_batch=self.ingest_batch_telemetry_async,
            on_corrupt_frame=self.record_corrupt_frame,
            on_sensor_temperatura=self.ingest_mqtt_temperatura_async,
            on_sensor_vibracion=self.ingest_mqtt_vibracion_async,
            on_sensor_vibracion_bloque=self.ingest_mqtt_vibracion_bloque_async,
            on_sensor_rpm=self.ingest_mqtt_rpm_async,
        )

    @property
    def real_data_active(self) -> bool:
        return any(rt.real_data_active for rt in self._motor_states.values())

    def _get_motor_state(self, motor_id: str | None) -> MotorRuntimeState:
        akey = motor_alias_key(motor_id)
        rt = self._motor_states.get(akey)
        if rt is None:
            disp = (motor_id or PRIMARY_MOTOR_ID).strip() or PRIMARY_MOTOR_ID
            rt = MotorRuntimeState(alias_key=akey, display_motor_id=disp)
            self._motor_states[akey] = rt
        return rt

    def _get_vib_processor(self, alias_key: str) -> VibrationWindowProcessor:
        proc = self._vib_processors.get(alias_key)
        if proc is None:
            proc = VibrationWindowProcessor(maxlen=self.settings.vibration_window_size)
            self._vib_processors[alias_key] = proc
        return proc

    def _get_thermal_tracker(self, alias_key: str) -> ThermalRateTracker:
        tracker = self._thermal_trackers.get(alias_key)
        if tracker is None:
            tracker = ThermalRateTracker(
                warning_rate_c_per_min=self.settings.temp_rate_warning_c_per_min,
                min_net_delta_c=1.5,
                lookback_seconds=120.0,
            )
            self._thermal_trackers[alias_key] = tracker
        return tracker

    def record_corrupt_frame(self, reason: str, count: int = 1) -> None:
        self.rejected_corrupt_frames += max(1, count)
        logger.warning(
            "Rejected invalid/corrupt telemetry frame (total=%d): %s",
            self.rejected_corrupt_frames,
            reason,
        )

    async def _get_sim_client(self) -> httpx.AsyncClient:
        if self._sim_client is None:
            self._sim_client = httpx.AsyncClient(timeout=2.5)
        return self._sim_client

    async def start_background_workers(self) -> None:
        loop = asyncio.get_running_loop()
        self.mqtt_bridge.start(loop)
        self._watchdog_task = asyncio.create_task(self._watchdog_loop())

    async def stop_background_workers(self) -> None:
        if self._watchdog_task is not None:
            self._watchdog_task.cancel()
            try:
                await self._watchdog_task
            except asyncio.CancelledError:
                pass
            self._watchdog_task = None

        self.mqtt_bridge.stop()
        await self.ai_client.close()
        if self._sim_client is not None and not self._external_sim_client:
            await self._sim_client.aclose()
            self._sim_client = None

    # =========================================================================
    # Deduplication & Motor Event Recording
    # =========================================================================

    def _is_duplicate_mqtt_message(
        self,
        alias_key: str,
        subtopic: str,
        raw_bytes: bytes,
        msg_id: str | int | None,
        explicit_timestamp: str | None,
    ) -> bool:
        if msg_id is not None:
            id_key = (alias_key, subtopic, str(msg_id))
            if id_key in self._seen_msg_ids:
                self.mqtt_duplicates_ignored += 1
                return True
            self._seen_msg_ids.append(id_key)

        if explicit_timestamp:
            try:
                norm_ts, _, _ = parse_iso_timestamp(explicit_timestamp)
            except ValueError:
                norm_ts = explicit_timestamp.strip()
            ts_key = (alias_key, subtopic, norm_ts)
            if ts_key in self._seen_sensor_ts:
                self.mqtt_duplicates_ignored += 1
                return True
            self._seen_sensor_ts.append(ts_key)

        # Canonical payload digest deduplication within mqtt_dedup_window_ms (< 200 ms)
        try:
            canonical_str = json.dumps(
                json.loads(raw_bytes.decode("utf-8")),
                sort_keys=True,
                separators=(",", ":"),
            )
            digest = hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()[:24]
        except Exception:
            digest = hashlib.sha256(raw_bytes).hexdigest()[:24]

        now_mono = self._monotonic()
        h_key = (alias_key, subtopic, digest)
        prev_mono = self._recent_payload_hashes.get(h_key)
        if (
            prev_mono is not None
            and (now_mono - prev_mono) * 1000.0 < self.settings.mqtt_dedup_window_ms
        ):
            self.mqtt_duplicates_ignored += 1
            return True

        self._recent_payload_hashes[h_key] = now_mono
        if len(self._recent_payload_hashes) > 2048:
            # Prune entries older than 10 seconds
            cutoff = now_mono - 10.0
            self._recent_payload_hashes = {
                k: v for k, v in self._recent_payload_hashes.items() if v >= cutoff
            }
        return False

    async def _record_motor_event(
        self,
        db: Session,
        *,
        motor_id: str,
        event_type: str,
        severity: str,
        sensor: str,
        title: str,
        description: str,
        measured_value: float | None = None,
        unit: str | None = None,
        timestamp_iso: str | None = None,
        timestamp_epoch: float | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now_epoch = timestamp_epoch if timestamp_epoch is not None else float(self._wall_clock())
        if timestamp_iso is not None:
            ts_iso = timestamp_iso
        else:
            ts_iso, _ = epoch_to_iso_and_day(now_epoch)

        ev = MotorEvent(
            motor_id=motor_id,
            event_type=event_type,
            severity=severity,
            sensor=sensor,
            title=title,
            description=description,
            measured_value=measured_value,
            unit=unit,
            timestamp_iso=ts_iso,
            timestamp_epoch=now_epoch,
            details_json=json.dumps(details or {}, ensure_ascii=False),
        )
        db.add(ev)
        db.commit()
        db.refresh(ev)

        serialized = serialize_motor_event(ev)
        rt = self._get_motor_state(motor_id)
        rt.recent_event = serialized

        await self.ws_hub.broadcast(
            {
                "type": "motor_event",
                "timestamp": ts_iso,
                "motor_id": motor_id,
                "event": serialized,
                "data": serialized,
            }
        )
        return serialized

    def _next_unique_timestamp(self, alias_key: str, raw_ts: str | None) -> tuple[str, float, str]:
        if raw_ts:
            try:
                return parse_iso_timestamp(raw_ts)
            except ValueError:
                pass
        now_epoch = float(self._wall_clock())
        prev_epoch = self._last_snapshot_epoch_by_motor.get(alias_key, 0.0)
        # Ensure microsecond/millisecond monotonicity when 3 MQTT sensors arrive in the same millisecond
        if now_epoch <= prev_epoch:
            now_epoch = prev_epoch + 0.001
        self._last_snapshot_epoch_by_motor[alias_key] = now_epoch
        iso_str, day_str = epoch_to_iso_and_day(now_epoch)
        return iso_str, now_epoch, day_str

    # =========================================================================
    # Watchdog Loop (> NODE_TIMEOUT_SECONDS -> sin_comunicacion, NEVER apagado!)
    # =========================================================================

    async def _watchdog_loop(self) -> None:
        while True:
            await asyncio.sleep(self.settings.watchdog_interval_seconds)
            try:
                await self.watchdog_tick()
            except Exception as exc:
                logger.warning("Watchdog tick warning: %s", exc)

    async def watchdog_tick(self) -> list[dict[str, Any]]:
        """
        Detect > NODE_TIMEOUT_SECONDS silence from ESP32 and transition to `sin_comunicacion`
        without ever falsely marking the motor as stopped/off.
        """
        emitted: list[dict[str, Any]] = []
        now_mono = self._monotonic()
        for _akey, rt in list(self._motor_states.items()):
            if rt.is_online and rt.last_seen_monotonic is not None:
                elapsed = now_mono - rt.last_seen_monotonic
                if elapsed > self.settings.node_timeout_seconds:
                    rt.is_online = False
                    with self.db_manager.session_factory() as db:
                        ev_dict = await self._record_motor_event(
                            db,
                            motor_id=rt.display_motor_id,
                            event_type="perdida_comunicacion_esp32",
                            severity="warning",
                            sensor="ESP32",
                            title="Pérdida de comunicación con ESP32",
                            description=(
                                f"Sin mensajes MQTT del nodo {rt.display_motor_id} durante "
                                f"{elapsed:.1f} s (> {self.settings.node_timeout_seconds:.1f} s). "
                                "Estado operativo real del motor desconocido."
                            ),
                            measured_value=round(elapsed, 2),
                            unit="s",
                        )
                        sensor_status = self._build_sensor_status_map(rt, force_stale=True)

                    event_payload = {
                        "type": "node_status",
                        "timestamp": format_utc_now(),
                        "motor_id": rt.display_motor_id,
                        "connection_status": "disconnected",
                        "motor_state": "sin_comunicacion",
                        "is_stopped": None,
                        "data_available": False,
                        "real_data_active": rt.real_data_active,
                        "seconds_since_last_frame": round(elapsed, 2),
                        "status_message": "Pérdida de comunicación con ESP32 (estado del motor desconocido)",
                        "sensor_status": sensor_status,
                        "recent_event": ev_dict,
                    }
                    event_payload["data"] = dict(event_payload)
                    emitted.append(event_payload)
                    await self.ws_hub.broadcast(event_payload)
        return emitted

    # =========================================================================
    # Phase 3 Per-Sensor MQTT Ingestion (DS18B20, ADXL345, HALL)
    # =========================================================================

    async def ingest_mqtt_temperatura_async(
        self,
        motor_id: str,
        topic: str,
        payload: MqttTemperaturaPayload,
        raw_bytes: bytes,
    ) -> dict[str, Any]:
        with self.db_manager.session_factory() as db:
            return await self.ingest_mqtt_temperatura(
                db, motor_id, topic, payload, raw_bytes
            )

    async def ingest_mqtt_vibracion_async(
        self,
        motor_id: str,
        topic: str,
        payload: MqttVibracionSamplePayload,
        raw_bytes: bytes,
    ) -> dict[str, Any]:
        with self.db_manager.session_factory() as db:
            return await self.ingest_mqtt_vibracion(
                db, motor_id, topic, payload, raw_bytes
            )

    async def ingest_mqtt_vibracion_bloque_async(
        self,
        motor_id: str,
        topic: str,
        payload: MqttVibracionBlockPayload,
        raw_bytes: bytes,
    ) -> dict[str, Any]:
        with self.db_manager.session_factory() as db:
            return await self.ingest_mqtt_vibracion_bloque(
                db, motor_id, topic, payload, raw_bytes
            )

    async def ingest_mqtt_rpm_async(
        self,
        motor_id: str,
        topic: str,
        payload: MqttRpmPayload,
        raw_bytes: bytes,
    ) -> dict[str, Any]:
        with self.db_manager.session_factory() as db:
            return await self.ingest_mqtt_rpm(db, motor_id, topic, payload, raw_bytes)

    def _mark_real_sensor_seen(
        self,
        rt: MotorRuntimeState,
        *,
        motor_id: str,
        sensor_key: str,
        sensor_name: str,
        topic: str,
        ts_iso: str,
    ) -> bool:
        was_disconnected_after_online = rt.ever_connected and not rt.is_online
        now_mono = self._monotonic()
        rt.display_motor_id = motor_id
        rt.real_data_active = True
        rt.current_a = None  # Never invent electric current in 3-sensor MQTT mode!
        rt.last_seen_monotonic = now_mono
        rt.is_online = True
        rt.ever_connected = True

        s_meta = rt.sensors_meta[sensor_key]
        s_meta.sensor_name = sensor_name
        s_meta.topic = topic
        s_meta.last_seen_monotonic = now_mono
        s_meta.last_seen_iso = ts_iso
        s_meta.messages_count += 1
        return was_disconnected_after_online

    def _build_sensor_status_map(
        self, rt: MotorRuntimeState, *, force_stale: bool = False
    ) -> dict[str, dict[str, Any]]:
        now_mono = self._monotonic()
        out: dict[str, dict[str, Any]] = {}
        for skey, smeta in rt.sensors_meta.items():
            if smeta.last_seen_monotonic is None:
                out[skey] = {
                    "status": "missing",
                    "sensor_name": smeta.sensor_name,
                    "last_seen_iso": None,
                    "age_seconds": None,
                    "messages_count": 0,
                    "topic": smeta.topic,
                }
            else:
                age = max(0.0, now_mono - smeta.last_seen_monotonic)
                is_fresh = (not force_stale) and (
                    age <= self.settings.sensor_stale_seconds
                )
                out[skey] = {
                    "status": "online" if is_fresh else "stale",
                    "sensor_name": smeta.sensor_name,
                    "last_seen_iso": smeta.last_seen_iso,
                    "age_seconds": round(age, 2),
                    "messages_count": smeta.messages_count,
                    "topic": smeta.topic,
                }
        out["corriente"] = {
            "status": "missing" if rt.current_a is None else "online",
            "sensor_name": "No instrumentado" if rt.current_a is None else "ACS712",
            "last_seen_iso": None,
            "age_seconds": None,
            "messages_count": 0,
            "topic": None,
        }
        return out

    def _all_three_sensors_fresh(self, rt: MotorRuntimeState) -> bool:
        status_map = self._build_sensor_status_map(rt)
        return all(
            status_map[k]["status"] == "online"
            for k in ("temperatura", "vibracion", "rpm")
        )

    async def ingest_mqtt_temperatura(
        self,
        db: Session,
        motor_id: str,
        topic: str,
        payload: MqttTemperaturaPayload,
        raw_bytes: bytes,
    ) -> dict[str, Any]:
        rt = self._get_motor_state(motor_id)
        if self._is_duplicate_mqtt_message(
            rt.alias_key, "temperatura", raw_bytes, payload.msg_id, payload.timestamp
        ):
            return {"status": "duplicate_ignored", "duplicate_ignored": True}

        ts_iso, ts_epoch, day_str = self._next_unique_timestamp(
            rt.alias_key, payload.timestamp
        )
        reconnected = self._mark_real_sensor_seen(
            rt,
            motor_id=motor_id,
            sensor_key="temperatura",
            sensor_name=payload.sensor,
            topic=topic,
            ts_iso=ts_iso,
        )

        thermal = self._get_thermal_tracker(rt.alias_key).push(
            ts_epoch, payload.temperatura
        )
        rt.temperature_c = round(float(payload.temperatura), 3)
        rt.temperature_rate_c_per_min = thermal["temperature_rate_c_per_min"]
        rt.abnormal_temp_rise = thermal["abnormal_temp_rise"]

        meas = SensorMeasurement(
            motor_id=motor_id,
            sensor_type="temperatura",
            sensor_name=payload.sensor,
            topic=topic,
            timestamp_iso=ts_iso,
            timestamp_epoch=ts_epoch,
            temperatura_c=rt.temperature_c,
            unit=payload.unidad,
            raw_payload_json=raw_bytes.decode("utf-8", errors="replace"),
        )
        db.add(meas)
        db.commit()

        if reconnected:
            await self._record_motor_event(
                db,
                motor_id=motor_id,
                event_type="reconexion_esp32",
                severity="info",
                sensor="ESP32",
                title="Comunicación ESP32 restablecida",
                description=f"Recepción MQTT reanudada en {topic}.",
                timestamp_iso=ts_iso,
                timestamp_epoch=ts_epoch,
            )

        return await self._consolidate_real_state(
            db,
            rt=rt,
            motor_id=motor_id,
            ts_iso=ts_iso,
            ts_epoch=ts_epoch,
            day_str=day_str,
            trigger_sensor="temperatura",
        )

    async def ingest_mqtt_vibracion(
        self,
        db: Session,
        motor_id: str,
        topic: str,
        payload: MqttVibracionSamplePayload,
        raw_bytes: bytes,
    ) -> dict[str, Any]:
        rt = self._get_motor_state(motor_id)
        if self._is_duplicate_mqtt_message(
            rt.alias_key, "vibracion", raw_bytes, payload.msg_id, payload.timestamp
        ):
            return {"status": "duplicate_ignored", "duplicate_ignored": True}

        ts_iso, ts_epoch, day_str = self._next_unique_timestamp(
            rt.alias_key, payload.timestamp
        )
        reconnected = self._mark_real_sensor_seen(
            rt,
            motor_id=motor_id,
            sensor_key="vibracion",
            sensor_name=payload.sensor,
            topic=topic,
            ts_iso=ts_iso,
        )

        sample_t_sec: float | None = None
        if payload.t_us is not None:
            sample_t_sec = payload.t_us * 1e-6
        elif payload.t_ms is not None:
            sample_t_sec = payload.t_ms * 1e-3
        else:
            sample_t_sec = ts_epoch

        vib_metrics = self._get_vib_processor(rt.alias_key).push_sample(
            payload.x, payload.y, payload.z, t_sec=sample_t_sec
        )
        rt.vibration_metrics = vib_metrics

        meas = SensorMeasurement(
            motor_id=motor_id,
            sensor_type="vibracion",
            sensor_name=payload.sensor,
            topic=topic,
            timestamp_iso=ts_iso,
            timestamp_epoch=ts_epoch,
            vib_x_g=vib_metrics["vib_x_g"],
            vib_y_g=vib_metrics["vib_y_g"],
            vib_z_g=vib_metrics["vib_z_g"],
            vib_dynamic_g=vib_metrics["vibration_g"],
            vib_dominant_freq_hz=vib_metrics["vibration_dominant_freq_hz"],
            block_samples_count=1,
            unit=payload.unidad,
            raw_payload_json=raw_bytes.decode("utf-8", errors="replace"),
        )
        db.add(meas)
        db.commit()

        if reconnected:
            await self._record_motor_event(
                db,
                motor_id=motor_id,
                event_type="reconexion_esp32",
                severity="info",
                sensor="ESP32",
                title="Comunicación ESP32 restablecida",
                description=f"Recepción MQTT reanudada en {topic}.",
                timestamp_iso=ts_iso,
                timestamp_epoch=ts_epoch,
            )

        return await self._consolidate_real_state(
            db,
            rt=rt,
            motor_id=motor_id,
            ts_iso=ts_iso,
            ts_epoch=ts_epoch,
            day_str=day_str,
            trigger_sensor="vibracion",
        )

    async def ingest_mqtt_vibracion_bloque(
        self,
        db: Session,
        motor_id: str,
        topic: str,
        payload: MqttVibracionBlockPayload,
        raw_bytes: bytes,
    ) -> dict[str, Any]:
        rt = self._get_motor_state(motor_id)
        if self._is_duplicate_mqtt_message(
            rt.alias_key,
            "vibracion/bloque",
            raw_bytes,
            payload.msg_id,
            payload.timestamp,
        ):
            return {"status": "duplicate_ignored", "duplicate_ignored": True}

        ts_iso, ts_epoch, day_str = self._next_unique_timestamp(
            rt.alias_key, payload.timestamp
        )
        reconnected = self._mark_real_sensor_seen(
            rt,
            motor_id=motor_id,
            sensor_key="vibracion",
            sensor_name=payload.sensor,
            topic=topic,
            ts_iso=ts_iso,
        )

        points: list[tuple[float, float, float, float | None]] = []
        for idx, pt in enumerate(payload.muestras):
            t_s: float | None = None
            if pt.t_us is not None:
                t_s = pt.t_us * 1e-6
            elif pt.t_ms is not None:
                t_s = pt.t_ms * 1e-3
            elif payload.timestamps_ms is not None and idx < len(payload.timestamps_ms):
                t_s = payload.timestamps_ms[idx] * 1e-3
            elif payload.fs_hz is not None and payload.fs_hz > 0:
                t_s = idx / float(payload.fs_hz)
            points.append((pt.x, pt.y, pt.z, t_s))

        vib_metrics = self._get_vib_processor(rt.alias_key).push_block(
            points, fs_hz=payload.fs_hz
        )
        rt.vibration_metrics = vib_metrics

        meas = SensorMeasurement(
            motor_id=motor_id,
            sensor_type="vibracion_bloque",
            sensor_name=payload.sensor,
            topic=topic,
            timestamp_iso=ts_iso,
            timestamp_epoch=ts_epoch,
            vib_x_g=vib_metrics["vib_x_g"],
            vib_y_g=vib_metrics["vib_y_g"],
            vib_z_g=vib_metrics["vib_z_g"],
            vib_dynamic_g=vib_metrics["vibration_g"],
            vib_dominant_freq_hz=vib_metrics["vibration_dominant_freq_hz"],
            block_samples_count=len(points),
            unit=payload.unidad,
            raw_payload_json=raw_bytes.decode("utf-8", errors="replace"),
        )
        db.add(meas)
        db.commit()

        if reconnected:
            await self._record_motor_event(
                db,
                motor_id=motor_id,
                event_type="reconexion_esp32",
                severity="info",
                sensor="ESP32",
                title="Comunicación ESP32 restablecida",
                description=f"Recepción MQTT reanudada en {topic}.",
                timestamp_iso=ts_iso,
                timestamp_epoch=ts_epoch,
            )

        return await self._consolidate_real_state(
            db,
            rt=rt,
            motor_id=motor_id,
            ts_iso=ts_iso,
            ts_epoch=ts_epoch,
            day_str=day_str,
            trigger_sensor="vibracion",
        )

    async def ingest_mqtt_rpm(
        self,
        db: Session,
        motor_id: str,
        topic: str,
        payload: MqttRpmPayload,
        raw_bytes: bytes,
    ) -> dict[str, Any]:
        rt = self._get_motor_state(motor_id)
        if self._is_duplicate_mqtt_message(
            rt.alias_key, "rpm", raw_bytes, payload.msg_id, payload.timestamp
        ):
            return {"status": "duplicate_ignored", "duplicate_ignored": True}

        ts_iso, ts_epoch, day_str = self._next_unique_timestamp(
            rt.alias_key, payload.timestamp
        )
        reconnected = self._mark_real_sensor_seen(
            rt,
            motor_id=motor_id,
            sensor_key="rpm",
            sensor_name=payload.sensor,
            topic=topic,
            ts_iso=ts_iso,
        )

        rt.prev_rpm = rt.rpm
        rt.rpm = round(float(payload.rpm), 2)
        rt.pulsos = int(payload.pulsos)

        meas = SensorMeasurement(
            motor_id=motor_id,
            sensor_type="rpm",
            sensor_name=payload.sensor,
            topic=topic,
            timestamp_iso=ts_iso,
            timestamp_epoch=ts_epoch,
            rpm=rt.rpm,
            pulsos=rt.pulsos,
            unit=payload.unidad,
            raw_payload_json=raw_bytes.decode("utf-8", errors="replace"),
        )
        db.add(meas)
        db.commit()

        if reconnected:
            await self._record_motor_event(
                db,
                motor_id=motor_id,
                event_type="reconexion_esp32",
                severity="info",
                sensor="ESP32",
                title="Comunicación ESP32 restablecida",
                description=f"Recepción MQTT reanudada en {topic}.",
                timestamp_iso=ts_iso,
                timestamp_epoch=ts_epoch,
            )

        # Edge transitions on motor rotation (parada_motor vs arranque_motor)
        if (rt.prev_rpm is None or rt.prev_rpm > 0.0) and rt.rpm == 0.0:
            await self._record_motor_event(
                db,
                motor_id=motor_id,
                event_type="parada_motor",
                severity="info",
                sensor="HALL",
                title="Motor detenido (0 RPM)",
                description=(
                    f"Sensor HALL reporta 0 RPM (pulsos={rt.pulsos}) con ESP32 en línea."
                    if rt.prev_rpm is None
                    else f"Transición de {rt.prev_rpm:.0f} RPM a 0 RPM confirmada por sensor HALL con ESP32 en línea."
                ),
                measured_value=0.0,
                unit="RPM",
                timestamp_iso=ts_iso,
                timestamp_epoch=ts_epoch,
                details={"previous_rpm": rt.prev_rpm, "pulsos": rt.pulsos},
            )
        elif rt.prev_rpm is not None and rt.prev_rpm == 0.0 and rt.rpm > 0.0:
            await self._record_motor_event(
                db,
                motor_id=motor_id,
                event_type="arranque_motor",
                severity="info",
                sensor="HALL",
                title="Arranque de motor detectado",
                description=f"Sensor HALL reporta giro activo a {rt.rpm:.0f} RPM (pulsos={rt.pulsos}).",
                measured_value=rt.rpm,
                unit="RPM",
                timestamp_iso=ts_iso,
                timestamp_epoch=ts_epoch,
                details={"pulsos": rt.pulsos},
            )

        return await self._consolidate_real_state(
            db,
            rt=rt,
            motor_id=motor_id,
            ts_iso=ts_iso,
            ts_epoch=ts_epoch,
            day_str=day_str,
            trigger_sensor="rpm",
        )

    async def _consolidate_real_state(
        self,
        db: Session,
        *,
        rt: MotorRuntimeState,
        motor_id: str,
        ts_iso: str,
        ts_epoch: float,
        day_str: str,
        trigger_sensor: str,
    ) -> dict[str, Any]:
        """Consolidate latest 3-sensor physical state, evaluate thresholds/events/AI, persist, and broadcast WS."""
        cfg = self.get_or_create_threshold_config(db, motor_id)
        thresholds = cfg["thresholds"]
        vib = rt.vibration_metrics

        sensors_snapshot: dict[str, Any] = {
            "temperature_c": rt.temperature_c,
            "temperature_rate_c_per_min": rt.temperature_rate_c_per_min,
            "abnormal_temp_rise": rt.abnormal_temp_rise,
            "vibration_mms": vib.get("vibration_mms"),
            "vibration_g": vib.get("vibration_g"),
            "vibration_std_g": vib.get("vibration_std_g"),
            "vibration_peak_g": vib.get("vibration_peak_g"),
            "vibration_crest_factor": vib.get("vibration_crest_factor"),
            "vibration_kurtosis": vib.get("vibration_kurtosis"),
            "vibration_dominant_freq_hz": vib.get("vibration_dominant_freq_hz"),
            "vibration_window_samples": vib.get("vibration_window_samples", 0),
            "vib_x_g": vib.get("vib_x_g"),
            "vib_y_g": vib.get("vib_y_g"),
            "vib_z_g": vib.get("vib_z_g"),
            "vib_dynamic_x_g": vib.get("vib_dynamic_x_g"),
            "vib_dynamic_y_g": vib.get("vib_dynamic_y_g"),
            "vib_dynamic_z_g": vib.get("vib_dynamic_z_g"),
            "current_a": None,
            "rpm": rt.rpm,
            "pulsos": rt.pulsos,
        }

        # Honest AI call ONLY when all 3 sensors (temperatura, vibracion, rpm) are active and non-stale!
        all_three_ready = (
            self._all_three_sensors_fresh(rt)
            and rt.temperature_c is not None
            and vib.get("vibration_mms") is not None
            and rt.rpm is not None
        )

        win = self._recent_windows.setdefault(rt.alias_key, deque(maxlen=10))
        if all_three_ready:
            ai_sensors_input = {
                "temperature_c": rt.temperature_c,
                "vibration_mms": vib["vibration_mms"],
                "vibration_g": vib["vibration_g"],
                "vibration_std_g": vib["vibration_std_g"],
                "vibration_peak_g": vib["vibration_peak_g"],
                "vibration_crest_factor": vib["vibration_crest_factor"],
                "vibration_kurtosis": vib["vibration_kurtosis"],
                "vibration_dominant_freq_hz": vib.get("vibration_dominant_freq_hz"),
                "vib_x_g": vib["vib_dynamic_x_g"],
                "vib_y_g": vib["vib_dynamic_y_g"],
                "vib_z_g": vib["vib_dynamic_z_g"],
                "current_a": None,
                "rpm": rt.rpm,
            }
            prediction = await self.ai_client.predict(
                motor_id=motor_id,
                timestamp=ts_iso,
                sensors=ai_sensors_input,
                window=list(win),
            )
            win.append(ai_sensors_input)
        else:
            missing_labels = [
                label
                for key, label in (
                    ("temperatura", "DS18B20 Temperatura"),
                    ("vibracion", "ADXL345 Vibración"),
                    ("rpm", "HALL RPM"),
                )
                if self._build_sensor_status_map(rt)[key]["status"] != "online"
            ]
            prediction = build_unavailable_prediction(
                motor_id=motor_id,
                timestamp=ts_iso,
                diagnostic_status=(
                    "Esperando lecturas completas de los 3 sensores "
                    f"(pendiente: {', '.join(missing_labels)})"
                    if missing_labels
                    else "Esperando lecturas completas de los 3 sensores"
                ),
            )

        # Evaluate physical threshold violations & thermal rate & RPM deviations
        thresh_level, violations = evaluate_threshold_violations(
            sensors_snapshot,
            thresholds,
            rpm_min_operating=self.settings.rpm_min_operating,
        )
        if rt.abnormal_temp_rise and thresh_level == "normal":
            thresh_level = "warning"
            violations.append(
                {
                    "variable": "temperature_c",
                    "label": "Aumento Térmico Rápido",
                    "value": round(float(rt.temperature_rate_c_per_min or 0.0), 2),
                    "unit": "°C/min",
                    "threshold": self.settings.temp_rate_warning_c_per_min,
                    "severity": "warning",
                }
            )

        severity_rank = {"normal": 0, "warning": 1, "critical": 2}
        pred_class = prediction.get("predicted_class")
        ai_sev = (
            CLASS_CATALOG.get(str(pred_class), CLASS_CATALOG["normal"])["severity"]
            if prediction.get("status") == "ok"
            and pred_class is not None
            and pred_class != "normal"
            and float(prediction.get("confidence") or 0.0) >= 55.0
            else (
                "warning"
                if prediction.get("status") == "ok" and prediction.get("is_anomaly")
                else "normal"
            )
        )
        effective_level = (
            thresh_level
            if severity_rank[thresh_level] >= severity_rank[ai_sev]
            else ai_sev
        )
        led_map = {"normal": "verde", "warning": "amarillo", "critical": "rojo"}

        rt.sequence_counter += 1
        if rt.rpm is not None and rt.rpm > 0:
            rt.live_frames_received += 1

        row = TelemetryRecord(
            motor_id=motor_id,
            timestamp_iso=ts_iso,
            timestamp_epoch=ts_epoch,
            date_day=day_str,
            data_source="mqtt_real",
            sequence_id=rt.sequence_counter,
            is_buffered=False,
            operating_mode=str(pred_class) if pred_class else "monitoreo_mqtt",
            temperature_c=rt.temperature_c,
            temperature_rate_c_per_min=rt.temperature_rate_c_per_min,
            vibration_mms=vib.get("vibration_mms"),
            vibration_g=vib.get("vibration_g"),
            vibration_std_g=vib.get("vibration_std_g"),
            vibration_peak_g=vib.get("vibration_peak_g"),
            vibration_crest_factor=vib.get("vibration_crest_factor"),
            vibration_kurtosis=vib.get("vibration_kurtosis"),
            vibration_dominant_freq_hz=vib.get("vibration_dominant_freq_hz"),
            vib_x_g=vib.get("vib_x_g"),
            vib_y_g=vib.get("vib_y_g"),
            vib_z_g=vib.get("vib_z_g"),
            vib_dynamic_x_g=vib.get("vib_dynamic_x_g"),
            vib_dynamic_y_g=vib.get("vib_dynamic_y_g"),
            vib_dynamic_z_g=vib.get("vib_dynamic_z_g"),
            current_a=None,
            rpm=rt.rpm,
            pulsos=rt.pulsos,
            alert_level=effective_level,
            led_color=led_map[effective_level],
            buzzer_active=(effective_level == "critical"),
            relay_cutoff=False,
            wifi_rssi_dbm=-55,
            thresholds_version=cfg["version"],
            is_anomaly=prediction.get("is_anomaly"),
            anomaly_score=prediction.get("anomaly_score"),
            predicted_class=pred_class,
            predicted_label=prediction.get("predicted_label"),
            confidence_pct=prediction.get("confidence"),
            probabilities_json=(
                json.dumps(prediction["probabilities"])
                if prediction.get("probabilities") is not None
                else None
            ),
            health_score_pct=prediction.get("health_score"),
            health_band=prediction.get("health_status"),
            rul_hours_estimate=prediction.get("rul_hours_estimate"),
            recommendation=prediction.get("recommendation")
            or prediction.get("diagnostic_status"),
            created_at_iso=format_utc_now(),
        )
        db.add(row)
        db.commit()
        db.refresh(row)

        # Record structured edge-triggered MotorEvents for operational anomalies
        await self._evaluate_and_log_domain_events(
            db,
            rt=rt,
            motor_id=motor_id,
            thresholds=thresholds,
            prediction=prediction,
            ts_iso=ts_iso,
            ts_epoch=ts_epoch,
            trigger_sensor=trigger_sensor,
        )

        # Remote Notification Engine with anti-spam cooldown
        notif_cfg = cfg["notification_config"]
        dispatched_alerts, _ = await self.notification_engine.evaluate_and_notify(
            db,
            motor_id=motor_id,
            telemetry_timestamp=ts_iso,
            sensors=sensors_snapshot,
            violations=violations,
            prediction=prediction,
            recipient_email=notif_cfg["recipient_email"],
            cooldown_seconds=notif_cfg["cooldown_seconds"],
            smtp_enabled=notif_cfg["smtp_enabled"],
        )

        rt.latest_telemetry = _record_to_telemetry_dict(row)
        rt.latest_telemetry["sensors"]["abnormal_temp_rise"] = rt.abnormal_temp_rise
        rt.latest_telemetry["sensors"]["vibration_window_samples"] = vib.get(
            "vibration_window_samples", 0
        )
        rt.latest_prediction = prediction
        if dispatched_alerts:
            rt.recent_alert = dispatched_alerts[0]

        snapshot = self.get_live_snapshot(db, motor_id=motor_id)
        await self.ws_hub.broadcast(
            {
                "type": "telemetry_update",
                "timestamp": ts_iso,
                **snapshot,
                "data": snapshot,
            }
        )
        for alert_item in dispatched_alerts:
            await self.ws_hub.broadcast(
                {
                    "type": "alert_created",
                    "timestamp": alert_item["created_at"],
                    "motor_id": motor_id,
                    "alert": alert_item,
                    "notification": alert_item,
                    "data": alert_item,
                }
            )

        return {
            "status": "accepted",
            "duplicate_ignored": False,
            "telemetry_id": row.id,
            "prediction": prediction,
            "alerts_triggered": dispatched_alerts,
        }

    async def _evaluate_and_log_domain_events(
        self,
        db: Session,
        *,
        rt: MotorRuntimeState,
        motor_id: str,
        thresholds: dict[str, dict[str, float]],
        prediction: dict[str, Any],
        ts_iso: str,
        ts_epoch: float,
        trigger_sensor: str,
    ) -> None:
        severity_rank = {"normal": 0, "warning": 1, "critical": 2}

        # 1. Temperature threshold escalation & abnormal rapid rise
        if rt.temperature_c is not None:
            t_warn = float(thresholds["temperature_c"]["warning"])
            t_crit = float(thresholds["temperature_c"]["critical"])
            t_lvl = (
                "critical"
                if rt.temperature_c >= t_crit
                else ("warning" if rt.temperature_c >= t_warn else "normal")
            )
            if severity_rank[t_lvl] > severity_rank[rt.last_temp_alert_level]:
                await self._record_motor_event(
                    db,
                    motor_id=motor_id,
                    event_type="umbral_temperatura",
                    severity=t_lvl,
                    sensor="DS18B20",
                    title=(
                        "Temperatura crítica alcanzada"
                        if t_lvl == "critical"
                        else "Advertencia de temperatura elevada"
                    ),
                    description=(
                        f"DS18B20 registró {rt.temperature_c:.2f} °C "
                        f"(umbral {t_lvl}: {t_crit if t_lvl == 'critical' else t_warn:.1f} °C)."
                    ),
                    measured_value=rt.temperature_c,
                    unit="°C",
                    timestamp_iso=ts_iso,
                    timestamp_epoch=ts_epoch,
                )
            rt.last_temp_alert_level = t_lvl

            if rt.abnormal_temp_rise and not rt.last_abnormal_temp_rise_logged:
                rt.last_abnormal_temp_rise_logged = True
                await self._record_motor_event(
                    db,
                    motor_id=motor_id,
                    event_type="aumento_termico_anormal",
                    severity="warning",
                    sensor="DS18B20",
                    title="Aumento térmico rápido anormal",
                    description=(
                        f"Tasa de calentamiento de {rt.temperature_rate_c_per_min:.2f} °C/min "
                        f"supera el límite preventivo de {self.settings.temp_rate_warning_c_per_min:.1f} °C/min."
                    ),
                    measured_value=rt.temperature_rate_c_per_min,
                    unit="°C/min",
                    timestamp_iso=ts_iso,
                    timestamp_epoch=ts_epoch,
                )
            elif not rt.abnormal_temp_rise:
                rt.last_abnormal_temp_rise_logged = False

            # Heating while stopped check (RPM == 0 and elevated/rising temp)
            heating_stopped = bool(
                rt.rpm is not None
                and rt.rpm == 0.0
                and (rt.temperature_c >= t_warn or rt.abnormal_temp_rise)
            )
            if heating_stopped and not rt.last_heating_stopped_logged:
                rt.last_heating_stopped_logged = True
                await self._record_motor_event(
                    db,
                    motor_id=motor_id,
                    event_type="calentamiento_motor_detenido",
                    severity="warning",
                    sensor="DS18B20",
                    title="Calentamiento anómalo con motor detenido",
                    description=(
                        f"Temperatura de {rt.temperature_c:.2f} °C con motor a 0 RPM "
                        f"(tasa {rt.temperature_rate_c_per_min or 0.0:.2f} °C/min)."
                    ),
                    measured_value=rt.temperature_c,
                    unit="°C",
                    timestamp_iso=ts_iso,
                    timestamp_epoch=ts_epoch,
                )
            elif not heating_stopped:
                rt.last_heating_stopped_logged = False

        # 2. Dynamic vibration threshold escalation
        vib_mms = rt.vibration_metrics.get("vibration_mms")
        if vib_mms is not None:
            v_warn = float(thresholds["vibration_mms"]["warning"])
            v_crit = float(thresholds["vibration_mms"]["critical"])
            v_lvl = (
                "critical"
                if vib_mms >= v_crit
                else ("warning" if vib_mms >= v_warn else "normal")
            )
            if severity_rank[v_lvl] > severity_rank[rt.last_vib_alert_level]:
                vib_g = rt.vibration_metrics.get("vibration_g", 0.0)
                dom_hz = rt.vibration_metrics.get("vibration_dominant_freq_hz")
                hz_note = f", f_dom={dom_hz:.1f} Hz" if dom_hz is not None else ""
                await self._record_motor_event(
                    db,
                    motor_id=motor_id,
                    event_type="anomalia_vibracion",
                    severity=v_lvl,
                    sensor="ADXL345",
                    title=(
                        "Vibración mecánica crítica (sin gravedad)"
                        if v_lvl == "critical"
                        else "Vibración mecánica preventiva detectada"
                    ),
                    description=(
                        f"ADXL345 RMS dinámico = {vib_mms:.2f} mm/s ({vib_g:.4f} g{hz_note}) "
                        f"superó el umbral {v_lvl} ({v_crit if v_lvl == 'critical' else v_warn:.2f} mm/s)."
                    ),
                    measured_value=vib_mms,
                    unit="mm/s",
                    timestamp_iso=ts_iso,
                    timestamp_epoch=ts_epoch,
                )
            rt.last_vib_alert_level = v_lvl

        # 3. RPM deviation (low operating speed > 0 & < rpm_min_operating, or overspeed >= warning)
        if rt.rpm is not None and trigger_sensor == "rpm":
            r_warn = float(thresholds["rpm"]["warning"])
            r_crit = float(thresholds["rpm"]["critical"])
            if rt.rpm >= r_crit:
                dev_state = "critical_high"
            elif rt.rpm >= r_warn:
                dev_state = "warning_high"
            elif 0.0 < rt.rpm < self.settings.rpm_min_operating:
                dev_state = "warning_low"
            else:
                dev_state = "normal"

            if dev_state != "normal" and dev_state != rt.last_rpm_deviation_state:
                sev = "critical" if dev_state == "critical_high" else "warning"
                desc_msg = (
                    f"Velocidad {rt.rpm:.0f} RPM por debajo del mínimo operativo ({self.settings.rpm_min_operating:.0f} RPM)."
                    if dev_state == "warning_low"
                    else f"Sobrevelocidad detectada: {rt.rpm:.0f} RPM (umbral: {r_crit if sev == 'critical' else r_warn:.0f} RPM)."
                )
                await self._record_motor_event(
                    db,
                    motor_id=motor_id,
                    event_type="desviacion_rpm",
                    severity=sev,
                    sensor="HALL",
                    title="Desviación de velocidad (RPM)",
                    description=desc_msg,
                    measured_value=rt.rpm,
                    unit="RPM",
                    timestamp_iso=ts_iso,
                    timestamp_epoch=ts_epoch,
                )
            rt.last_rpm_deviation_state = dev_state

        # 4. Validated AI anomaly event
        if prediction.get("status") == "ok":
            p_class = prediction.get("predicted_class")
            is_anom = bool(prediction.get("is_anomaly")) or (
                p_class is not None and p_class != "normal"
            )
            fault_id = str(p_class or ("anomalia" if is_anom else "normal"))
            if is_anom and fault_id != rt.last_ai_fault_logged:
                rt.last_ai_fault_logged = fault_id
                label = prediction.get("predicted_label") or fault_id
                conf = prediction.get("confidence")
                conf_txt = f" (confianza {conf:.1f}%)" if conf is not None else ""
                await self._record_motor_event(
                    db,
                    motor_id=motor_id,
                    event_type="anomalia_ia",
                    severity=(
                        "critical"
                        if p_class in ("sobrecalentamiento", "sobrecarga")
                        else "warning"
                    ),
                    sensor="IA",
                    title=f"Diagnóstico IA: {label}",
                    description=f"Modelo validado de 3 sensores detectó {label}{conf_txt}. {prediction.get('recommendation') or ''}".strip(),
                    measured_value=conf,
                    unit="%",
                    timestamp_iso=ts_iso,
                    timestamp_epoch=ts_epoch,
                )
            elif not is_anom:
                rt.last_ai_fault_logged = None

    # =========================================================================
    # Backward-Compatible Consolidated REST / Batch Ingestion
    # =========================================================================

    async def ingest_single_telemetry_async(
        self, frame: TelemetryFrame
    ) -> dict[str, Any]:
        with self.db_manager.session_factory() as db:
            return await self.ingest_single_telemetry(db, frame)

    async def ingest_batch_telemetry_async(
        self, batch: TelemetryBatchRequest
    ) -> dict[str, Any]:
        with self.db_manager.session_factory() as db:
            return self.ingest_batch_telemetry(db, batch)

    async def ingest_single_telemetry(
        self, db: Session, frame: TelemetryFrame
    ) -> dict[str, Any]:
        rt = self._get_motor_state(frame.motor_id)
        # Real Data Priority: ignore simulator/synthetic frames once real ESP32 MQTT sensors are active!
        if rt.real_data_active:
            return {
                "status": "ignored_while_real_data_active",
                "duplicate_ignored": True,
                "real_data_active": True,
                "telemetry_id": None,
                "prediction": rt.latest_prediction
                or build_unavailable_prediction(
                    frame.motor_id,
                    frame.timestamp,
                    "Datos reales MQTT activos; trama del simulador ignorada.",
                ),
                "alerts_triggered": [],
            }

        variants = motor_id_variants(frame.motor_id)
        existing = db.scalar(
            select(TelemetryRecord).where(
                TelemetryRecord.motor_id.in_(variants),
                TelemetryRecord.timestamp_iso == frame.timestamp,
            )
        )
        if existing is not None:
            return {
                "status": "accepted",
                "duplicate_ignored": True,
                "telemetry_id": None,
                "prediction": _record_to_prediction_dict(existing),
                "alerts_triggered": [],
            }

        cfg = self.get_or_create_threshold_config(db, frame.motor_id)
        thresholds = cfg["thresholds"]
        sensors = frame.sensors.to_enriched_dict()

        win = self._recent_windows.setdefault(rt.alias_key, deque(maxlen=10))
        prediction = await self.ai_client.predict(
            motor_id=frame.motor_id,
            timestamp=frame.timestamp,
            sensors=sensors,
            window=list(win),
        )

        thresh_level, violations = evaluate_threshold_violations(
            sensors, thresholds, rpm_min_operating=self.settings.rpm_min_operating
        )
        severity_rank = {"normal": 0, "warning": 1, "critical": 2}
        local_lvl = (
            frame.local_status.alert_level if frame.local_status is not None else "normal"
        )
        pred_class = prediction.get("predicted_class")
        ai_sev = (
            CLASS_CATALOG.get(str(pred_class), CLASS_CATALOG["normal"])["severity"]
            if prediction.get("status") == "ok"
            and pred_class is not None
            and pred_class != "normal"
            and float(prediction.get("confidence") or 0.0) >= 55.0
            else "normal"
        )
        effective_level = max(
            (thresh_level, local_lvl, ai_sev),
            key=lambda s: severity_rank.get(s, 0),
        )
        led_map = {"normal": "verde", "warning": "amarillo", "critical": "rojo"}
        led_color = (
            frame.local_status.led_color
            if frame.local_status is not None
            and severity_rank.get(local_lvl, 0) >= severity_rank[effective_level]
            else led_map[effective_level]
        )
        buzzer_active = (
            bool(frame.local_status.buzzer_active)
            if frame.local_status is not None and frame.local_status.buzzer_active
            else (effective_level == "critical")
        )
        relay_cutoff = (
            bool(frame.local_status.relay_cutoff)
            if frame.local_status is not None
            else False
        )
        wifi_rssi = (
            frame.local_status.wifi_rssi_dbm if frame.local_status is not None else -58
        )
        thresh_ver = (
            frame.local_status.thresholds_version
            if frame.local_status is not None
            else cfg["version"]
        )

        row = TelemetryRecord(
            motor_id=frame.motor_id,
            timestamp_iso=frame.timestamp,
            timestamp_epoch=frame.timestamp_epoch,
            date_day=frame.date_day,
            data_source="rest_telemetry",
            sequence_id=frame.sequence_id,
            is_buffered=frame.is_buffered,
            operating_mode=frame.operating_mode,
            temperature_c=sensors["temperature_c"],
            vibration_mms=sensors["vibration_mms"],
            vibration_g=sensors["vibration_g"],
            vibration_std_g=sensors["vibration_std_g"],
            vibration_peak_g=sensors["vibration_peak_g"],
            vibration_crest_factor=sensors["vibration_crest_factor"],
            vibration_kurtosis=sensors["vibration_kurtosis"],
            vibration_dominant_freq_hz=sensors["vibration_dominant_freq_hz"],
            vib_x_g=sensors["vib_x_g"],
            vib_y_g=sensors["vib_y_g"],
            vib_z_g=sensors["vib_z_g"],
            current_a=sensors["current_a"],
            rpm=sensors["rpm"],
            pulsos=sensors["pulsos"],
            alert_level=effective_level,
            led_color=led_color,
            buzzer_active=buzzer_active,
            relay_cutoff=relay_cutoff,
            wifi_rssi_dbm=wifi_rssi,
            thresholds_version=thresh_ver,
            is_anomaly=prediction.get("is_anomaly"),
            anomaly_score=prediction.get("anomaly_score"),
            predicted_class=pred_class,
            predicted_label=prediction.get("predicted_label"),
            confidence_pct=prediction.get("confidence"),
            probabilities_json=(
                json.dumps(prediction["probabilities"])
                if prediction.get("probabilities") is not None
                else None
            ),
            health_score_pct=prediction.get("health_score"),
            health_band=prediction.get("health_status"),
            rul_hours_estimate=prediction.get("rul_hours_estimate"),
            recommendation=prediction.get("recommendation"),
            created_at_iso=format_utc_now(),
        )

        try:
            db.add(row)
            db.commit()
            db.refresh(row)
        except IntegrityError:
            db.rollback()
            return {
                "status": "accepted",
                "duplicate_ignored": True,
                "telemetry_id": None,
                "prediction": prediction,
                "alerts_triggered": [],
            }

        dispatched_alerts: list[dict[str, Any]] = []
        if not frame.is_buffered:
            win.append(sensors)
            notif_cfg = cfg["notification_config"]
            dispatched_alerts, _ = await self.notification_engine.evaluate_and_notify(
                db,
                motor_id=frame.motor_id,
                telemetry_timestamp=frame.timestamp,
                sensors=sensors,
                violations=violations,
                prediction=prediction,
                recipient_email=notif_cfg["recipient_email"],
                cooldown_seconds=notif_cfg["cooldown_seconds"],
                smtp_enabled=notif_cfg["smtp_enabled"],
            )

            now_mono = self._monotonic()
            rt.display_motor_id = frame.motor_id
            rt.last_seen_monotonic = now_mono
            rt.is_online = True
            rt.ever_connected = True
            rt.prev_rpm = rt.rpm
            rt.rpm = sensors["rpm"]
            rt.temperature_c = sensors["temperature_c"]
            rt.current_a = sensors["current_a"]
            rt.latest_telemetry = _record_to_telemetry_dict(row)
            rt.latest_prediction = prediction
            rt.live_frames_received += 1
            if dispatched_alerts:
                rt.recent_alert = dispatched_alerts[0]

            if (rt.prev_rpm is not None and rt.prev_rpm > 0.0) and rt.rpm == 0.0:
                await self._record_motor_event(
                    db,
                    motor_id=frame.motor_id,
                    event_type="parada_motor",
                    severity="info",
                    sensor="HALL",
                    title="Motor detenido (0 RPM)",
                    description="Transición a 0 RPM con nodo en línea.",
                    measured_value=0.0,
                    unit="RPM",
                    timestamp_iso=frame.timestamp,
                    timestamp_epoch=frame.timestamp_epoch,
                )

            snapshot = self.get_live_snapshot(db, motor_id=frame.motor_id)
            await self.ws_hub.broadcast(
                {
                    "type": "telemetry_update",
                    "timestamp": frame.timestamp,
                    **snapshot,
                    "data": snapshot,
                }
            )
            for alert_item in dispatched_alerts:
                await self.ws_hub.broadcast(
                    {
                        "type": "alert_created",
                        "timestamp": alert_item["created_at"],
                        "motor_id": frame.motor_id,
                        "alert": alert_item,
                        "notification": alert_item,
                        "data": alert_item,
                    }
                )

        return {
            "status": "accepted",
            "duplicate_ignored": False,
            "telemetry_id": row.id,
            "prediction": prediction,
            "alerts_triggered": dispatched_alerts,
        }

    def ingest_batch_telemetry(
        self, db: Session, batch: TelemetryBatchRequest
    ) -> dict[str, Any]:
        """Chronological idempotent offline batch ingestion without inventing fake AI predictions."""
        rt = self._get_motor_state(batch.motor_id)
        if rt.real_data_active:
            return {
                "status": "ignored_while_real_data_active",
                "received": len(batch.frames),
                "inserted": 0,
                "duplicates_ignored": len(batch.frames),
            }

        received = len(batch.frames)
        if received == 0:
            return {
                "status": "ok",
                "received": 0,
                "inserted": 0,
                "duplicates_ignored": 0,
            }

        ordered = sorted(
            batch.frames,
            key=lambda f: (
                f.timestamp_epoch,
                f.sequence_id if f.sequence_id is not None else 0,
            ),
        )

        unique_frames: list[TelemetryFrame] = []
        seen_keys: set[tuple[str, str]] = set()
        for f in ordered:
            k = (motor_alias_key(f.motor_id), f.timestamp)
            if k not in seen_keys:
                seen_keys.add(k)
                unique_frames.append(f)

        by_alias: dict[str, list[str]] = {}
        for f in unique_frames:
            by_alias.setdefault(motor_alias_key(f.motor_id), []).append(f.timestamp)

        existing_keys: set[tuple[str, str]] = set()
        for akey, ts_list in by_alias.items():
            variants = motor_id_variants(akey)
            for idx in range(0, len(ts_list), 450):
                chunk = ts_list[idx : idx + 450]
                found = db.scalars(
                    select(TelemetryRecord.timestamp_iso).where(
                        TelemetryRecord.motor_id.in_(variants),
                        TelemetryRecord.timestamp_iso.in_(chunk),
                    )
                ).all()
                for ts_found in found:
                    existing_keys.add((akey, ts_found))

        now_iso = format_utc_now()
        severity_rank = {"normal": 0, "warning": 1, "critical": 2}
        led_map = {"normal": "verde", "warning": "amarillo", "critical": "rojo"}
        to_insert: list[TelemetryRecord] = []

        for f in unique_frames:
            akey = motor_alias_key(f.motor_id)
            if (akey, f.timestamp) in existing_keys:
                continue

            cfg = self.get_or_create_threshold_config(db, f.motor_id)
            sensors = f.sensors.to_enriched_dict()
            thresh_lvl, _ = evaluate_threshold_violations(
                sensors, cfg["thresholds"], rpm_min_operating=self.settings.rpm_min_operating
            )
            local_lvl = (
                f.local_status.alert_level if f.local_status is not None else "normal"
            )
            eff_lvl = (
                thresh_lvl
                if severity_rank[thresh_lvl] >= severity_rank.get(local_lvl, 0)
                else local_lvl
            )
            to_insert.append(
                TelemetryRecord(
                    motor_id=f.motor_id,
                    timestamp_iso=f.timestamp,
                    timestamp_epoch=f.timestamp_epoch,
                    date_day=f.date_day,
                    data_source="rest_telemetry",
                    sequence_id=f.sequence_id,
                    is_buffered=bool(f.is_buffered),
                    operating_mode=f.operating_mode,
                    temperature_c=sensors["temperature_c"],
                    vibration_mms=sensors["vibration_mms"],
                    vibration_g=sensors["vibration_g"],
                    vibration_std_g=sensors["vibration_std_g"],
                    vibration_peak_g=sensors["vibration_peak_g"],
                    vibration_crest_factor=sensors["vibration_crest_factor"],
                    vibration_kurtosis=sensors["vibration_kurtosis"],
                    vibration_dominant_freq_hz=sensors["vibration_dominant_freq_hz"],
                    vib_x_g=sensors["vib_x_g"],
                    vib_y_g=sensors["vib_y_g"],
                    vib_z_g=sensors["vib_z_g"],
                    current_a=sensors["current_a"],
                    rpm=sensors["rpm"],
                    pulsos=sensors["pulsos"],
                    alert_level=eff_lvl,
                    led_color=(
                        f.local_status.led_color
                        if f.local_status is not None
                        and severity_rank.get(local_lvl, 0) >= severity_rank[eff_lvl]
                        else led_map[eff_lvl]
                    ),
                    buzzer_active=(
                        bool(f.local_status.buzzer_active)
                        if f.local_status is not None and f.local_status.buzzer_active
                        else (eff_lvl == "critical")
                    ),
                    relay_cutoff=(
                        bool(f.local_status.relay_cutoff)
                        if f.local_status is not None
                        else False
                    ),
                    wifi_rssi_dbm=(
                        f.local_status.wifi_rssi_dbm if f.local_status is not None else -58
                    ),
                    thresholds_version=(
                        f.local_status.thresholds_version
                        if f.local_status is not None
                        else cfg["version"]
                    ),
                    # Strict anti-fabrication: offline buffered rows without validated AI execution keep null predictions
                    is_anomaly=None,
                    predicted_class=None,
                    predicted_label=None,
                    confidence_pct=None,
                    probabilities_json=None,
                    health_score_pct=None,
                    health_band=None,
                    rul_hours_estimate=None,
                    recommendation=None,
                    created_at_iso=now_iso,
                )
            )

        inserted = 0
        if to_insert:
            try:
                db.add_all(to_insert)
                db.commit()
                inserted = len(to_insert)
            except IntegrityError:
                db.rollback()
                for row_item in to_insert:
                    try:
                        db.add(row_item)
                        db.commit()
                        inserted += 1
                    except IntegrityError:
                        db.rollback()

        return {
            "status": "ok",
            "received": received,
            "inserted": inserted,
            "duplicates_ignored": received - inserted,
        }

    # =========================================================================
    # Live Snapshot, Thresholds, Sampling Config, History, Events, Health 7d
    # =========================================================================

    def get_or_create_threshold_config(
        self, db: Session, motor_id: str = PRIMARY_MOTOR_ID
    ) -> dict[str, Any]:
        akey = motor_alias_key(motor_id)
        if akey in self._threshold_cache:
            cached = dict(self._threshold_cache[akey])
            cached["motor_id"] = motor_id
            return cached

        row: MotorThresholdConfig | None = None
        for candidate in motor_id_variants(akey):
            row = db.get(MotorThresholdConfig, candidate)
            if row is not None:
                break

        if row is None:
            now_iso = format_utc_now()
            row = MotorThresholdConfig(
                motor_id=akey,
                version=1,
                updated_at=now_iso,
                thresholds_json=json.dumps(DEFAULT_THRESHOLDS),
                recipient_email=self.settings.alert_default_recipient,
                cooldown_seconds=self.settings.default_cooldown_seconds,
                smtp_enabled=bool(self.settings.smtp_host),
                operating_hours_base=184.5,
            )
            db.add(row)
            db.commit()
            db.refresh(row)

        parsed = {
            "motor_id": motor_id,
            "version": row.version,
            "updated_at": row.updated_at,
            "rpm_min_operating": self.settings.rpm_min_operating,
            "thresholds": json.loads(row.thresholds_json),
            "notification_config": {
                "recipient_email": row.recipient_email,
                "cooldown_seconds": row.cooldown_seconds,
                "smtp_enabled": bool(row.smtp_enabled or self.settings.smtp_host),
            },
            "operating_hours_base": row.operating_hours_base,
        }
        self._threshold_cache[akey] = parsed
        return parsed

    def _compute_rpm_correlations(
        self, rt: MotorRuntimeState, thresholds: dict[str, dict[str, float]]
    ) -> dict[str, Any]:
        rpm_val = rt.rpm
        temp_val = rt.temperature_c
        vib_mms = rt.vibration_metrics.get("vibration_mms")
        warn_temp = float(thresholds["temperature_c"]["warning"])

        temp_per_krpm: float | None = None
        vib_per_krpm: float | None = None
        if rpm_val is not None and rpm_val >= 50.0:
            krpm = rpm_val / 1000.0
            if temp_val is not None:
                temp_per_krpm = round(temp_val / krpm, 2)
            if vib_mms is not None:
                vib_per_krpm = round(vib_mms / krpm, 3)

        heating_stopped = bool(
            rpm_val is not None
            and rpm_val == 0.0
            and temp_val is not None
            and (temp_val >= warn_temp or rt.abnormal_temp_rise)
        )
        rpm_deviation = bool(
            rpm_val is not None
            and (
                (0.0 < rpm_val < self.settings.rpm_min_operating)
                or rpm_val >= float(thresholds["rpm"]["warning"])
            )
        )
        return {
            "temp_per_1000_rpm": temp_per_krpm,
            "vib_mms_per_1000_rpm": vib_per_krpm,
            "heating_while_stopped": heating_stopped,
            "rpm_min_operating": self.settings.rpm_min_operating,
            "rpm_deviation": rpm_deviation,
        }

    def get_live_snapshot(
        self, db: Session, motor_id: str | None = None
    ) -> dict[str, Any]:
        rt = self._get_motor_state(motor_id)
        effective_motor_id = (
            motor_id.strip()
            if motor_id and motor_id.strip()
            else rt.display_motor_id
        )
        cfg = self.get_or_create_threshold_config(db, effective_motor_id)
        operating_hours = round(
            float(cfg["operating_hours_base"]) + (rt.live_frames_received / 3600.0), 2
        )

        latest_tel = rt.latest_telemetry
        latest_pred = rt.latest_prediction
        last_db_row: TelemetryRecord | None = None

        if latest_tel is None:
            variants = motor_id_variants(effective_motor_id)
            stmt = select(TelemetryRecord).where(TelemetryRecord.motor_id.in_(variants))
            if rt.real_data_active:
                stmt = stmt.where(TelemetryRecord.data_source == "mqtt_real")
            last_db_row = db.scalar(
                stmt.order_by(desc(TelemetryRecord.timestamp_epoch)).limit(1)
            )
            if last_db_row is not None:
                latest_tel = _record_to_telemetry_dict(last_db_row)
                latest_pred = _record_to_prediction_dict(last_db_row)

        if latest_pred is None:
            latest_pred = build_unavailable_prediction(
                motor_id=effective_motor_id,
                timestamp=(latest_tel or {}).get("timestamp"),
                diagnostic_status="Esperando lecturas completas de los 3 sensores",
            )

        elapsed: float | None = None
        if rt.last_seen_monotonic is not None:
            elapsed = max(0.0, self._monotonic() - rt.last_seen_monotonic)

        is_disconnected = (
            elapsed is None or elapsed > self.settings.node_timeout_seconds
        )
        sensor_status = self._build_sensor_status_map(rt, force_stale=is_disconnected)
        rpm_correlations = self._compute_rpm_correlations(rt, cfg["thresholds"])

        # CRITICAL DISTINCTION: Communication loss != stopped motor!
        if is_disconnected:
            rt.is_online = False
            if elapsed is not None:
                sec_since: float | None = round(elapsed, 2)
            elif last_db_row is not None:
                sec_since = round(
                    max(
                        self.settings.node_timeout_seconds + 1.0,
                        self._wall_clock() - last_db_row.timestamp_epoch,
                    ),
                    2,
                )
            else:
                sec_since = None

            return {
                "motor_id": effective_motor_id,
                "connection_status": "disconnected",
                "motor_state": "sin_comunicacion",
                "is_stopped": None,
                "real_data_active": rt.real_data_active,
                "data_available": False,
                "seconds_since_last_frame": sec_since,
                "status_message": "Pérdida de comunicación con ESP32 (estado del motor desconocido)",
                "sensor_status": sensor_status,
                "rpm_correlations": rpm_correlations,
                "temperature_rate_c_per_min": rt.temperature_rate_c_per_min,
                "abnormal_temp_rise": rt.abnormal_temp_rise,
                "latest_telemetry": latest_tel,
                "latest_prediction": latest_pred,
                "active_thresholds": cfg["thresholds"],
                "thresholds_version": cfg["version"],
                "operating_hours_total": operating_hours,
                "recent_alert": rt.recent_alert,
                "recent_event": rt.recent_event,
            }

        # ESP32 is online (fresh telemetry within NODE_TIMEOUT_SECONDS)
        sensors = (latest_tel or {}).get("sensors", {})
        raw_rpm = rt.rpm if rt.rpm is not None else sensors.get("rpm")
        if raw_rpm is None:
            motor_state = "encendido"
            is_stopped: bool | None = None
            status_msg = "ESP32 en línea — Esperando sensor HALL de RPM"
        elif float(raw_rpm) == 0.0:
            motor_state = "detenido"
            is_stopped = True
            status_msg = "Motor detenido (0 RPM · ESP32 en línea)"
        else:
            motor_state = "encendido"
            is_stopped = False
            status_msg = "Motor en operación (ESP32 en línea)"

        return {
            "motor_id": effective_motor_id,
            "connection_status": "online",
            "motor_state": motor_state,
            "is_stopped": is_stopped,
            "real_data_active": rt.real_data_active,
            "data_available": True,
            "seconds_since_last_frame": round(elapsed, 2),
            "status_message": status_msg,
            "sensor_status": sensor_status,
            "rpm_correlations": rpm_correlations,
            "temperature_rate_c_per_min": rt.temperature_rate_c_per_min,
            "abnormal_temp_rise": rt.abnormal_temp_rise,
            "latest_telemetry": latest_tel,
            "latest_prediction": latest_pred,
            "active_thresholds": cfg["thresholds"],
            "thresholds_version": cfg["version"],
            "operating_hours_total": operating_hours,
            "recent_alert": rt.recent_alert,
            "recent_event": rt.recent_event,
        }

    def get_mqtt_status(self, motor_id: str = PRIMARY_MOTOR_ID) -> dict[str, Any]:
        samp = self.get_sampling_config(motor_id)
        base = self.mqtt_bridge.get_status_dict(
            duplicates_ignored=self.mqtt_duplicates_ignored,
            real_data_active=self.real_data_active,
            sampling_config=samp,
        )
        # Include alias keys expected by frontend MqttBrokerStatus
        base["last_message_iso"] = base["last_message_timestamp"]
        base["total_messages"] = base["messages_received_total"]
        return base

    def get_sampling_config(self, motor_id: str = PRIMARY_MOTOR_ID) -> dict[str, Any]:
        akey = motor_alias_key(motor_id)
        cfg = self._sampling_configs.get(akey)
        if cfg is None:
            cfg = {
                "motor_id": akey,
                **DEFAULT_SAMPLING_CONFIG,
                "updated_at": format_utc_now(),
            }
            self._sampling_configs[akey] = cfg
        return {**cfg, "motor_id": motor_id}

    def update_sampling_config(
        self, req: SamplingConfigUpdateRequest
    ) -> dict[str, Any]:
        akey = motor_alias_key(req.motor_id)
        now_iso = format_utc_now()
        payload = {
            "motor_id": akey,
            "fs_hz": req.fs_hz,
            "block_size": req.block_size,
            "enabled": req.enabled,
            "updated_at": now_iso,
        }
        self._sampling_configs[akey] = payload
        published = self.mqtt_bridge.publish_sampling_config(akey, payload)
        return {
            **payload,
            "motor_id": req.motor_id,
            "topic": f"motores/{akey}/config/muestreo",
            "published_to_mqtt": published,
        }

    async def update_thresholds(
        self, db: Session, req: ThresholdsUpdateRequest
    ) -> dict[str, Any]:
        akey = motor_alias_key(req.motor_id)
        row: MotorThresholdConfig | None = None
        for candidate in motor_id_variants(akey):
            row = db.get(MotorThresholdConfig, candidate)
            if row is not None:
                break

        now_iso = format_utc_now()
        new_thresholds = req.thresholds.to_dict()

        if row is None:
            notif = req.notification_config
            row = MotorThresholdConfig(
                motor_id=akey,
                version=1,
                updated_at=now_iso,
                thresholds_json=json.dumps(new_thresholds),
                recipient_email=(
                    notif.recipient_email
                    if notif is not None
                    else self.settings.alert_default_recipient
                ),
                cooldown_seconds=(
                    notif.cooldown_seconds
                    if notif is not None
                    else self.settings.default_cooldown_seconds
                ),
                smtp_enabled=(
                    bool(notif.smtp_enabled)
                    if notif is not None and notif.smtp_enabled is not None
                    else bool(self.settings.smtp_host)
                ),
                operating_hours_base=184.5,
            )
            db.add(row)
        else:
            row.version = int(row.version) + 1
            row.updated_at = now_iso
            row.thresholds_json = json.dumps(new_thresholds)
            if req.notification_config is not None:
                row.recipient_email = req.notification_config.recipient_email
                row.cooldown_seconds = req.notification_config.cooldown_seconds
                if req.notification_config.smtp_enabled is not None:
                    row.smtp_enabled = req.notification_config.smtp_enabled

        db.commit()
        db.refresh(row)

        response_obj = {
            "motor_id": req.motor_id,
            "version": row.version,
            "updated_at": row.updated_at,
            "rpm_min_operating": self.settings.rpm_min_operating,
            "thresholds": new_thresholds,
            "notification_config": {
                "recipient_email": row.recipient_email,
                "cooldown_seconds": row.cooldown_seconds,
                "smtp_enabled": bool(row.smtp_enabled or self.settings.smtp_host),
            },
        }
        self._threshold_cache[akey] = {
            **response_obj,
            "operating_hours_base": row.operating_hours_base,
        }

        self.mqtt_bridge.publish_thresholds(req.motor_id, response_obj)

        if not self.real_data_active:
            try:
                sim_client = await self._get_sim_client()
                await sim_client.post(
                    f"{self.settings.simulator_url}/control/thresholds",
                    json=response_obj,
                    timeout=1.2,
                )
            except Exception as exc:
                logger.debug("Simulator threshold push skipped (%s).", exc)

        ws_payload = {
            "type": "thresholds_updated",
            "timestamp": now_iso,
            **response_obj,
            "data": response_obj,
        }
        await self.ws_hub.broadcast(ws_payload)
        return response_obj

    def _build_history_stmt(
        self,
        db: Session,
        *,
        motor_id: str,
        start_date: str | None,
        end_date: str | None,
        variable: str,
        event_type: str,
    ) -> tuple[Select[tuple[TelemetryRecord]], str]:
        var_norm = (variable or "all").strip().lower()
        var_aliases = {
            "all": "all",
            "todas": "all",
            "temperature_c": "temperature_c",
            "temperatura": "temperature_c",
            "vibration_mms": "vibration_mms",
            "vibracion": "vibration_mms",
            "vibración": "vibration_mms",
            "current_a": "current_a",
            "corriente": "current_a",
            "rpm": "rpm",
            "velocidad": "rpm",
        }
        if var_norm not in var_aliases:
            raise ValueError(
                f"Variable de filtro inválida: {variable!r}. Use all, temperature_c, vibration_mms, current_a o rpm."
            )
        canonical_var = var_aliases[var_norm]

        evt_norm = (event_type or "all").strip().lower()
        evt_aliases = {
            "all": "all",
            "todos": "all",
            "normal": "normal",
            "warning": "warning",
            "advertencia": "warning",
            "critical": "critical",
            "critico": "critical",
            "crítico": "critical",
            "desbalance": "desbalance",
            "sobrecalentamiento": "sobrecalentamiento",
            "sobrecarga": "sobrecarga",
            "desgaste_rodamiento": "desgaste_rodamiento",
            "desgaste de rodamiento": "desgaste_rodamiento",
        }
        if evt_norm not in evt_aliases:
            raise ValueError(f"Tipo de evento inválido: {event_type!r}.")
        canonical_evt = evt_aliases[evt_norm]

        variants = motor_id_variants(motor_id)
        stmt = select(TelemetryRecord).where(TelemetryRecord.motor_id.in_(variants))
        # When real ESP32 data is active, exclude any legacy `seed` rows so real history is never polluted!
        rt = self._get_motor_state(motor_id)
        if rt.real_data_active:
            stmt = stmt.where(TelemetryRecord.data_source != "seed")

        if start_date and start_date.strip():
            _, start_epoch, _ = parse_iso_timestamp(start_date.strip())
            stmt = stmt.where(TelemetryRecord.timestamp_epoch >= start_epoch)

        if end_date and end_date.strip():
            _, end_epoch, _ = parse_iso_timestamp(
                end_date.strip(), end_of_day_if_date_only=True
            )
            stmt = stmt.where(TelemetryRecord.timestamp_epoch <= end_epoch)

        if canonical_evt in ("normal", "warning", "critical"):
            if canonical_var != "all" and canonical_evt in ("warning", "critical"):
                cfg = self.get_or_create_threshold_config(db, motor_id)
                t_pair = cfg["thresholds"][canonical_var]
                col = getattr(TelemetryRecord, canonical_var)
                stmt = stmt.where(col.is_not(None))
                if canonical_evt == "critical":
                    stmt = stmt.where(col >= float(t_pair["critical"]))
                else:
                    stmt = stmt.where(
                        col >= float(t_pair["warning"]),
                        col < float(t_pair["critical"]),
                    )
            else:
                stmt = stmt.where(TelemetryRecord.alert_level == canonical_evt)
        elif canonical_evt in CLASS_CATALOG:
            stmt = stmt.where(TelemetryRecord.predicted_class == canonical_evt)

        return stmt, canonical_var

    def query_history(
        self,
        db: Session,
        *,
        motor_id: str = PRIMARY_MOTOR_ID,
        start_date: str | None = None,
        end_date: str | None = None,
        variable: str = "all",
        event_type: str = "all",
        page: int = 1,
        page_size: int = 50,
        sort: str = "asc",
    ) -> dict[str, Any]:
        stmt, canonical_var = self._build_history_stmt(
            db,
            motor_id=motor_id,
            start_date=start_date,
            end_date=end_date,
            variable=variable,
            event_type=event_type,
        )
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(db.scalar(count_stmt) or 0)

        order_clause = (
            desc(TelemetryRecord.timestamp_epoch)
            if sort.strip().lower() == "desc"
            else asc(TelemetryRecord.timestamp_epoch)
        )
        offset = max(0, (page - 1) * page_size)
        rows = db.scalars(
            stmt.order_by(order_clause, asc(TelemetryRecord.id))
            .offset(offset)
            .limit(page_size)
        ).all()

        items = [_record_to_history_item(r, canonical_var) for r in rows]
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "empty_message": (
                "Sin registros para los criterios seleccionados" if total == 0 else None
            ),
        }

    def export_history_csv(
        self,
        db: Session,
        *,
        motor_id: str = PRIMARY_MOTOR_ID,
        start_date: str | None = None,
        end_date: str | None = None,
        variable: str = "all",
        event_type: str = "all",
        include_triaxial: bool = False,
    ) -> str:
        stmt, _ = self._build_history_stmt(
            db,
            motor_id=motor_id,
            start_date=start_date,
            end_date=end_date,
            variable=variable,
            event_type=event_type,
        )
        rows = db.scalars(
            stmt.order_by(asc(TelemetryRecord.timestamp_epoch), asc(TelemetryRecord.id))
        ).all()

        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        headers = [
            "timestamp_iso",
            "motor_id",
            "temperature_c",
            "vibration_mms",
            "vibration_g",
            "current_a",
            "rpm",
            "alert_level",
            "predicted_class",
            "confidence_pct",
            "health_score_pct",
            "is_buffered",
        ]
        if include_triaxial:
            headers.extend(
                ["vib_x_g", "vib_y_g", "vib_z_g", "vibration_std_g", "pulsos"]
            )
        writer.writerow(headers)

        def _fmt(v: Any) -> Any:
            return "" if v is None else v

        for r in rows:
            row_vals = [
                r.timestamp_iso,
                r.motor_id,
                _fmt(r.temperature_c),
                _fmt(r.vibration_mms),
                _fmt(r.vibration_g),
                _fmt(r.current_a),
                _fmt(r.rpm),
                r.alert_level,
                _fmt(r.predicted_class),
                _fmt(r.confidence_pct),
                _fmt(r.health_score_pct),
                "true" if r.is_buffered else "false",
            ]
            if include_triaxial:
                row_vals.extend(
                    [
                        _fmt(r.vib_x_g),
                        _fmt(r.vib_y_g),
                        _fmt(r.vib_z_g),
                        _fmt(r.vibration_std_g),
                        _fmt(r.pulsos),
                    ]
                )
            writer.writerow(row_vals)
        return buf.getvalue()

    def get_health_score_history(
        self,
        db: Session,
        *,
        motor_id: str = PRIMARY_MOTOR_ID,
        days: int = 7,
    ) -> dict[str, Any]:
        cfg = self.get_or_create_threshold_config(db, motor_id)
        rt = self._get_motor_state(motor_id)
        operating_hours = round(
            float(cfg["operating_hours_base"]) + (rt.live_frames_received / 3600.0), 2
        )

        variants = motor_id_variants(motor_id)
        base_stmt = select(TelemetryRecord).where(
            TelemetryRecord.motor_id.in_(variants),
            TelemetryRecord.health_score_pct.is_not(None),
        )
        if rt.real_data_active:
            base_stmt = base_stmt.where(TelemetryRecord.data_source != "seed")

        latest_row = db.scalar(
            base_stmt.order_by(desc(TelemetryRecord.timestamp_epoch)).limit(1)
        )
        if latest_row is None or latest_row.health_score_pct is None:
            return {
                "motor_id": motor_id,
                "current_health_score": None,
                "current_band": "verde",
                "operating_hours_total": operating_hours,
                "rul_hours_estimate": None,
                "recommendation": (
                    "Esperando lecturas completas de los 3 sensores (DS18B20, ADXL345, HALL) "
                    "y diagnóstico de modelo IA validado."
                ),
                "series_7d": [],
            }

        current_score = round(float(latest_row.health_score_pct), 1)
        current_band = health_band_from_score(current_score)
        rul_hours = latest_row.rul_hours_estimate
        recommendation = (
            latest_row.recommendation or CLASS_CATALOG["normal"]["recommendation"]
        )
        anchor_dt = datetime.fromtimestamp(
            latest_row.timestamp_epoch, tz=timezone.utc
        )

        start_day_dt = datetime(
            anchor_dt.year, anchor_dt.month, anchor_dt.day, tzinfo=timezone.utc
        ) - timedelta(days=max(1, days) - 1)
        start_day_str = start_day_dt.strftime("%Y-%m-%d")

        rows = db.scalars(
            base_stmt.where(TelemetryRecord.date_day >= start_day_str).order_by(
                asc(TelemetryRecord.timestamp_epoch)
            )
        ).all()

        grouped: dict[str, list[TelemetryRecord]] = {}
        for r in rows:
            grouped.setdefault(r.date_day, []).append(r)

        series_7d: list[dict[str, Any]] = []
        for day_str in sorted(grouped.keys())[-max(1, days) :]:
            bucket = grouped[day_str]
            dt_day = datetime.strptime(day_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            date_label = f"{dt_day.day:02d} {SPANISH_MONTHS_SHORT[dt_day.month]}"
            scores = [float(x.health_score_pct) for x in bucket if x.health_score_pct is not None]
            temps = [float(x.temperature_c) for x in bucket if x.temperature_c is not None]
            vibs = [float(x.vibration_mms) for x in bucket if x.vibration_mms is not None]
            currs = [float(x.current_a) for x in bucket if x.current_a is not None]

            avg_h = round(sum(scores) / len(scores), 1)
            min_h = round(min(scores), 1)
            anomalies = sum(
                1
                for x in bucket
                if x.alert_level != "normal"
                or (x.predicted_class is not None and x.predicted_class != "normal")
                or bool(x.is_anomaly)
            )
            series_7d.append(
                {
                    "timestamp": f"{day_str}T00:00:00Z",
                    "date_label": date_label,
                    "avg_health_score": avg_h,
                    "min_health_score": min_h,
                    "band": health_band_from_score(avg_h),
                    "avg_temperature_c": round(sum(temps) / len(temps), 2) if temps else None,
                    "avg_vibration_mms": round(sum(vibs) / len(vibs), 2) if vibs else None,
                    "avg_current_a": round(sum(currs) / len(currs), 2) if currs else None,
                    "anomaly_count": anomalies,
                }
            )

        return {
            "motor_id": motor_id,
            "current_health_score": current_score,
            "current_band": current_band,
            "operating_hours_total": operating_hours,
            "rul_hours_estimate": rul_hours,
            "recommendation": recommendation,
            "series_7d": series_7d,
        }

    def list_motor_events(
        self,
        db: Session,
        *,
        motor_id: str = PRIMARY_MOTOR_ID,
        limit: int = 100,
        event_type: str | None = None,
    ) -> dict[str, Any]:
        variants = motor_id_variants(motor_id)
        stmt = select(MotorEvent).where(MotorEvent.motor_id.in_(variants))
        if event_type and event_type.strip() and event_type.strip().lower() != "all":
            stmt = stmt.where(MotorEvent.event_type == event_type.strip())

        rows = db.scalars(
            stmt.order_by(desc(MotorEvent.timestamp_epoch), desc(MotorEvent.id)).limit(
                max(1, min(limit, 500))
            )
        ).all()
        items = [serialize_motor_event(r) for r in rows]
        return {
            "motor_id": motor_id,
            "total": len(items),
            "items": items,
            "events": items,
        }

    def list_notifications(
        self,
        db: Session,
        *,
        motor_id: str = PRIMARY_MOTOR_ID,
        limit: int = 50,
    ) -> dict[str, Any]:
        cfg = self.get_or_create_threshold_config(db, motor_id)
        variants = motor_id_variants(motor_id)
        rows = db.scalars(
            select(NotificationLog)
            .where(NotificationLog.motor_id.in_(variants))
            .order_by(desc(NotificationLog.created_epoch), desc(NotificationLog.id))
            .limit(max(1, min(limit, 500)))
        ).all()

        items = [serialize_notification(r) for r in rows]
        sent_count = sum(1 for x in items if x["status"] != "suppressed_cooldown")
        suppressed_count = sum(1 for x in items if x["status"] == "suppressed_cooldown")

        return {
            "motor_id": motor_id,
            "total": len(items),
            "sent_count": sent_count,
            "suppressed_count": suppressed_count,
            "cooldown_seconds": cfg["notification_config"]["cooldown_seconds"],
            "recipient_email": cfg["notification_config"]["recipient_email"],
            "items": items,
            "notifications": items,
        }

    async def proxy_simulator_status(self) -> tuple[int, dict[str, Any]]:
        try:
            client = await self._get_sim_client()
            resp = await client.get(
                f"{self.settings.simulator_url}/status", timeout=2.0
            )
            return resp.status_code, resp.json()
        except Exception as exc:
            return 503, {
                "status": "unavailable",
                "detail": f"Simulador no disponible en {self.settings.simulator_url}: {exc}",
            }

    async def proxy_simulator_control(
        self, action: str, payload: dict[str, Any]
    ) -> tuple[int, dict[str, Any]]:
        clean_action = action.strip("/")
        target_url = f"{self.settings.simulator_url}/control/{clean_action}"
        try:
            client = await self._get_sim_client()
            resp = await client.post(target_url, json=payload, timeout=5.0)
            return resp.status_code, resp.json()
        except Exception as exc:
            return 503, {
                "status": "unavailable",
                "detail": f"Simulador no disponible en {target_url}: {exc}",
            }

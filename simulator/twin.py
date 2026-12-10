"""
ESP32 Digital Twin Core (`simulator/twin.py`)
=============================================
Emulates the physical ESP32 motor-01 sensor node, autonomous local alert state machine,
LittleFS persistent circular buffer (`>= 3,600` frames = 60 min > 30 min minimum),
5 realistic electromechanical operating modes (`contracts/schemas.md` §3.1),
corrupt frame injector (`CP-04`), power disconnect (`CP-07`), and dual MQTT + HTTP transport.
"""

from __future__ import annotations

import asyncio
from collections import deque
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import logging
import math
import os
from pathlib import Path
import random
import threading
from typing import Any

import httpx

try:
    import paho.mqtt.client as mqtt
except ImportError:  # pragma: no cover
    mqtt = None  # type: ignore[assignment]

logger = logging.getLogger("simulator.twin")

SCHEMA_VERSION = "1.0"

VALID_OPERATING_MODES: tuple[str, ...] = (
    "normal",
    "desbalance",
    "sobrecalentamiento",
    "sobrecarga",
    "desgaste_rodamiento",
)

PHYSICAL_LIMITS: dict[str, tuple[float, float, str]] = {
    "temperature_c": (20.0, 85.0, "°C"),
    "vibration_mms": (0.1, 25.0, "mm/s"),
    "current_a": (0.2, 10.0, "A"),
    "rpm": (300.0, 3600.0, "RPM"),
}

DEFAULT_THRESHOLDS: dict[str, dict[str, float]] = {
    "temperature_c": {"warning": 60.0, "critical": 72.0},
    "vibration_mms": {"warning": 4.5, "critical": 7.1},
    "current_a": {"warning": 5.5, "critical": 7.5},
    "rpm": {"warning": 1950.0, "critical": 2200.0},
}


class ThresholdValidationError(ValueError):
    """Raised when threshold update violates physical ranges or warning < critical."""


def format_utc_iso(dt: datetime | None = None) -> str:
    """Format UTC datetime as ISO-8601 millisecond timestamp ('2026-12-05T13:15:02.120Z')."""
    target = dt if dt is not None else datetime.now(timezone.utc)
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    else:
        target = target.astimezone(timezone.utc)
    return target.strftime("%Y-%m-%dT%H:%M:%S.") + f"{target.microsecond // 1000:03d}Z"


def parse_utc_iso(ts: str) -> datetime:
    """Parse ISO-8601 timestamp with 'Z' or offset into timezone-aware UTC datetime."""
    cleaned = ts.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def validate_thresholds_dict(candidate: dict[str, Any]) -> dict[str, dict[str, float]]:
    """
    Validate all 4 threshold pairs strictly per `contracts/schemas.md` §3.2 (`CP-09`):
    1. `min_allowed <= warning < critical <= max_allowed`
    2. Finite numeric values only (`no NaN`, `no Infinity`, `no None`).
    """
    if not isinstance(candidate, dict):
        raise ThresholdValidationError("El objeto de umbrales debe ser un diccionario JSON válido.")

    normalized: dict[str, dict[str, float]] = {}
    for var_name, (min_val, max_val, unit) in PHYSICAL_LIMITS.items():
        if var_name not in candidate or not isinstance(candidate[var_name], dict):
            raise ThresholdValidationError(
                f"Falta la configuración de umbrales para '{var_name}' ({min_val}..{max_val} {unit})."
            )
        pair = candidate[var_name]
        raw_warn = pair.get("warning")
        raw_crit = pair.get("critical")
        if raw_warn is None or raw_crit is None or isinstance(raw_warn, bool) or isinstance(raw_crit, bool):
            raise ThresholdValidationError(
                f"Los umbrales 'warning' y 'critical' de '{var_name}' son obligatorios y numéricos."
            )
        try:
            warn_f = float(raw_warn)
            crit_f = float(raw_crit)
        except (TypeError, ValueError) as exc:
            raise ThresholdValidationError(
                f"Valores no numéricos en los umbrales de '{var_name}'."
            ) from exc

        if not math.isfinite(warn_f) or not math.isfinite(crit_f):
            raise ThresholdValidationError(
                f"No se permiten valores NaN o infinitos en los umbrales de '{var_name}'."
            )
        if warn_f < min_val or warn_f > max_val or crit_f < min_val or crit_f > max_val:
            raise ThresholdValidationError(
                f"Umbral fuera del rango físico permitido para '{var_name}' "
                f"({min_val} a {max_val} {unit}): recibido warning={warn_f}, critical={crit_f}."
            )
        if crit_f <= warn_f:
            raise ThresholdValidationError(
                f"Regla violada en '{var_name}': el umbral crítico ({crit_f} {unit}) "
                f"debe ser estrictamente mayor que el de advertencia ({warn_f} {unit})."
            )
        normalized[var_name] = {"warning": round(warn_f, 3), "critical": round(crit_f, 3)}

    return normalized


class LittleFSCircularBuffer:
    """
    Persistent disk-backed circular buffer emulating ESP32 `LittleFS` (`HU-08`, `CP-05`).
    Stores JSONL frames in `simulator/buffer/littlefs_ring.jsonl` with capacity >= 3,600 frames
    (60 minutes @ 1 Hz, exceeding the >= 30-minute / 1,800-frame minimum).
    """

    def __init__(self, file_path: str | Path, capacity: int = 3600) -> None:
        if capacity < 1800:
            raise ValueError("Buffer capacity must be >= 1800 frames (30 min @ 1 Hz).")
        self.file_path = Path(file_path)
        self.capacity = int(capacity)
        self._lock = threading.RLock()
        self._ring: deque[dict[str, Any]] = deque(maxlen=self.capacity)
        self._load_existing_from_disk()

    def _load_existing_from_disk(self) -> None:
        with self._lock:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.file_path.exists():
                self.file_path.write_text("", encoding="utf-8")
                return
            loaded: list[dict[str, Any]] = []
            try:
                with self.file_path.open("r", encoding="utf-8") as fh:
                    for line in fh:
                        stripped = line.strip()
                        if not stripped:
                            continue
                        try:
                            item = json.loads(stripped)
                            if isinstance(item, dict) and "timestamp" in item:
                                item["is_buffered"] = True
                                loaded.append(item)
                        except json.JSONDecodeError:
                            continue
            except OSError as exc:
                logger.warning("Could not read existing LittleFS buffer file: %s", exc)
                return

            loaded.sort(key=lambda f: (str(f.get("timestamp", "")), int(f.get("sequence_id", 0))))
            self._ring.clear()
            for frame in loaded[-self.capacity :]:
                self._ring.append(frame)
            if len(loaded) > self.capacity:
                self._rewrite_disk_unlocked()

    def _rewrite_disk_unlocked(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.file_path.with_suffix(".jsonl.tmp")
        with tmp_path.open("w", encoding="utf-8") as fh:
            for item in self._ring:
                fh.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")
        tmp_path.replace(self.file_path)

    def push(self, frame: dict[str, Any]) -> None:
        """Append one offline frame preserving original UTC timestamp and `is_buffered=True`."""
        record = deepcopy(frame)
        record["is_buffered"] = True
        with self._lock:
            will_overflow = len(self._ring) >= self.capacity
            self._ring.append(record)
            if will_overflow:
                self._rewrite_disk_unlocked()
            else:
                self.file_path.parent.mkdir(parents=True, exist_ok=True)
                with self.file_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")

    def push_many(self, frames: list[dict[str, Any]]) -> int:
        """Append multiple frames atomically in chronological order and sync disk once."""
        if not frames:
            return 0
        with self._lock:
            for frame in frames:
                rec = deepcopy(frame)
                rec["is_buffered"] = True
                self._ring.append(rec)
            # Ensure strict chronological order across buffered history
            ordered = sorted(
                self._ring,
                key=lambda f: (str(f.get("timestamp", "")), int(f.get("sequence_id", 0))),
            )
            self._ring.clear()
            for item in ordered[-self.capacity :]:
                self._ring.append(item)
            self._rewrite_disk_unlocked()
            return len(self._ring)

    def peek_chronological(self, max_items: int) -> list[dict[str, Any]]:
        """Read up to `max_items` oldest buffered frames without removing them yet."""
        with self._lock:
            if not self._ring or max_items <= 0:
                return []
            ordered = sorted(
                self._ring,
                key=lambda f: (str(f.get("timestamp", "")), int(f.get("sequence_id", 0))),
            )
            self._ring.clear()
            for item in ordered:
                self._ring.append(item)
            count = min(max_items, len(self._ring))
            return [deepcopy(self._ring[i]) for i in range(count)]

    def commit_pop(self, count: int) -> int:
        """Remove `count` oldest delivered frames and persist remaining queue to disk."""
        with self._lock:
            popped = 0
            while popped < count and self._ring:
                self._ring.popleft()
                popped += 1
            self._rewrite_disk_unlocked()
            return popped

    def clear(self) -> None:
        with self._lock:
            self._ring.clear()
            self._rewrite_disk_unlocked()

    def __len__(self) -> int:
        with self._lock:
            return len(self._ring)

    def snapshot_all(self) -> list[dict[str, Any]]:
        with self._lock:
            return [deepcopy(x) for x in self._ring]


class OptionalMqttBridge:
    """
    Lightweight non-blocking MQTT client (`paho-mqtt`) that publishes telemetry, batches,
    and status, and subscribes to `motors/{motor_id}/config/thresholds`.
    Silently degrades without errors when Mosquitto (`localhost:1883`) is not running.
    """

    def __init__(
        self,
        host: str,
        port: int,
        motor_id: str,
        enabled: bool = True,
        on_thresholds_callback: Any | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.motor_id = motor_id
        self.enabled = enabled and (mqtt is not None)
        self.on_thresholds_callback = on_thresholds_callback
        self.connected = False
        self._client: Any | None = None

        self.topic_telemetry = f"motors/{motor_id}/telemetry"
        self.topic_batch = f"motors/{motor_id}/telemetry/batch"
        self.topic_thresholds = f"motors/{motor_id}/config/thresholds"
        self.topic_status = f"motors/{motor_id}/status"

    def start(self) -> None:
        if not self.enabled or mqtt is None:
            return
        try:
            client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION2,
                client_id=f"sim-esp32-{self.motor_id}-{random.randint(1000, 9999)}",
            )
            client.will_set(
                self.topic_status,
                payload=json.dumps({"motor_id": self.motor_id, "status": "offline"}),
                qos=1,
                retain=True,
            )
            client.on_connect = self._on_connect
            client.on_disconnect = self._on_disconnect
            client.on_message = self._on_message
            client.reconnect_delay_set(min_delay=2, max_delay=15)
            client.connect_async(self.host, self.port, keepalive=15)
            client.loop_start()
            self._client = client
        except Exception as exc:  # pragma: no cover
            logger.debug("MQTT broker unavailable (%s:%s), operating in HTTP direct mode: %s", self.host, self.port, exc)
            self.connected = False

    def stop(self) -> None:
        if self._client is not None:
            try:
                if self.connected:
                    self._client.publish(
                        self.topic_status,
                        json.dumps({"motor_id": self.motor_id, "status": "offline"}),
                        qos=1,
                        retain=True,
                    )
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            finally:
                self.connected = False
                self._client = None

    def _on_connect(self, client: Any, _userdata: Any, _flags: Any, reason_code: Any, _props: Any = None) -> None:
        rc = getattr(reason_code, "value", reason_code)
        if rc == 0:
            self.connected = True
            client.publish(
                self.topic_status,
                json.dumps({"motor_id": self.motor_id, "status": "online"}),
                qos=1,
                retain=True,
            )
            client.subscribe(self.topic_thresholds, qos=1)
        else:
            self.connected = False

    def _on_disconnect(self, *_args: Any, **_kwargs: Any) -> None:
        self.connected = False

    def _on_message(self, _client: Any, _userdata: Any, msg: Any) -> None:
        if msg.topic == self.topic_thresholds and self.on_thresholds_callback is not None:
            try:
                payload = json.loads(msg.payload.decode("utf-8"))
                self.on_thresholds_callback(payload)
            except Exception as exc:
                logger.warning("Ignored invalid MQTT thresholds payload: %s", exc)

    def publish_json(self, topic: str, data: Any, retain: bool = False) -> bool:
        if not self.enabled or self._client is None or not self.connected:
            return False
        try:
            raw = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
            info = self._client.publish(topic, raw, qos=1, retain=retain)
            return bool(info.rc == 0)
        except Exception:
            return False


class MotorDigitalTwin:
    """
    Full-featured ESP32 Digital Twin for `motor-01`.
    Generates physically consistent 4-variable + triaxial signals across all 5 classes,
    computes autonomous local alerts (`< 1 s`) independent of Wi-Fi, buffers >= 30 min
    offline in `littlefs_ring.jsonl`, and synchronizes chronologically upon reconnect.
    """

    def __init__(
        self,
        motor_id: str | None = None,
        backend_url: str | None = None,
        mqtt_host: str | None = None,
        mqtt_port: int | None = None,
        mqtt_enabled: bool | None = None,
        publish_interval_sec: float | None = None,
        buffer_path: str | Path | None = None,
        buffer_capacity: int = 3600,
        rng_seed: int = 202608,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.motor_id = motor_id or os.getenv("MOTOR_ID", "motor-01")
        self.backend_url = (backend_url or os.getenv("BACKEND_URL", "http://localhost:8000")).rstrip("/")
        self.mqtt_host = mqtt_host or os.getenv("MQTT_HOST", "localhost")
        self.mqtt_port = int(mqtt_port if mqtt_port is not None else os.getenv("MQTT_PORT", "1883"))
        env_mqtt = os.getenv("MQTT_ENABLED", "true").strip().lower() not in ("0", "false", "no")
        self.mqtt_enabled = env_mqtt if mqtt_enabled is None else mqtt_enabled
        self.publish_interval_sec = float(
            publish_interval_sec
            if publish_interval_sec is not None
            else os.getenv("PUBLISH_INTERVAL_SEC", "1.0")
        )
        self.threshold_sync_interval_sec = 2.0

        default_buf = Path(__file__).resolve().parent / "buffer" / "littlefs_ring.jsonl"
        self.buffer = LittleFSCircularBuffer(
            file_path=buffer_path if buffer_path is not None else default_buf,
            capacity=buffer_capacity,
        )

        self._rng = random.Random(rng_seed)
        self._phase = 0.0
        self._thermal_state_c = 45.0

        # Node operational flags
        self.running: bool = False
        self.node_powered: bool = True
        self.wifi_connected: bool = True
        self.operating_mode: str = "normal"
        self.sequence_id: int = 0

        # Counters & observability
        self.batches_flushed: int = 0
        self.frames_flushed_total: int = 0
        self.corrupt_frames_injected: int = 0
        self._last_emitted_dt: datetime | None = None

        # Thresholds & autonomous local alert state
        self.active_thresholds: dict[str, dict[str, float]] = deepcopy(DEFAULT_THRESHOLDS)
        self.thresholds_version: int = 1

        self._external_http_client = http_client is not None
        self._http: httpx.AsyncClient | None = http_client
        self._flush_lock = asyncio.Lock()
        self._telemetry_task: asyncio.Task[None] | None = None
        self._threshold_sync_task: asyncio.Task[None] | None = None

        self.mqtt_bridge = OptionalMqttBridge(
            host=self.mqtt_host,
            port=self.mqtt_port,
            motor_id=self.motor_id,
            enabled=self.mqtt_enabled,
            on_thresholds_callback=self._apply_thresholds_from_remote_safe,
        )

        # Initialize an initial local snapshot right away so GET /status is always populated
        initial_sensors = self._synthesize_sensors("normal")
        self.local_status: dict[str, Any] = self.evaluate_local_alerts(initial_sensors)
        self.last_telemetry: dict[str, Any] = self._build_frame_dict(
            sensors=initial_sensors,
            local_status=self.local_status,
            timestamp_iso=format_utc_iso(),
            is_buffered=False,
            increment_seq=True,
        )

    # -------------------------------------------------------------------------
    # Lifecycle management
    # -------------------------------------------------------------------------
    async def start(self, spawn_background_loops: bool = False) -> None:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=httpx.Timeout(2.5, connect=1.0))
        if spawn_background_loops:
            self.mqtt_bridge.start()
        self.running = True
        if spawn_background_loops:
            await self.set_auto_publish(True)

    async def set_auto_publish(self, enabled: bool) -> dict[str, Any]:
        """Enable or disable background telemetry auto-publishing on explicit test/demo demand."""
        if enabled:
            if not self.mqtt_bridge.connected and self.mqtt_enabled:
                self.mqtt_bridge.start()
            if self._telemetry_task is None or self._telemetry_task.done():
                self._telemetry_task = asyncio.create_task(self._telemetry_loop(), name="sim-telemetry-loop")
            if self._threshold_sync_task is None or self._threshold_sync_task.done():
                self._threshold_sync_task = asyncio.create_task(
                    self._threshold_sync_loop(), name="sim-threshold-sync-loop"
                )
        else:
            for task in (self._telemetry_task, self._threshold_sync_task):
                if task is not None and not task.done():
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
            self._telemetry_task = None
            self._threshold_sync_task = None
        return self.get_status()

    @property
    def auto_publish_active(self) -> bool:
        return self._telemetry_task is not None and not self._telemetry_task.done()

    async def stop(self) -> None:
        self.running = False
        for task in (self._telemetry_task, self._threshold_sync_task):
            if task is not None and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._telemetry_task = None
        self._threshold_sync_task = None
        self.mqtt_bridge.stop()
        if self._http is not None and not self._external_http_client:
            await self._http.aclose()
            self._http = None

    def _get_http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=httpx.Timeout(2.5, connect=1.0))
            self._external_http_client = False
        return self._http

    # -------------------------------------------------------------------------
    # Multivariable electromechanical signal synthesis (`contracts/schemas.md` §3.1)
    # -------------------------------------------------------------------------
    def _next_unique_timestamp(self, base_dt: datetime | None = None) -> datetime:
        candidate = base_dt if base_dt is not None else datetime.now(timezone.utc)
        if candidate.tzinfo is None:
            candidate = candidate.replace(tzinfo=timezone.utc)
        if self._last_emitted_dt is not None and candidate <= self._last_emitted_dt:
            candidate = self._last_emitted_dt + timedelta(milliseconds=10)
        self._last_emitted_dt = candidate
        return candidate

    def _synthesize_sensors(self, mode: str, rng: random.Random | None = None) -> dict[str, float]:
        r = rng if rng is not None else self._rng
        self._phase = (self._phase + 0.37) % (2.0 * math.pi)
        wave = math.sin(self._phase)

        if mode == "normal":
            # Temp 38-52 °C, Vib RMS 0.8-2.2 mm/s (0.08-0.25 g), CF 1.4-1.8, Kurt 2.7-3.3, I 2.0-3.8 A, 1720-1780 RPM
            target_temp = 45.0 + 1.4 * wave + r.gauss(0.0, 0.45)
            temp_c = min(max(target_temp, 38.5), 51.5)
            vib_mms = min(max(1.45 + 0.18 * wave + r.gauss(0.0, 0.09), 0.85), 2.15)
            vib_g = min(max(vib_mms * 0.11 + r.gauss(0.0, 0.006), 0.085), 0.245)
            crest = min(max(1.62 + r.gauss(0.0, 0.06), 1.42), 1.78)
            kurtosis = min(max(2.98 + r.gauss(0.0, 0.08), 2.72), 3.28)
            wx, wy, wz = 0.62, 0.68, 0.39  # Balanced radial/axial
            current_a = min(max(2.84 + 0.12 * wave + r.gauss(0.0, 0.08), 2.05), 3.75)
            rpm = min(max(1750.0 - 4.0 * wave + r.gauss(0.0, 3.5), 1722.0), 1778.0)

        elif mode == "desbalance":
            # Vib RMS 4.8-9.5 mm/s (0.55-1.25 g) radial X/Y dominant, CF 1.5-2.2, Kurt 2.5-3.4, T 44-58 °C, I 3.0-4.6 A, 1680-1750 RPM
            temp_c = min(max(51.2 + 1.5 * wave + r.gauss(0.0, 0.6), 44.5), 57.5)
            vib_mms = min(max(7.45 + 0.55 * wave + r.gauss(0.0, 0.22), 4.95), 9.35)
            vib_g = min(max(vib_mms * 0.122 + r.gauss(0.0, 0.015), 0.56), 1.23)
            crest = min(max(1.82 + r.gauss(0.0, 0.09), 1.52), 2.18)
            kurtosis = min(max(2.92 + r.gauss(0.0, 0.11), 2.55), 3.35)
            wx, wy, wz = 0.72, 0.67, 0.18  # Strong radial X/Y 1x RPM unbalance
            current_a = min(max(3.78 + 0.15 * wave + r.gauss(0.0, 0.10), 3.05), 4.55)
            rpm = min(max(1715.0 + 6.0 * wave + r.gauss(0.0, 4.5), 1682.0), 1748.0)

        elif mode == "sobrecalentamiento":
            # Temp 68-84 °C, Vib RMS 1.5-3.6 mm/s (0.15-0.40 g), I 3.2-5.2 A, 1660-1745 RPM
            temp_c = min(max(77.2 + 1.8 * wave + r.gauss(0.0, 0.7), 68.5), 83.6)
            vib_mms = min(max(2.45 + 0.22 * wave + r.gauss(0.0, 0.12), 1.55), 3.52)
            vib_g = min(max(vib_mms * 0.11 + r.gauss(0.0, 0.01), 0.16), 0.39)
            crest = min(max(1.72 + r.gauss(0.0, 0.07), 1.50), 2.05)
            kurtosis = min(max(3.04 + r.gauss(0.0, 0.09), 2.80), 3.35)
            wx, wy, wz = 0.60, 0.63, 0.49
            current_a = min(max(4.18 + 0.18 * wave + r.gauss(0.0, 0.12), 3.25), 5.15)
            rpm = min(max(1704.0 + 5.0 * wave + r.gauss(0.0, 4.5), 1662.0), 1742.0)

        elif mode == "sobrecarga":
            # Current 6.2-9.6 A + speed slip 1380-1610 RPM, Temp 56-72 °C, Vib RMS 2.8-5.2 mm/s (0.30-0.60 g)
            current_a = min(max(8.25 + 0.35 * wave + r.gauss(0.0, 0.18), 6.30), 9.50)
            rpm = min(max(1485.0 - 25.0 * wave + r.gauss(0.0, 9.0), 1385.0), 1605.0)
            temp_c = min(max(64.2 + 1.8 * wave + r.gauss(0.0, 0.7), 56.5), 71.5)
            vib_mms = min(max(3.95 + 0.30 * wave + r.gauss(0.0, 0.15), 2.85), 5.15)
            vib_g = min(max(vib_mms * 0.112 + r.gauss(0.0, 0.012), 0.31), 0.59)
            crest = min(max(1.88 + r.gauss(0.0, 0.08), 1.62), 2.25)
            kurtosis = min(max(3.12 + r.gauss(0.0, 0.10), 2.82), 3.48)
            wx, wy, wz = 0.58, 0.61, 0.54

        elif mode == "desgaste_rodamiento":
            # Vib RMS 3.8-8.2 mm/s (0.45-1.15 g), Peak 1.8-3.6 g, CF 2.8-4.8, Kurt 4.5-9.0, Z/axial elevated,
            # Temp 52-67 °C, Current 3.1-4.8 A, 1670-1740 RPM
            temp_c = min(max(59.6 + 1.6 * wave + r.gauss(0.0, 0.65), 52.5), 66.5)
            vib_mms = min(max(6.35 + 0.45 * wave + r.gauss(0.0, 0.22), 3.90), 8.10)
            vib_g = min(max(vib_mms * 0.128 + r.gauss(0.0, 0.018), 0.48), 1.12)
            crest = min(max(3.58 + 0.22 * wave + r.gauss(0.0, 0.16), 2.85), 4.70)
            peak_raw = min(max(vib_g * crest, 1.82), 3.55)
            crest = min(max(peak_raw / max(vib_g, 0.05), 2.80), 4.80)
            kurtosis = min(max(6.45 + 0.45 * wave + r.gauss(0.0, 0.32), 4.60), 8.85)
            wx, wy, wz = 0.46, 0.48, 0.75  # Elevated axial Z impulses
            current_a = min(max(3.92 + 0.14 * wave + r.gauss(0.0, 0.10), 3.15), 4.75)
            rpm = min(max(1706.0 + 4.5 * wave + r.gauss(0.0, 4.0), 1672.0), 1738.0)

        else:  # pragma: no cover
            raise ValueError(f"Modo de operación desconocido: {mode}")

        # Normalize triaxial vector components so sqrt(vx^2 + vy^2 + vz^2) == vib_g
        jx = max(0.05, wx + r.gauss(0.0, 0.02))
        jy = max(0.05, wy + r.gauss(0.0, 0.02))
        jz = max(0.05, wz + r.gauss(0.0, 0.02))
        norm = math.sqrt(jx * jx + jy * jy + jz * jz)
        vib_x_g = round(vib_g * (jx / norm), 3)
        vib_y_g = round(vib_g * (jy / norm), 3)
        vib_z_g = round(vib_g * (jz / norm), 3)
        vib_g_rounded = round(math.sqrt(vib_x_g**2 + vib_y_g**2 + vib_z_g**2), 3)

        peak_g = round(vib_g_rounded * crest, 3)
        if mode == "desgaste_rodamiento":
            peak_g = round(min(max(peak_g, 1.82), 3.58), 3)
            crest = round(min(max(peak_g / max(vib_g_rounded, 0.05), 2.80), 4.80), 2)
        else:
            crest = round(crest, 2)

        return {
            "temperature_c": round(temp_c, 2),
            "vibration_mms": round(vib_mms, 2),
            "vibration_g": vib_g_rounded,
            "vibration_peak_g": peak_g,
            "vibration_crest_factor": crest,
            "vibration_kurtosis": round(kurtosis, 2),
            "vib_x_g": vib_x_g,
            "vib_y_g": vib_y_g,
            "vib_z_g": vib_z_g,
            "current_a": round(current_a, 2),
            "rpm": round(rpm, 1),
        }

    # -------------------------------------------------------------------------
    # Autonomous Local Alert State Machine (`HU-02`, `CP-03` — 100% Wi-Fi independent)
    # -------------------------------------------------------------------------
    def evaluate_local_alerts(self, sensors: dict[str, float]) -> dict[str, Any]:
        """
        Evaluate active thresholds locally without any network dependency (`< 1 ms`).
        Works identically whether `wifi_connected` is True or False (`CP-03`).
        """
        severity_rank = 0  # 0: normal, 1: warning, 2: critical

        for var_name in ("temperature_c", "vibration_mms", "current_a", "rpm"):
            val = float(sensors.get(var_name, 0.0))
            limits = self.active_thresholds[var_name]
            if val >= limits["critical"]:
                severity_rank = max(severity_rank, 2)
            elif val >= limits["warning"]:
                severity_rank = max(severity_rank, 1)

        # Complementary under-speed stall check under load (`contracts/schemas.md` §3.2 note)
        if float(sensors.get("current_a", 0.0)) > 1.0 and 50.0 < float(sensors.get("rpm", 0.0)) < 1450.0:
            severity_rank = max(severity_rank, 1)

        if severity_rank >= 2:
            alert_level = "critical"
            led_color = "rojo"
            buzzer_active = True
            relay_cutoff = True
        elif severity_rank == 1:
            alert_level = "warning"
            led_color = "amarillo"
            buzzer_active = False
            relay_cutoff = False
        else:
            alert_level = "normal"
            led_color = "verde"
            buzzer_active = False
            relay_cutoff = False

        rssi = -56 + self._rng.randint(-4, 4) if self.wifi_connected else -100
        return {
            "alert_level": alert_level,
            "led_color": led_color,
            "buzzer_active": buzzer_active,
            "relay_cutoff": relay_cutoff,
            "wifi_rssi_dbm": rssi,
            "thresholds_version": self.thresholds_version,
        }

    def _build_frame_dict(
        self,
        sensors: dict[str, float],
        local_status: dict[str, Any],
        timestamp_iso: str,
        is_buffered: bool,
        operating_mode: str | None = None,
        increment_seq: bool = True,
    ) -> dict[str, Any]:
        if increment_seq:
            self.sequence_id += 1
        return {
            "schema_version": SCHEMA_VERSION,
            "sequence_id": self.sequence_id,
            "motor_id": self.motor_id,
            "timestamp": timestamp_iso,
            "is_buffered": is_buffered,
            "operating_mode": operating_mode or self.operating_mode,
            "sensors": deepcopy(sensors),
            "local_status": deepcopy(local_status),
        }

    # -------------------------------------------------------------------------
    # Telemetry tick, offline buffering, and chronological batch resync (`CP-05`)
    # -------------------------------------------------------------------------
    async def step_once(self) -> dict[str, Any] | None:
        """
        Execute one deterministic node cycle:
        - If `node_powered == False`: emit nothing (`CP-07` > 5 s disconnect test).
        - Sample sensors + compute autonomous `local_status` immediately (`CP-03`).
        - If `wifi_connected == False`: persist frame to `littlefs_ring.jsonl` (`is_buffered=True`).
        - If `wifi_connected == True`: flush any buffered frames chronologically first, then publish live frame.
        """
        if not self.node_powered:
            return None

        sensors = self._synthesize_sensors(self.operating_mode)
        self.local_status = self.evaluate_local_alerts(sensors)
        ts_iso = format_utc_iso(self._next_unique_timestamp())

        if not self.wifi_connected:
            frame = self._build_frame_dict(
                sensors=sensors,
                local_status=self.local_status,
                timestamp_iso=ts_iso,
                is_buffered=True,
                increment_seq=True,
            )
            self.last_telemetry = frame
            self.buffer.push(frame)
            return frame

        # Wi-Fi is connected: drain any pending offline history in strict chronological order BEFORE live frame
        if len(self.buffer) > 0:
            flushed_ok = await self.flush_offline_buffer()
            if not flushed_ok and len(self.buffer) > 0:
                # Backend unreachable right now: buffer current frame too so chronological order is preserved
                frame = self._build_frame_dict(
                    sensors=sensors,
                    local_status=self.local_status,
                    timestamp_iso=ts_iso,
                    is_buffered=True,
                    increment_seq=True,
                )
                self.last_telemetry = frame
                self.buffer.push(frame)
                return frame

        live_frame = self._build_frame_dict(
            sensors=sensors,
            local_status=self.local_status,
            timestamp_iso=ts_iso,
            is_buffered=False,
            increment_seq=True,
        )
        self.last_telemetry = live_frame
        await self._send_live_frame(live_frame)
        return live_frame

    async def _send_live_frame(self, frame: dict[str, Any]) -> bool:
        """Publish live frame to MQTT (if broker is up) AND HTTP POST `/api/v1/telemetry`."""
        mqtt_ok = self.mqtt_bridge.publish_json(self.mqtt_bridge.topic_telemetry, frame, retain=False)
        http_ok = False
        try:
            resp = await self._get_http().post(
                f"{self.backend_url}/api/v1/telemetry",
                json=frame,
            )
            http_ok = 200 <= resp.status_code < 300
        except httpx.HTTPError as exc:
            logger.debug("Backend HTTP telemetry unreachable (%s)", exc)

        return http_ok or mqtt_ok

    async def flush_offline_buffer(self, chunk_size: int = 250) -> bool:
        """
        Flush buffered frames in strict ascending chronological order via
        `POST /api/v1/telemetry/batch` (and MQTT `motors/{motor_id}/telemetry/batch`).
        """
        if not self.wifi_connected or not self.node_powered:
            return False

        async with self._flush_lock:
            while len(self.buffer) > 0:
                batch = self.buffer.peek_chronological(chunk_size)
                if not batch:
                    break

                payload = {
                    "motor_id": self.motor_id,
                    "frames": batch,
                }

                http_ok = False
                try:
                    resp = await self._get_http().post(
                        f"{self.backend_url}/api/v1/telemetry/batch",
                        json=payload,
                        timeout=10.0,
                    )
                    http_ok = 200 <= resp.status_code < 300
                except httpx.HTTPError as exc:
                    logger.debug("Batch resync waiting for backend (%s)", exc)

                mqtt_ok = self.mqtt_bridge.publish_json(self.mqtt_bridge.topic_batch, payload, retain=False)

                if not (http_ok or mqtt_ok):
                    return False

                popped = self.buffer.commit_pop(len(batch))
                self.batches_flushed += 1
                self.frames_flushed_total += popped

            return len(self.buffer) == 0

    # -------------------------------------------------------------------------
    # Control actions exposed by REST API (`contracts/schemas.md` §5.4)
    # -------------------------------------------------------------------------
    def set_operating_mode(self, mode: str) -> dict[str, Any]:
        cleaned = mode.strip().lower()
        if cleaned not in VALID_OPERATING_MODES:
            raise ValueError(
                f"Modo '{mode}' inválido. Modos soportados: {', '.join(VALID_OPERATING_MODES)}."
            )
        self.operating_mode = cleaned
        # Immediately compute fresh sensor sample + local alert state (< 1 ms, independent of Wi-Fi!)
        if self.node_powered:
            sensors = self._synthesize_sensors(self.operating_mode)
            self.local_status = self.evaluate_local_alerts(sensors)
            ts_iso = format_utc_iso(self._next_unique_timestamp())
            preview = self._build_frame_dict(
                sensors=sensors,
                local_status=self.local_status,
                timestamp_iso=ts_iso,
                is_buffered=not self.wifi_connected,
                increment_seq=True,
            )
            self.last_telemetry = preview
            if not self.wifi_connected:
                self.buffer.push(preview)
        return self.get_status()

    async def change_mode(self, mode: str, emit_online: bool = True) -> dict[str, Any]:
        """Switch operating mode, update local alerts immediately, and publish if online."""
        status = self.set_operating_mode(mode)
        if emit_online and self.node_powered and self.wifi_connected and self.last_telemetry:
            if len(self.buffer) > 0:
                await self.flush_offline_buffer()
            await self._send_live_frame(self.last_telemetry)
        return status

    async def set_wifi_connected(self, connected: bool) -> dict[str, Any]:
        was_connected = self.wifi_connected
        self.wifi_connected = bool(connected)
        # Re-evaluate local status so RSSI reflects connection change while keeping alert autonomy
        if self.last_telemetry and "sensors" in self.last_telemetry:
            self.local_status = self.evaluate_local_alerts(self.last_telemetry["sensors"])

        flushed_now = 0
        if self.wifi_connected and (not was_connected or len(self.buffer) > 0) and self.node_powered:
            before = len(self.buffer)
            await self.flush_offline_buffer()
            flushed_now = max(0, before - len(self.buffer))

        status = self.get_status()
        status["flushed_on_reconnect"] = flushed_now
        return status

    def set_node_powered(self, powered: bool) -> dict[str, Any]:
        self.node_powered = bool(powered)
        if not self.node_powered:
            self.mqtt_bridge.publish_json(
                self.mqtt_bridge.topic_status,
                {"motor_id": self.motor_id, "status": "offline"},
                retain=True,
            )
        else:
            self.mqtt_bridge.publish_json(
                self.mqtt_bridge.topic_status,
                {"motor_id": self.motor_id, "status": "online"},
                retain=True,
            )
        return self.get_status()

    def apply_thresholds(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Validate and apply new thresholds in `< 1 s` without reboot (`HU-05`, `CP-09`).
        Supports both `{"version": 2, "thresholds": {...}}` and direct `{var: {warning, critical}}`.
        """
        if not isinstance(payload, dict):
            raise ThresholdValidationError("Cuerpo JSON inválido para actualización de umbrales.")

        raw_thresholds = payload.get("thresholds") if isinstance(payload.get("thresholds"), dict) else payload
        validated = validate_thresholds_dict(raw_thresholds)

        incoming_version = payload.get("version")
        if isinstance(incoming_version, int) and incoming_version > 0:
            self.thresholds_version = incoming_version
        elif validated != self.active_thresholds:
            self.thresholds_version += 1

        self.active_thresholds = validated

        # Re-evaluate local physical alert state immediately against latest sensor readings
        if self.last_telemetry and isinstance(self.last_telemetry.get("sensors"), dict):
            self.local_status = self.evaluate_local_alerts(self.last_telemetry["sensors"])
            self.last_telemetry["local_status"] = deepcopy(self.local_status)

        return self.get_status()

    def _apply_thresholds_from_remote_safe(self, payload: dict[str, Any]) -> None:
        try:
            self.apply_thresholds(payload)
        except ThresholdValidationError as exc:
            logger.warning("Rejected invalid remote thresholds: %s", exc)

    async def inject_corrupt_frames(self, count: int = 10) -> dict[str, Any]:
        """
        Send `count` malformed / NaN / Infinity / incomplete frames to Backend (`CP-04`)
        and verify simulator remains completely stable.
        """
        if count < 1 or count > 500:
            raise ValueError("El parámetro 'count' debe estar entre 1 y 500.")

        now_iso = format_utc_iso()
        templates: list[str] = [
            # 1. Raw NaN token (invalid strict JSON / numeric check)
            f'{{"schema_version":"1.0","motor_id":"{self.motor_id}","timestamp":"{now_iso}","sensors":{{"temperature_c":NaN,"vibration_mms":1.4,"current_a":2.8,"rpm":1750.0}}}}',
            # 2. Raw Infinity token
            f'{{"schema_version":"1.0","motor_id":"{self.motor_id}","timestamp":"{now_iso}","sensors":{{"temperature_c":45.0,"vibration_mms":Infinity,"current_a":2.8,"rpm":1750.0}}}}',
            # 3. Truncated / broken JSON syntax
            f'{{"schema_version":"1.0","motor_id":"{self.motor_id}","sensors":{{"temperature_c":45.2',
            # 4. Missing required `sensors` object completely
            json.dumps({"schema_version": "1.0", "motor_id": self.motor_id, "timestamp": now_iso}),
            # 5. Missing `current_a` and `rpm` required sensor keys
            json.dumps({
                "schema_version": "1.0",
                "motor_id": self.motor_id,
                "timestamp": now_iso,
                "sensors": {"temperature_c": 46.1, "vibration_mms": 1.5},
            }),
            # 6. Null values in required numeric fields
            json.dumps({
                "schema_version": "1.0",
                "motor_id": self.motor_id,
                "timestamp": now_iso,
                "sensors": {"temperature_c": None, "vibration_mms": None, "current_a": 2.8, "rpm": 1750.0},
            }),
            # 7. Extreme out-of-bounds physical values (temp > 150, negative RPM)
            json.dumps({
                "schema_version": "1.0",
                "motor_id": self.motor_id,
                "timestamp": now_iso,
                "sensors": {"temperature_c": 999.9, "vibration_mms": -15.0, "current_a": 250.0, "rpm": -1800.0},
            }),
            # 8. Empty motor_id
            json.dumps({
                "schema_version": "1.0",
                "motor_id": "",
                "timestamp": now_iso,
                "sensors": {"temperature_c": 45.0, "vibration_mms": 1.4, "current_a": 2.8, "rpm": 1750.0},
            }),
            # 9. Invalid non-ISO timestamp
            json.dumps({
                "schema_version": "1.0",
                "motor_id": self.motor_id,
                "timestamp": "fecha-invalida-99/99/9999",
                "sensors": {"temperature_c": 45.0, "vibration_mms": 1.4, "current_a": 2.8, "rpm": 1750.0},
            }),
            # 10. Non-numeric string types in sensor readings
            json.dumps({
                "schema_version": "1.0",
                "motor_id": self.motor_id,
                "timestamp": now_iso,
                "sensors": {"temperature_c": "caliente", "vibration_mms": "alta", "current_a": "dos", "rpm": "mil"},
            }),
        ]

        rejected_4xx = 0
        other_responses = 0
        unreachable = 0

        for idx in range(count):
            raw_body = templates[idx % len(templates)]
            self.mqtt_bridge.publish_json(self.mqtt_bridge.topic_telemetry, raw_body, retain=False)
            try:
                resp = await self._get_http().post(
                    f"{self.backend_url}/api/v1/telemetry",
                    content=raw_body.encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                )
                if 400 <= resp.status_code < 500:
                    rejected_4xx += 1
                else:
                    other_responses += 1
            except httpx.HTTPError:
                unreachable += 1

        self.corrupt_frames_injected += count
        return {
            "status": "ok",
            "motor_id": self.motor_id,
            "injected_count": count,
            "backend_rejected_4xx": rejected_4xx,
            "other_http_responses": other_responses,
            "backend_unreachable": unreachable,
            "corrupt_frames_injected_total": self.corrupt_frames_injected,
        }

    async def simulate_offline_burst(
        self,
        duration_minutes: float = 32.0,
        sample_every_sec: float = 1.0,
        mode: str | None = None,
        auto_flush: bool | None = None,
    ) -> dict[str, Any]:
        """
        Deterministically generate `>= 30 min` (`1,920+` chronological frames for 32 min @ 1 Hz)
        into `simulator/buffer/littlefs_ring.jsonl` with original UTC ISO timestamps (`is_buffered=True`),
        and optionally flush them in strict chronological order to Backend (`CP-05`).
        """
        if duration_minutes <= 0 or duration_minutes > 60:
            raise ValueError("'duration_minutes' debe estar entre 0.1 y 60 minutos.")
        if sample_every_sec <= 0 or sample_every_sec > 60:
            raise ValueError("'sample_every_sec' debe estar entre 0.1 y 60 segundos.")

        burst_mode = (mode or self.operating_mode).strip().lower()
        if burst_mode not in VALID_OPERATING_MODES:
            raise ValueError(
                f"Modo '{burst_mode}' inválido. Modos soportados: {', '.join(VALID_OPERATING_MODES)}."
            )

        total_frames = max(1, int(round((duration_minutes * 60.0) / sample_every_sec)))
        if total_frames > self.buffer.capacity:
            total_frames = self.buffer.capacity

        # Anchor window just before now() while avoiding collision with any prior burst/live frame
        now_utc = datetime.now(timezone.utc)
        span = timedelta(seconds=(total_frames - 1) * sample_every_sec)
        start_dt = (now_utc - span).replace(microsecond=250_000)
        if self._last_emitted_dt is not None and start_dt <= self._last_emitted_dt:
            # Shift microsecond tag deterministically so `(motor_id, timestamp)` is unique per burst
            us_offset = ((self.sequence_id % 700) + 101) * 1000
            start_dt = start_dt.replace(microsecond=min(us_offset, 998_000))

        burst_rng = random.Random(42000 + self.sequence_id)
        generated: list[dict[str, Any]] = []

        for i in range(total_frames):
            frame_dt = start_dt + timedelta(seconds=i * sample_every_sec)
            ts_iso = format_utc_iso(frame_dt)
            sensors = self._synthesize_sensors(burst_mode, rng=burst_rng)
            local_st = self.evaluate_local_alerts(sensors)
            local_st["wifi_rssi_dbm"] = -100  # Captured during Wi-Fi outage
            frame = self._build_frame_dict(
                sensors=sensors,
                local_status=local_st,
                timestamp_iso=ts_iso,
                is_buffered=True,
                operating_mode=burst_mode,
                increment_seq=True,
            )
            generated.append(frame)

        if generated:
            self.last_telemetry = generated[-1]
            self.local_status = deepcopy(generated[-1]["local_status"])
            if self._last_emitted_dt is None or parse_utc_iso(generated[-1]["timestamp"]) > self._last_emitted_dt:
                self._last_emitted_dt = parse_utc_iso(generated[-1]["timestamp"])

        # Persist all generated frames to LittleFS JSONL ring file first
        buffered_after_write = self.buffer.push_many(generated)
        disk_exists = self.buffer.file_path.exists() and self.buffer.file_path.stat().st_size > 0

        # Decide whether to flush right now or hold offline until `/control/wifi {"connected": true}`
        should_flush = self.wifi_connected if auto_flush is None else bool(auto_flush)
        flushed_frames = 0
        batches_before = self.batches_flushed

        if should_flush:
            self.wifi_connected = True
            self.node_powered = True
            before_flush = len(self.buffer)
            await self.flush_offline_buffer()
            flushed_frames = max(0, before_flush - len(self.buffer))
        else:
            if auto_flush is False:
                self.wifi_connected = False

        return {
            "status": "ok",
            "motor_id": self.motor_id,
            "mode": burst_mode,
            "duration_minutes": duration_minutes,
            "sample_every_sec": sample_every_sec,
            "generated_frames": len(generated),
            "persisted_to_littlefs": disk_exists,
            "buffered_after_generation": buffered_after_write,
            "auto_flush_executed": should_flush,
            "flushed_frames": flushed_frames,
            "batches_sent": self.batches_flushed - batches_before,
            "buffered_frames_count": len(self.buffer),
            "first_timestamp": generated[0]["timestamp"] if generated else None,
            "last_timestamp": generated[-1]["timestamp"] if generated else None,
        }

    # -------------------------------------------------------------------------
    # Background loops (1.0 s telemetry + 2.0 s threshold sync fallback)
    # -------------------------------------------------------------------------
    async def _telemetry_loop(self) -> None:
        while self.running:
            loop_start = asyncio.get_running_loop().time()
            try:
                await self.step_once()
            except Exception as exc:  # pragma: no cover
                logger.warning("Telemetry step error: %s", exc)
            elapsed = asyncio.get_running_loop().time() - loop_start
            await asyncio.sleep(max(0.05, self.publish_interval_sec - elapsed))

    async def sync_thresholds_from_backend_once(self) -> bool:
        """Poll `GET {BACKEND_URL}/api/v1/thresholds` so changes apply in `< 5 s` (`CP-09`)."""
        if not self.node_powered or not self.wifi_connected:
            return False
        try:
            resp = await self._get_http().get(
                f"{self.backend_url}/api/v1/thresholds",
                params={"motor_id": self.motor_id},
            )
            if resp.status_code == 200:
                data = resp.json()
                self.apply_thresholds(data)
                return True
        except (httpx.HTTPError, ValueError, ThresholdValidationError):
            pass
        return False

    async def _threshold_sync_loop(self) -> None:
        while self.running:
            await asyncio.sleep(self.threshold_sync_interval_sec)
            await self.sync_thresholds_from_backend_once()

    # -------------------------------------------------------------------------
    # Canonical status payload (`contracts/schemas.md` §5.4)
    # -------------------------------------------------------------------------
    def get_status(self) -> dict[str, Any]:
        return {
            "motor_id": self.motor_id,
            "running": self.running,
            "auto_publish_active": self.auto_publish_active,
            "node_powered": self.node_powered,
            "wifi_connected": self.wifi_connected,
            "mqtt_connected": self.mqtt_bridge.connected,
            "operating_mode": self.operating_mode,
            "supported_modes": list(VALID_OPERATING_MODES),
            "publish_interval_sec": self.publish_interval_sec,
            "sequence_id": self.sequence_id,
            "buffered_frames_count": len(self.buffer),
            "buffer_capacity_frames": self.buffer.capacity,
            "batches_flushed": self.batches_flushed,
            "frames_flushed_total": self.frames_flushed_total,
            "corrupt_frames_injected": self.corrupt_frames_injected,
            "last_telemetry": deepcopy(self.last_telemetry),
            "local_status": {
                "alert_level": self.local_status["alert_level"],
                "led_color": self.local_status["led_color"],
                "buzzer_active": self.local_status["buzzer_active"],
                "relay_cutoff": self.local_status["relay_cutoff"],
                "wifi_rssi_dbm": self.local_status.get("wifi_rssi_dbm", -58),
                "thresholds_version": self.thresholds_version,
            },
            "active_thresholds": deepcopy(self.active_thresholds),
        }

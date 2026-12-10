"""Persistent Mosquitto MQTT subscriber/publisher for `motores/+/#` (DS18B20, ADXL345, HALL) and legacy topics."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import socket
from typing import Any, Callable, Coroutine
import uuid

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from app.config import Settings
from app.schemas import (
    MqttRpmPayload,
    MqttTemperaturaPayload,
    MqttVibracionBlockPayload,
    MqttVibracionSamplePayload,
    TelemetryBatchRequest,
    TelemetryFrame,
    format_utc_now,
)

logger = logging.getLogger("backend.mqtt")

SUBSCRIBED_TOPICS: tuple[str, ...] = (
    "motores/+/#",
    "motors/+/telemetry",
    "motors/+/telemetry/batch",
    "motors/+/status",
)


class MQTTTelemetryBridge:
    """
    Persistent Mosquitto MQTT bridge subscribing to `motores/+/#`
    (`temperatura`, `vibracion`, `vibracion/bloque`, `rpm`) with automatic exponential backoff reconnect.
    """

    def __init__(
        self,
        settings: Settings,
        on_telemetry: Callable[[TelemetryFrame], Coroutine[Any, Any, Any]],
        on_batch: Callable[[TelemetryBatchRequest], Coroutine[Any, Any, Any]],
        on_corrupt_frame: Callable[[str], None],
        *,
        on_sensor_temperatura: Callable[
            [str, str, MqttTemperaturaPayload, bytes], Coroutine[Any, Any, Any]
        ]
        | None = None,
        on_sensor_vibracion: Callable[
            [str, str, MqttVibracionSamplePayload, bytes], Coroutine[Any, Any, Any]
        ]
        | None = None,
        on_sensor_vibracion_bloque: Callable[
            [str, str, MqttVibracionBlockPayload, bytes], Coroutine[Any, Any, Any]
        ]
        | None = None,
        on_sensor_rpm: Callable[
            [str, str, MqttRpmPayload, bytes], Coroutine[Any, Any, Any]
        ]
        | None = None,
    ) -> None:
        self.settings = settings
        self._on_telemetry = on_telemetry
        self._on_batch = on_batch
        self._on_corrupt_frame = on_corrupt_frame
        self._on_sensor_temperatura = on_sensor_temperatura
        self._on_sensor_vibracion = on_sensor_vibracion
        self._on_sensor_vibracion_bloque = on_sensor_vibracion_bloque
        self._on_sensor_rpm = on_sensor_rpm

        self._loop: asyncio.AbstractEventLoop | None = None
        self._client: mqtt.Client | None = None
        self.connected: bool = False
        self.connection_state: str = (
            "connecting" if settings.mqtt_enabled else "disabled"
        )
        self.connected_since_iso: str | None = None
        self.last_disconnect_reason: str | None = None
        self.reconnect_count: int = 0
        self.last_message_timestamp: str | None = None
        self.last_topic: str | None = None
        self.messages_received_total: int = 0
        self.invalid_json_count: int = 0
        self.topic_counts: dict[str, int] = {
            "motores/motor_01/temperatura": 0,
            "motores/motor_01/vibracion": 0,
            "motores/motor_01/vibracion/bloque": 0,
            "motores/motor_01/rpm": 0,
        }

    def _broker_tcp_reachable(self) -> bool:
        try:
            with socket.create_connection(
                (self.settings.mqtt_host, self.settings.mqtt_port),
                timeout=0.35,
            ):
                return True
        except OSError:
            return False

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        if not self.settings.mqtt_enabled:
            self.connection_state = "disabled"
            logger.info("MQTT disabled via MQTT_ENABLED=false; running in HTTP-only mode.")
            return

        client_id = f"iot-scada-backend-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        try:
            client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION2,
                client_id=client_id,
                clean_session=True,
            )
        except AttributeError:
            client = mqtt.Client(client_id=client_id)

        if self.settings.mqtt_username:
            client.username_pw_set(
                self.settings.mqtt_username,
                self.settings.mqtt_password or None,
            )

        client.reconnect_delay_set(
            min_delay=max(1, self.settings.mqtt_reconnect_min_sec),
            max_delay=max(2, self.settings.mqtt_reconnect_max_sec),
        )
        client.on_connect = self._handle_connect
        client.on_disconnect = self._handle_disconnect
        client.on_message = self._handle_message
        self._client = client
        self.connection_state = "connecting"

        if not self._broker_tcp_reachable():
            self.connection_state = "disconnected"
            self.last_disconnect_reason = (
                f"Broker {self.settings.mqtt_host}:{self.settings.mqtt_port} no accesible aún; "
                "reconexión automática activa."
            )
            logger.info(
                "Mosquitto broker %s:%s not currently reachable; background exponential backoff reconnect active.",
                self.settings.mqtt_host,
                self.settings.mqtt_port,
            )

        try:
            client.connect_async(
                self.settings.mqtt_host,
                self.settings.mqtt_port,
                keepalive=self.settings.mqtt_keepalive,
            )
            client.loop_start()
        except Exception as exc:
            self.connected = False
            self.connection_state = "disconnected"
            self.last_disconnect_reason = str(exc)
            logger.warning(
                "MQTT startup degraded cleanly while awaiting Mosquitto (%s).", exc
            )

    def stop(self) -> None:
        self.connected = False
        self.connection_state = "disconnected"
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None

    def _handle_connect(self, client, _userdata, _flags, reason_code, *_extra) -> None:
        rc_ok = (reason_code == 0) or (
            hasattr(reason_code, "is_failure") and not reason_code.is_failure
        )
        if rc_ok:
            if self.connected_since_iso is not None:
                self.reconnect_count += 1
            self.connected = True
            self.connection_state = "connected"
            self.connected_since_iso = format_utc_now()
            self.last_disconnect_reason = None
            for topic_filter in SUBSCRIBED_TOPICS:
                client.subscribe(topic_filter, qos=1)
            logger.info(
                "Connected to Mosquitto %s:%s (keepalive=%ds) and subscribed to %s.",
                self.settings.mqtt_host,
                self.settings.mqtt_port,
                self.settings.mqtt_keepalive,
                list(SUBSCRIBED_TOPICS),
            )
        else:
            self.connected = False
            self.connection_state = "disconnected"
            self.last_disconnect_reason = f"MQTT connect rejected: {reason_code}"
            logger.error("Mosquitto rejected connection: reason_code=%s", reason_code)

    def _handle_disconnect(self, _client, _userdata, *args) -> None:
        was_connected = self.connected
        self.connected = False
        self.connection_state = "disconnected"
        reason = str(args[1]) if len(args) >= 2 else (str(args[0]) if args else "disconnected")
        self.last_disconnect_reason = reason
        if was_connected:
            logger.warning(
                "Disconnected from Mosquitto %s:%s (%s); automatic reconnect with backoff active.",
                self.settings.mqtt_host,
                self.settings.mqtt_port,
                reason,
            )

    def _record_invalid(self, reason: str) -> None:
        self.invalid_json_count += 1
        self._on_corrupt_frame(reason)

    def _parse_and_build_coro(
        self, topic: str, payload_bytes: bytes
    ) -> tuple[bool, Coroutine[Any, Any, Any] | None]:
        clean_topic = topic.strip("/")
        parts = clean_topic.split("/")

        # Ignore our own retained outbound config topics under motores/<id>/config/... or motors/<id>/config/...
        if len(parts) >= 3 and parts[0] in ("motores", "motors") and parts[2] == "config":
            return True, None

        self.messages_received_total += 1
        self.last_message_timestamp = format_utc_now()
        self.last_topic = clean_topic
        self.topic_counts[clean_topic] = self.topic_counts.get(clean_topic, 0) + 1

        try:
            text = payload_bytes.decode("utf-8")
            raw_obj = json.loads(text)
        except Exception as exc:
            self._record_invalid(f"MQTT JSON malformado en '{clean_topic}': {exc}")
            return False, None

        if not isinstance(raw_obj, dict):
            self._record_invalid(
                f"MQTT payload en '{clean_topic}' debe ser un objeto JSON."
            )
            return False, None

        # ---------------------------------------------------------------------
        # Phase 3 Real ESP32 Per-Sensor Topics: motores/<motor_id>/<subtopic>
        # ---------------------------------------------------------------------
        if len(parts) >= 3 and parts[0] == "motores":
            motor_id = parts[1].strip()
            if not motor_id:
                self._record_invalid(f"motor_id vacío en tópico '{clean_topic}'.")
                return False, None
            subtopic = "/".join(parts[2:])

            if subtopic == "temperatura":
                try:
                    parsed_t = MqttTemperaturaPayload.model_validate(raw_obj)
                except ValidationError as exc:
                    self._record_invalid(
                        f"Payload DS18B20 inválido en '{clean_topic}': {exc}"
                    )
                    return False, None
                if self._on_sensor_temperatura is not None:
                    return True, self._on_sensor_temperatura(
                        motor_id, clean_topic, parsed_t, payload_bytes
                    )
                return True, None

            if subtopic == "vibracion/bloque" or (
                subtopic == "vibracion"
                and ("muestras" in raw_obj or "samples" in raw_obj)
            ):
                try:
                    parsed_vb = MqttVibracionBlockPayload.model_validate(raw_obj)
                except ValidationError as exc:
                    self._record_invalid(
                        f"Bloque ADXL345 inválido en '{clean_topic}': {exc}"
                    )
                    return False, None
                if self._on_sensor_vibracion_bloque is not None:
                    return True, self._on_sensor_vibracion_bloque(
                        motor_id, clean_topic, parsed_vb, payload_bytes
                    )
                return True, None

            if subtopic == "vibracion":
                try:
                    parsed_v = MqttVibracionSamplePayload.model_validate(raw_obj)
                except ValidationError as exc:
                    self._record_invalid(
                        f"Muestra ADXL345 inválida en '{clean_topic}': {exc}"
                    )
                    return False, None
                if self._on_sensor_vibracion is not None:
                    return True, self._on_sensor_vibracion(
                        motor_id, clean_topic, parsed_v, payload_bytes
                    )
                return True, None

            if subtopic == "rpm":
                try:
                    parsed_r = MqttRpmPayload.model_validate(raw_obj)
                except ValidationError as exc:
                    self._record_invalid(
                        f"Payload HALL inválido en '{clean_topic}': {exc}"
                    )
                    return False, None
                if self._on_sensor_rpm is not None:
                    return True, self._on_sensor_rpm(
                        motor_id, clean_topic, parsed_r, payload_bytes
                    )
                return True, None

            # Unknown subtopic under motores/<id>/... (e.g., heartbeat/estado)
            return True, None

        # ---------------------------------------------------------------------
        # Backward Support: motors/<motor_id>/telemetry(/batch)
        # ---------------------------------------------------------------------
        topic_motor_id = (
            parts[1] if len(parts) >= 3 and parts[0] == "motors" else "motor-01"
        )
        if clean_topic.endswith("/telemetry/batch"):
            try:
                merged = dict(raw_obj)
                if "motor_id" not in merged:
                    merged["motor_id"] = topic_motor_id
                batch = TelemetryBatchRequest.model_validate(merged)
            except ValidationError as exc:
                self._record_invalid(f"Lote MQTT inválido en '{clean_topic}': {exc}")
                return False, None
            return True, self._on_batch(batch)

        if clean_topic.endswith("/telemetry"):
            try:
                merged = dict(raw_obj)
                if "motor_id" not in merged:
                    merged["motor_id"] = topic_motor_id
                frame = TelemetryFrame.model_validate(merged)
            except ValidationError as exc:
                self._record_invalid(f"Trama MQTT corrupta en '{clean_topic}': {exc}")
                return False, None
            return True, self._on_telemetry(frame)

        return True, None

    async def process_message_async(
        self, topic: str, payload_bytes: bytes
    ) -> tuple[bool, Any]:
        """Validate and await message ingestion directly on the active asyncio loop (deterministic in tests)."""
        ok, coro = self._parse_and_build_coro(topic, payload_bytes)
        if not ok or coro is None:
            return ok, None
        result = await coro
        return True, result

    def handle_raw_message(self, topic: str, payload_bytes: bytes) -> bool:
        """Thread-safe entry point invoked by paho-mqtt's network loop thread."""
        ok, coro = self._parse_and_build_coro(topic, payload_bytes)
        if not ok or coro is None:
            return ok
        if self._loop is not None and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(coro, self._loop)
        else:
            coro.close()
        return True

    def _handle_message(self, _client, _userdata, msg) -> None:
        self.handle_raw_message(msg.topic, msg.payload)

    def publish_json(
        self, topic: str, payload: dict[str, Any], *, qos: int = 1, retain: bool = True
    ) -> bool:
        if not self.connected or self._client is None:
            return False
        try:
            encoded = json.dumps(payload, ensure_ascii=False)
            info = self._client.publish(topic, payload=encoded, qos=qos, retain=retain)
            return info.rc == mqtt.MQTT_ERR_SUCCESS
        except Exception as exc:
            logger.warning("Failed publishing MQTT message to '%s' (%s).", topic, exc)
            return False

    def publish_thresholds(self, motor_id: str, config_payload: dict[str, Any]) -> bool:
        ok1 = self.publish_json(
            f"motors/{motor_id}/config/thresholds", config_payload, qos=1, retain=True
        )
        ok2 = self.publish_json(
            f"motores/{motor_id.replace('-', '_')}/config/umbrales",
            config_payload,
            qos=1,
            retain=True,
        )
        return ok1 or ok2

    def publish_sampling_config(
        self, motor_id: str, sampling_payload: dict[str, Any]
    ) -> bool:
        target_motor = motor_id.replace("-", "_")
        return self.publish_json(
            f"motores/{target_motor}/config/muestreo",
            sampling_payload,
            qos=1,
            retain=True,
        )

    def get_status_dict(
        self,
        *,
        duplicates_ignored: int,
        real_data_active: bool,
        sampling_config: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "broker_host": self.settings.mqtt_host,
            "broker_port": self.settings.mqtt_port,
            "mqtt_enabled": self.settings.mqtt_enabled,
            "connected": self.connected,
            "connection_state": self.connection_state,
            "subscribed_topics": list(SUBSCRIBED_TOPICS),
            "connected_since_iso": self.connected_since_iso,
            "reconnect_count": self.reconnect_count,
            "last_disconnect_reason": self.last_disconnect_reason,
            "last_message_timestamp": self.last_message_timestamp,
            "last_topic": self.last_topic,
            "messages_received_total": self.messages_received_total,
            "topic_counts": dict(self.topic_counts),
            "duplicates_ignored": duplicates_ignored,
            "invalid_json_count": self.invalid_json_count,
            "real_data_active": real_data_active,
            "sampling_config": sampling_config,
        }

"""
Lightweight Standard-Library MQTT 3.1 / 3.1.1 TCP Broker (`mosquitto/local_mqtt_broker.py`)
===========================================================================================
Provides a zero-dependency, spec-compliant MQTT 3.1.1 TCP broker on `0.0.0.0:1883`
for native Windows/Linux development and automated E2E testing when Eclipse Mosquitto
is not installed system-wide (compatible with `paho-mqtt` 2.x and ESP32 `PubSubClient`).

Supported MQTT 3.1.1 Control Packets:
  - CONNECT / CONNACK (MQTT 3.1.1 level 4 & MQTT 3.1 level 3, clean session, Last Will, optional auth)
  - PUBLISH (QoS 0, QoS 1 + PUBACK, QoS 2 + PUBREC/PUBREL/PUBCOMP, and retained messages)
  - SUBSCRIBE / SUBACK (full `+` single-level and `#` multi-level topic wildcard matching + retained delivery)
  - UNSUBSCRIBE / UNSUBACK
  - PINGREQ / PINGRESP
  - DISCONNECT
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
import logging
import signal
import struct
import sys
from typing import Any

logger = logging.getLogger("local_mqtt_broker")

# MQTT Packet Types
CONNECT = 1
CONNACK = 2
PUBLISH = 3
PUBACK = 4
PUBREC = 5
PUBREL = 6
PUBCOMP = 7
SUBSCRIBE = 8
SUBACK = 9
UNSUBSCRIBE = 10
UNSUBACK = 11
PINGREQ = 12
PINGRESP = 13
DISCONNECT = 14


def encode_remaining_length(length: int) -> bytes:
    out = bytearray()
    while True:
        digit = length % 128
        length //= 128
        if length > 0:
            digit |= 0x80
        out.append(digit)
        if length == 0:
            break
    return bytes(out)


async def read_mqtt_packet(reader: asyncio.StreamReader) -> tuple[int, int, bytes] | None:
    try:
        first = await reader.readexactly(1)
    except (asyncio.IncompleteReadError, ConnectionResetError, BrokenPipeError, OSError):
        return None

    byte0 = first[0]
    packet_type = (byte0 >> 4) & 0x0F
    flags = byte0 & 0x0F

    multiplier = 1
    rem_length = 0
    for _ in range(4):
        try:
            enc = await reader.readexactly(1)
        except (asyncio.IncompleteReadError, ConnectionResetError, BrokenPipeError, OSError):
            return None
        b = enc[0]
        rem_length += (b & 0x7F) * multiplier
        if (b & 0x80) == 0:
            break
        multiplier *= 128
    else:
        raise ValueError("Malformed MQTT Remaining Length (> 4 bytes)")

    if rem_length > 16 * 1024 * 1024:
        raise ValueError(f"MQTT packet exceeds 16 MB safety cap ({rem_length} bytes)")

    payload = await reader.readexactly(rem_length) if rem_length > 0 else b""
    return packet_type, flags, payload


def _read_utf8(buf: bytes, offset: int) -> tuple[str, int]:
    if offset + 2 > len(buf):
        raise ValueError("Truncated UTF-8 length prefix")
    (slen,) = struct.unpack_from("!H", buf, offset)
    offset += 2
    if offset + slen > len(buf):
        raise ValueError("Truncated UTF-8 string content")
    text = buf[offset : offset + slen].decode("utf-8", errors="replace")
    return text, offset + slen


def _read_bytes(buf: bytes, offset: int) -> tuple[bytes, int]:
    if offset + 2 > len(buf):
        raise ValueError("Truncated binary field length")
    (blen,) = struct.unpack_from("!H", buf, offset)
    offset += 2
    if offset + blen > len(buf):
        raise ValueError("Truncated binary field content")
    return buf[offset : offset + blen], offset + blen


def _encode_utf8(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack("!H", len(raw)) + raw


def topic_matches(topic_filter: str, topic_name: str) -> bool:
    """MQTT 3.1.1 §4.7 wildcard matcher (`+` single level, `#` multi-level)."""
    if topic_filter == topic_name:
        return True

    # Leading '$' topics ($SYS/...) are not matched by root '#' or '+' filters
    if topic_name.startswith("$") and (topic_filter.startswith("#") or topic_filter.startswith("+")):
        return False

    f_levels = topic_filter.split("/")
    t_levels = topic_name.split("/")

    fi = 0
    ti = 0
    while fi < len(f_levels):
        f_tok = f_levels[fi]
        if f_tok == "#":
            return fi == len(f_levels) - 1
        if ti >= len(t_levels):
            return False
        if f_tok != "+" and f_tok != t_levels[ti]:
            return False
        fi += 1
        ti += 1

    return ti == len(t_levels)


@dataclass
class RetainedMessage:
    topic: str
    payload: bytes
    qos: int


@dataclass
class ClientSession:
    client_id: str
    writer: asyncio.StreamWriter
    peer: Any
    keepalive_sec: int = 60
    subscriptions: dict[str, int] = field(default_factory=dict)
    will_topic: str | None = None
    will_payload: bytes = b""
    will_qos: int = 0
    will_retain: bool = False
    clean_disconnect: bool = False
    _next_packet_id: int = 1
    _write_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _qos2_inbound: dict[int, tuple[str, bytes, bool]] = field(default_factory=dict)

    def next_packet_id(self) -> int:
        pid = self._next_packet_id
        self._next_packet_id = 1 if pid >= 65535 else (pid + 1)
        return pid

    async def send_packet(self, header_byte: int, body: bytes = b"") -> None:
        frame = bytes([header_byte]) + encode_remaining_length(len(body)) + body
        async with self._write_lock:
            if self.writer.is_closing():
                return
            self.writer.write(frame)
            await self.writer.drain()


class LocalMqttBroker:
    """Asyncio MQTT 3.1.1 TCP broker supporting QoS 0/1/2, retained messages, and wildcards."""

    def __init__(self, host: str = "0.0.0.0", port: int = 1883) -> None:
        self.host = host
        self.port = int(port)
        self._server: asyncio.AbstractServer | None = None
        self.clients: dict[str, ClientSession] = {}
        self.retained: dict[str, RetainedMessage] = {}
        self.messages_routed: int = 0

    @property
    def bound_port(self) -> int:
        if self._server and self._server.sockets:
            return int(self._server.sockets[0].getsockname()[1])
        return self.port

    async def start(self) -> None:
        self._server = await asyncio.start_server(
            self._handle_client,
            host=self.host,
            port=self.port,
            reuse_address=True,
        )
        logger.info("Local MQTT 3.1.1 broker listening on %s:%d", self.host, self.bound_port)

    async def stop(self) -> None:
        for session in list(self.clients.values()):
            try:
                session.writer.close()
            except Exception:
                pass
        self.clients.clear()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        logger.info("Local MQTT 3.1.1 broker stopped.")

    async def _build_and_send_publish(
        self,
        session: ClientSession,
        topic: str,
        payload: bytes,
        qos: int,
        retain: bool,
    ) -> None:
        eff_qos = min(max(0, qos), 1)
        flags = (eff_qos << 1) | (0x01 if retain else 0x00)
        var_hdr = _encode_utf8(topic)
        if eff_qos >= 1:
            var_hdr += struct.pack("!H", session.next_packet_id())
        await session.send_packet((PUBLISH << 4) | flags, var_hdr + payload)

    async def _publish_message(self, topic: str, payload: bytes, qos: int, retain: bool) -> None:
        if retain:
            if len(payload) == 0:
                self.retained.pop(topic, None)
            else:
                self.retained[topic] = RetainedMessage(topic=topic, payload=payload, qos=qos)

        self.messages_routed += 1
        targets: list[tuple[ClientSession, int]] = []
        for sess in list(self.clients.values()):
            matched_qos = -1
            for t_filter, sub_qos in sess.subscriptions.items():
                if topic_matches(t_filter, topic):
                    matched_qos = max(matched_qos, sub_qos)
            if matched_qos >= 0:
                targets.append((sess, min(qos, matched_qos)))

        for sess, deliver_qos in targets:
            try:
                await self._build_and_send_publish(
                    sess, topic=topic, payload=payload, qos=deliver_qos, retain=False
                )
            except Exception as exc:
                logger.debug("Drop publish to closed client %s: %s", sess.client_id, exc)

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        peer = writer.get_extra_info("peername")
        session: ClientSession | None = None
        anon_counter = id(writer)

        try:
            first_pkt = await asyncio.wait_for(read_mqtt_packet(reader), timeout=10.0)
            if first_pkt is None:
                return
            pkt_type, _flags, body = first_pkt
            if pkt_type != CONNECT:
                return

            proto_name, idx = _read_utf8(body, 0)
            if proto_name not in ("MQTT", "MQIsdp") or idx + 4 > len(body):
                await writer.drain()
                return

            proto_level = body[idx]
            conn_flags = body[idx + 1]
            (keepalive,) = struct.unpack_from("!H", body, idx + 2)
            idx += 4

            if proto_level not in (3, 4):
                # 0x01 = Unacceptable protocol version
                writer.write(b"\x20\x02\x00\x01")
                await writer.drain()
                return

            client_id, idx = _read_utf8(body, idx)
            if not client_id:
                client_id = f"anon-{anon_counter}"

            will_flag = bool(conn_flags & 0x04)
            will_qos = (conn_flags >> 3) & 0x03
            will_retain = bool(conn_flags & 0x20)
            password_flag = bool(conn_flags & 0x40)
            username_flag = bool(conn_flags & 0x80)

            will_topic: str | None = None
            will_payload = b""
            if will_flag:
                will_topic, idx = _read_utf8(body, idx)
                will_payload, idx = _read_bytes(body, idx)
            if username_flag and idx < len(body):
                _username, idx = _read_utf8(body, idx)
            if password_flag and idx < len(body):
                _password, idx = _read_bytes(body, idx)

            # Disconnect prior session with same client_id per MQTT 3.1.1 §3.1.4
            prev = self.clients.pop(client_id, None)
            if prev is not None:
                prev.clean_disconnect = True
                try:
                    prev.writer.close()
                except Exception:
                    pass

            session = ClientSession(
                client_id=client_id,
                writer=writer,
                peer=peer,
                keepalive_sec=keepalive,
                will_topic=will_topic,
                will_payload=will_payload,
                will_qos=will_qos,
                will_retain=will_retain,
            )
            self.clients[client_id] = session

            # Send CONNACK (Session Present = 0, Return Code = 0x00 Accepted)
            await session.send_packet(CONNACK << 4, b"\x00\x00")
            logger.info("Client connected: %s from %s (keepalive=%ds)", client_id, peer, keepalive)

            idle_timeout = (keepalive * 1.75) if keepalive > 0 else None
            while True:
                if idle_timeout:
                    pkt = await asyncio.wait_for(read_mqtt_packet(reader), timeout=idle_timeout)
                else:
                    pkt = await read_mqtt_packet(reader)
                if pkt is None:
                    break

                ptype, pflags, pbody = pkt

                if ptype == PUBLISH:
                    qos = (pflags >> 1) & 0x03
                    retain = bool(pflags & 0x01)
                    topic, pidx = _read_utf8(pbody, 0)
                    packet_id = 0
                    if qos in (1, 2):
                        (packet_id,) = struct.unpack_from("!H", pbody, pidx)
                        pidx += 2
                    msg_bytes = pbody[pidx:]

                    if qos == 0:
                        await self._publish_message(topic, msg_bytes, qos=0, retain=retain)
                    elif qos == 1:
                        await self._publish_message(topic, msg_bytes, qos=1, retain=retain)
                        await session.send_packet(PUBACK << 4, struct.pack("!H", packet_id))
                    elif qos == 2:
                        session._qos2_inbound[packet_id] = (topic, msg_bytes, retain)
                        await session.send_packet(PUBREC << 4, struct.pack("!H", packet_id))

                elif ptype == PUBREL:
                    if len(pbody) >= 2:
                        (packet_id,) = struct.unpack_from("!H", pbody, 0)
                        stored = session._qos2_inbound.pop(packet_id, None)
                        if stored is not None:
                            t_name, m_bytes, r_flag = stored
                            await self._publish_message(t_name, m_bytes, qos=1, retain=r_flag)
                        await session.send_packet(PUBCOMP << 4, struct.pack("!H", packet_id))

                elif ptype == PUBACK or ptype == PUBCOMP:
                    # Client acknowledged outbound QoS 1/2 delivery
                    continue

                elif ptype == SUBSCRIBE:
                    (packet_id,) = struct.unpack_from("!H", pbody, 0)
                    sidx = 2
                    return_codes = bytearray()
                    newly_subscribed: list[tuple[str, int]] = []
                    while sidx < len(pbody):
                        t_filter, sidx = _read_utf8(pbody, sidx)
                        req_qos = pbody[sidx] & 0x03
                        sidx += 1
                        granted_qos = min(req_qos, 1)
                        session.subscriptions[t_filter] = granted_qos
                        return_codes.append(granted_qos)
                        newly_subscribed.append((t_filter, granted_qos))

                    await session.send_packet(
                        SUBACK << 4, struct.pack("!H", packet_id) + bytes(return_codes)
                    )

                    # Deliver matching retained messages immediately after SUBACK
                    for ret in list(self.retained.values()):
                        best_qos = -1
                        for t_filter, g_qos in newly_subscribed:
                            if topic_matches(t_filter, ret.topic):
                                best_qos = max(best_qos, min(g_qos, ret.qos))
                        if best_qos >= 0:
                            await self._build_and_send_publish(
                                session,
                                topic=ret.topic,
                                payload=ret.payload,
                                qos=best_qos,
                                retain=True,
                            )

                elif ptype == UNSUBSCRIBE:
                    (packet_id,) = struct.unpack_from("!H", pbody, 0)
                    uidx = 2
                    while uidx < len(pbody):
                        t_filter, uidx = _read_utf8(pbody, uidx)
                        session.subscriptions.pop(t_filter, None)
                    await session.send_packet(UNSUBACK << 4, struct.pack("!H", packet_id))

                elif ptype == PINGREQ:
                    await session.send_packet(PINGRESP << 4, b"")

                elif ptype == DISCONNECT:
                    session.clean_disconnect = True
                    break

        except asyncio.TimeoutError:
            logger.info("MQTT client keepalive timeout for %s", session.client_id if session else peer)
        except Exception as exc:
            logger.debug("MQTT session error for %s: %s", session.client_id if session else peer, exc)
        finally:
            if session is not None:
                current = self.clients.get(session.client_id)
                if current is session:
                    self.clients.pop(session.client_id, None)
                if not session.clean_disconnect and session.will_topic:
                    try:
                        await self._publish_message(
                            session.will_topic,
                            session.will_payload,
                            qos=session.will_qos,
                            retain=session.will_retain,
                        )
                    except Exception:
                        pass
                logger.info("Client disconnected: %s", session.client_id)
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass


async def _serve_forever(host: str, port: int) -> None:
    broker = LocalMqttBroker(host=host, port=port)
    await broker.start()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                loop.add_signal_handler(sig, stop_event.set)
            except NotImplementedError:
                # Windows ProactorEventLoop falls back to KeyboardInterrupt
                pass

    try:
        await stop_event.wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await broker.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Local Python MQTT 3.1.1 TCP Broker fallback for ESP32 & Backend SCADA."
    )
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=1883, help="TCP port (default: 1883)")
    parser.add_argument("--log-level", default="INFO", help="Logging level (default: INFO)")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=getattr(logging, str(args.log_level).upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    try:
        asyncio.run(_serve_forever(host=args.host, port=args.port))
        return 0
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

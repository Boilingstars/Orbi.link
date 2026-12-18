"""Byte-exact wire format. Every packet size in the simulator is ``len(serialize(...))``.

Two framing profiles are never mixed in one result table:

``abstract`` (all methods alike), little-endian:
  frame        8 B  = type u8, flags u8, length u16 | payload | CRC32 u32
  data header 20 B  = src u32, dst u32, packet id u64, ttl u8, flags u8, payload length u16
  ctrl header 24 B  = type u8, flags u8, author u32, epoch u16, seq u32, model version u16,
                      hop limit u8, entry count u8, timestamp f64
  LsEntry      5 B  = edge u32, flags u8 (+ weight f32 = 9 B when a weight is carried)
  EdgeEntry   13 B  = edge u32, flags u8 (avail code 2 bit, weight kind 2 bit), interval u32, value f32
  HELLO body  12 B  = sender u32, epoch u16, seq u32, flags u8, pad u8
  ACK body    12 B  = acked type u8, flags u8, author u32, epoch u16, seq u32

``rfc_like`` (Link-State style), network byte order, same 8 B frame:
  IPv4 20 B, OSPF header 24 B, LSA header 20 B, router-LSA body 4 B + 12 B per link,
  opaque LSA payload of 13 B EdgeEntry records, Hello body 20 B + 4 B per neighbour,
  LSAck = IPv4 + OSPF + one LSA header, data = IPv4 + UDP 8 B + payload.
  This is a size profile in the shape of RFC 2328 packets, not an RFC implementation.

One Orbi.link announcement of one ISL in ``abstract``: 8 + 24 + 13 = 45 bytes.
"""

from __future__ import annotations

import math
import struct
import zlib

from orbilink.control.messages import (
    MSG_ACK,
    MSG_AVAIL,
    MSG_HELLO,
    MSG_LSA,
    MSG_ORBI,
    AckMessage,
    EdgeEntry,
    FloodMessage,
    HelloMessage,
    LsEntry,
)

FRAME_HEAD = struct.Struct("<BBH")
FRAME_CRC = struct.Struct("<I")
DATA_HEAD = struct.Struct("<IIQBBH")
CTRL_HEAD = struct.Struct("<BBIHIHBBd")
LS_ENTRY = struct.Struct("<IB")
LS_WEIGHT = struct.Struct("<f")
EDGE_ENTRY = struct.Struct("<IBIf")
HELLO_BODY = struct.Struct("<IHIBB")
ACK_BODY = struct.Struct("<BBIHI")

IPV4 = struct.Struct("!BBHHHBBHII")
UDP = struct.Struct("!HHHH")
OSPF_HEAD = struct.Struct("!BBHIIHHQ")
LSA_HEAD = struct.Struct("!HBBIIiHH")
ROUTER_BODY = struct.Struct("!BBH")
ROUTER_LINK = struct.Struct("!IIBBH")
HELLO_RFC = struct.Struct("!IHBBIII")
NEIGHBOUR = struct.Struct("!I")
LSU_COUNT = struct.Struct("!I")

FRAME_DATA = 0
FRAME_HELLO = 1
FRAME_ACK = 2
FRAME_FLOOD = 3

LS_HAS_WEIGHT = 0x01
LS_UP = 0x02


def serialize(obj, profile: str = "abstract") -> bytes:
    if profile == "abstract":
        frame_type, payload = _abstract_payload(obj)
    elif profile == "rfc_like":
        frame_type, payload = _rfc_payload(obj)
    else:
        raise ValueError(f"unknown framing profile {profile!r}")

    return _frame(frame_type, payload)


def message_bits(obj, profile: str = "abstract") -> int:
    return 8 * len(serialize(obj, profile))


def data_packet_bits(payload_bytes: int, profile: str = "abstract") -> int:
    probe = DataProbe(src=0, dst=1, pid=0, ttl=64, payload=bytes(payload_bytes))
    return message_bits(probe, profile)


def deserialize(blob: bytes):
    """Decode an ``abstract`` frame back to a message; verifies length and CRC32."""
    frame_type, flags, length = FRAME_HEAD.unpack_from(blob, 0)
    if len(blob) != FRAME_HEAD.size + length + FRAME_CRC.size:
        raise ValueError("frame length mismatch")

    (crc,) = FRAME_CRC.unpack_from(blob, FRAME_HEAD.size + length)
    if crc != zlib.crc32(blob[: FRAME_HEAD.size + length]):
        raise ValueError("CRC32 mismatch")

    payload = blob[FRAME_HEAD.size : FRAME_HEAD.size + length]
    if frame_type == FRAME_HELLO:
        sender, epoch, seq, _, _ = HELLO_BODY.unpack(payload)
        return HelloMessage(sender, epoch, seq)

    if frame_type == FRAME_ACK:
        acked_type, _, author, epoch, seq = ACK_BODY.unpack(payload)
        return AckMessage(acked_type, author, epoch, seq)

    if frame_type == FRAME_FLOOD:
        return _decode_flood(payload)

    if frame_type == FRAME_DATA:
        src, dst, pid, ttl, _, size = DATA_HEAD.unpack_from(payload, 0)
        return DataProbe(src, dst, pid, ttl, payload[DATA_HEAD.size : DATA_HEAD.size + size])

    raise ValueError(f"unknown frame type {frame_type}")


class DataProbe:
    """Stand-in payload packet used to size and round-trip data frames."""

    __slots__ = ("src", "dst", "pid", "ttl", "payload")

    def __init__(self, src: int, dst: int, pid: int, ttl: int, payload: bytes) -> None:
        self.src = src
        self.dst = dst
        self.pid = pid
        self.ttl = ttl
        self.payload = payload


def _frame(frame_type: int, payload: bytes) -> bytes:
    head = FRAME_HEAD.pack(frame_type, 0, len(payload))
    body = head + payload
    return body + FRAME_CRC.pack(zlib.crc32(body))


def _abstract_payload(obj) -> tuple[int, bytes]:
    if isinstance(obj, HelloMessage):
        return FRAME_HELLO, HELLO_BODY.pack(obj.sender, obj.epoch & 0xFFFF, obj.seq & 0xFFFFFFFF, 0, 0)

    if isinstance(obj, AckMessage):
        return FRAME_ACK, ACK_BODY.pack(obj.acked_type, 0, obj.author, obj.epoch & 0xFFFF, obj.seq & 0xFFFFFFFF)

    if isinstance(obj, FloodMessage):
        return FRAME_FLOOD, _encode_flood(obj)

    if isinstance(obj, DataProbe):
        head = DATA_HEAD.pack(obj.src, obj.dst, obj.pid, obj.ttl, 0, len(obj.payload))
        return FRAME_DATA, head + obj.payload

    raise TypeError(f"cannot serialize {type(obj).__name__}")


def _encode_flood(msg: FloodMessage) -> bytes:
    parts = [CTRL_HEAD.pack(
        msg.msg_type, 0, msg.author, msg.epoch & 0xFFFF, msg.seq & 0xFFFFFFFF,
        msg.model_version & 0xFFFF, min(msg.hop_limit, 255), len(msg.entries), msg.timestamp,
    )]

    # Entries follow the header in announcement order.
    for entry in msg.entries:
        if isinstance(entry, LsEntry):
            flags = (LS_UP if entry.up else 0) | (LS_HAS_WEIGHT if entry.weight is not None else 0)
            parts.append(LS_ENTRY.pack(entry.edge, flags))
            if entry.weight is not None:
                parts.append(LS_WEIGHT.pack(entry.weight))
        else:
            flags = (entry.avail + 1) | (entry.weight_kind << 2)
            value = entry.value if math.isfinite(entry.value) else 0.0
            parts.append(EDGE_ENTRY.pack(entry.edge, flags, entry.interval_id & 0xFFFFFFFF, value))

    return b"".join(parts)


def _decode_flood(payload: bytes) -> FloodMessage:
    msg_type, _, author, epoch, seq, version, hop_limit, count, timestamp = CTRL_HEAD.unpack_from(payload, 0)
    offset = CTRL_HEAD.size

    # Decode entries according to the message type.
    entries = []
    for _ in range(count):
        if msg_type == MSG_LSA:
            edge, flags = LS_ENTRY.unpack_from(payload, offset)
            offset += LS_ENTRY.size
            weight = None
            if flags & LS_HAS_WEIGHT:
                (weight,) = LS_WEIGHT.unpack_from(payload, offset)
                offset += LS_WEIGHT.size

            entries.append(LsEntry(edge, bool(flags & LS_UP), weight))
        else:
            edge, flags, interval_id, value = EDGE_ENTRY.unpack_from(payload, offset)
            offset += EDGE_ENTRY.size
            entries.append(EdgeEntry(edge, (flags & 0x3) - 1, (flags >> 2) & 0x3, interval_id, value))

    return FloodMessage(msg_type, author, epoch, seq, version, hop_limit, timestamp, tuple(entries), size_bits=8 * (len(payload) + 8))


def _rfc_payload(obj) -> tuple[int, bytes]:
    if isinstance(obj, HelloMessage):
        body = HELLO_RFC.pack(0xFFFFFF00, 1, 0, 1, 4, 0, 0) + NEIGHBOUR.pack(obj.sender)
        return FRAME_HELLO, _ipv4(_ospf(1, obj.sender, body))

    if isinstance(obj, AckMessage):
        lsa = LSA_HEAD.pack(0, 0, 1, obj.author, obj.author, obj.seq & 0x7FFFFFFF, 0, LSA_HEAD.size)
        return FRAME_ACK, _ipv4(_ospf(5, obj.author, lsa))

    if isinstance(obj, FloodMessage):
        return FRAME_FLOOD, _ipv4(_ospf(4, obj.author, LSU_COUNT.pack(1) + _rfc_lsa(obj)))

    if isinstance(obj, DataProbe):
        udp = UDP.pack(0, 0, UDP.size + len(obj.payload), 0)
        return FRAME_DATA, _ipv4(udp + obj.payload, proto=17)

    raise TypeError(f"cannot serialize {type(obj).__name__}")


def _rfc_lsa(msg: FloodMessage) -> bytes:
    # Router-LSA for absolute link states, opaque LSA for per-edge records.
    if msg.msg_type == MSG_LSA:
        links = b"".join(
            ROUTER_LINK.pack(e.edge, 0, 1, 0, min(65535, int(round((e.weight or 0.0) * 1e6))))
            for e in msg.entries
        )
        body = ROUTER_BODY.pack(0, 0, len(msg.entries)) + links
        lsa_type = 1
    else:
        body = b"".join(
            EDGE_ENTRY.pack(e.edge, (e.avail + 1) | (e.weight_kind << 2), e.interval_id & 0xFFFFFFFF, e.value if math.isfinite(e.value) else 0.0)
            for e in msg.entries
        )
        lsa_type = 10

    head = LSA_HEAD.pack(0, 0, lsa_type, msg.author, msg.author, msg.seq & 0x7FFFFFFF, 0, LSA_HEAD.size + len(body))
    return head + body


def _ospf(packet_type: int, router_id: int, body: bytes) -> bytes:
    return OSPF_HEAD.pack(2, packet_type, OSPF_HEAD.size + len(body), router_id, 0, 0, 0, 0) + body


def _ipv4(payload: bytes, proto: int = 89) -> bytes:
    return IPV4.pack(0x45, 0, IPV4.size + len(payload), 0, 0, 64, proto, 0, 0, 0) + payload


__all__ = [
    "serialize",
    "deserialize",
    "message_bits",
    "data_packet_bits",
    "MSG_HELLO",
    "MSG_ACK",
    "MSG_LSA",
    "MSG_AVAIL",
    "MSG_ORBI",
]

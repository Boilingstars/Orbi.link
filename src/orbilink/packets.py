"""Payload and control packets as they travel through queues and links.

Sizes are always taken from ``control.wire_format``; a packet object never sizes itself.
"""

from __future__ import annotations

LOSS_REASONS = (
    "buffer_overflow",
    "ttl",
    "max_age",
    "no_route",
    "loop",
    "link_down",
    "link_break",
    "node_down",
    "src_down",
)


class DataPacket:
    __slots__ = (
        "pid", "src", "dst", "bits", "payload_bits", "birth", "ttl", "hops", "path",
        "enq_t", "queue_s", "ser_s", "prop_s", "proc_s", "cohort", "ends_up", "start_ok", "tx_epoch",
    )

    is_control = False
    type_name = "data"

    def __init__(self, pid: int, src: int, dst: int, bits: int, payload_bits: int, birth: float, ttl: int) -> None:
        self.pid = pid
        self.src = src
        self.dst = dst
        self.bits = bits
        self.payload_bits = payload_bits
        self.birth = birth
        self.ttl = ttl
        self.hops = 0
        self.path = [src]
        self.enq_t = birth
        self.queue_s = 0.0
        self.ser_s = 0.0
        self.prop_s = 0.0
        self.proc_s = 0.0
        self.cohort = False
        self.ends_up = True
        self.start_ok = True
        self.tx_epoch = 0


class FluidChunk:
    """Background payload carried as one FIFO item, split by destination at each hop."""

    __slots__ = (
        "src", "volumes", "bits", "payload_bits", "birth", "ttl", "hops",
        "enq_t", "queue_s", "ser_s", "prop_s", "proc_s", "cohort", "start_ok", "tx_epoch",
    )

    is_control = False
    type_name = "fluid"
    fluid = True

    def __init__(self, src: int, volumes: dict, bits: float, payload_bits: float, birth: float, ttl: int, cohort: bool) -> None:
        self.src = src
        self.volumes = volumes
        self.bits = bits
        self.payload_bits = payload_bits
        self.birth = birth
        self.ttl = ttl
        self.hops = 0
        self.enq_t = birth
        self.queue_s = 0.0
        self.ser_s = 0.0
        self.prop_s = 0.0
        self.proc_s = 0.0
        self.cohort = cohort
        self.start_ok = True
        self.tx_epoch = 0


class ControlPacket:
    """One link-level copy of a control message: HELLO, ACK or a flooded update."""

    __slots__ = ("kind", "msg", "ttl", "bits", "type_name", "enq_t", "start_ok", "tx_epoch", "retransmission")

    is_control = True

    def __init__(self, kind: str, msg, bits: int, type_name: str, ttl: int = 0, retransmission: bool = False) -> None:
        self.kind = kind
        self.msg = msg
        self.bits = bits
        self.type_name = type_name
        self.ttl = ttl
        self.enq_t = 0.0
        self.start_ok = True
        self.tx_epoch = 0
        self.retransmission = retransmission

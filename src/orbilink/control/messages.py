"""Control message types shared by all methods.

``LsEntry`` carries an absolute state of one owned ISL inside a router-LSA (B1-B3).
``EdgeEntry`` carries one owned ISL inside a per-edge update: an absolute state for
B5/B6/B8 (``MSG_AVAIL``) or an Orbi.link residual (``MSG_ORBI``). The meaning of
``avail`` follows the message type: 0/1 for absolute, -1/0/+1 for a residual.
"""

from __future__ import annotations

from dataclasses import dataclass, field

MSG_HELLO = 1
MSG_ACK = 2
MSG_LSA = 3
MSG_AVAIL = 4
MSG_ORBI = 5

MSG_NAMES = {MSG_HELLO: "hello", MSG_ACK: "ack", MSG_LSA: "lsa", MSG_AVAIL: "avail", MSG_ORBI: "orbi"}

WEIGHT_NONE = 0
WEIGHT_RESIDUAL = 1
WEIGHT_ABSOLUTE = 2


@dataclass(frozen=True, slots=True)
class LsEntry:
    edge: int
    up: bool
    weight: float | None


@dataclass(frozen=True, slots=True)
class EdgeEntry:
    edge: int
    avail: int
    weight_kind: int
    interval_id: int
    value: float


@dataclass(slots=True)
class FloodMessage:
    msg_type: int
    author: int
    epoch: int
    seq: int
    model_version: int
    hop_limit: int
    timestamp: float
    entries: tuple
    size_bits: int = 0
    tag: str = field(default="")

    @property
    def key(self) -> tuple:
        return (self.msg_type, self.author, self.epoch, self.seq)

    @property
    def type_name(self) -> str:
        return MSG_NAMES[self.msg_type] + (f"_{self.tag}" if self.tag else "")


@dataclass(frozen=True, slots=True)
class HelloMessage:
    sender: int
    epoch: int
    seq: int


@dataclass(frozen=True, slots=True)
class AckMessage:
    acked_type: int
    author: int
    epoch: int
    seq: int

    @property
    def key(self) -> tuple:
        return (self.acked_type, self.author, self.epoch, self.seq)

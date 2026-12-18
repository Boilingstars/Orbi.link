"""Per directed ISL transmitter: drop-tail buffer, FIFO service, one packet on the air.

Payload and control packets share the buffer and the link rate. With
``control_priority`` control packets are served first; the main mode is plain FIFO.
"""

from __future__ import annotations

from collections import deque


class LinkTransmitter:
    __slots__ = ("edge", "buffer_bits", "fifo", "ctrl", "queued_bits", "queued_packets", "busy", "current", "rate", "start_t", "end_t", "token")

    def __init__(self, edge: int, buffer_bits: int) -> None:
        self.edge = edge
        self.buffer_bits = buffer_bits
        self.fifo: deque = deque()
        self.ctrl: deque = deque()
        self.queued_bits = 0
        self.queued_packets = 0
        self.busy = False
        self.current = None
        self.rate = 0.0
        self.start_t = 0.0
        self.end_t = 0.0
        self.token = 0

    def offer(self, pkt, control_priority: bool) -> bool:
        if self.queued_bits + pkt.bits > self.buffer_bits:
            return False

        # Control packets jump the payload queue only in the priority mode.
        if control_priority and pkt.is_control:
            self.ctrl.append(pkt)
        else:
            self.fifo.append(pkt)

        self.queued_bits += pkt.bits
        self.queued_packets += 1
        return True

    def pop(self):
        if self.ctrl:
            pkt = self.ctrl.popleft()
        elif self.fifo:
            pkt = self.fifo.popleft()
        else:
            return None

        self.queued_bits -= pkt.bits
        self.queued_packets -= 1
        return pkt

    def backlog_bits(self, now: float) -> float:
        # Waiting bits plus the unsent remainder of the packet on the air.
        remaining = 0.0
        if self.busy and self.end_t > now:
            remaining = (self.end_t - now) * self.rate

        return self.queued_bits + remaining

    def flush(self) -> list:
        packets = list(self.ctrl) + list(self.fifo)
        self.ctrl.clear()
        self.fifo.clear()
        self.queued_bits = 0
        self.queued_packets = 0
        return packets

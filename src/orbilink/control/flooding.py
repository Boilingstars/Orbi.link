"""The one reliable flooding used by every method that distributes state.

An originated update goes to every neighbour over a locally live outgoing ISL. A
receiver acknowledges every copy on the reverse ISL, installs a message once, and
forwards it to all other live neighbours while hop budget remains. Copies that are
not acknowledged within ``ack_timeout_s`` are retransmitted up to ``max_retries``
times; after that the update is counted as lost on that link. Every copy, ACK and
retransmission is a real packet in the ISL queues.
"""

from __future__ import annotations

from orbilink.config import FloodingConfig
from orbilink.control.messages import AckMessage, FloodMessage
from orbilink.control.wire_format import message_bits
from orbilink.packets import ControlPacket


class Flooder:
    def __init__(self, view, cfg: FloodingConfig) -> None:
        self.view = view
        self.cfg = cfg
        self.profile = view.framing_profile
        self._seen: dict[tuple, set] = {}
        self._pending: dict[tuple, tuple] = {}
        self._ack_bits = message_bits(AckMessage(0, 0, 0, 0), self.profile)

    def originate(self, msg: FloodMessage, hop_limit: int | None = None) -> None:
        msg.hop_limit = hop_limit if hop_limit is not None else self.cfg.default_hop_limit
        msg.size_bits = message_bits(msg, self.profile)
        self._remember(msg.key)

        # Count the locally initiated update and its payload records.
        self.view.count("updates_initiated")
        self.view.count(f"initiated_{msg.type_name}")
        self.view.count("records_initiated", len(msg.entries))
        self.view.count("initiated_payload_bits", msg.size_bits)

        for e in self.view.own_edges:
            if self.view.local_up(e):
                self._send_copy(msg, e, msg.hop_limit)

    def receive(self, pkt: ControlPacket, in_edge: int) -> FloodMessage | None:
        msg = pkt.msg
        back = in_edge ^ 1

        # Acknowledge every copy, including duplicates, so the sender stops retrying.
        self._send_ack(msg, back)

        if self._seen_before(msg.key):
            self.view.count("flood_duplicates")
            return None

        self._remember(msg.key)

        # Forward once to every other live neighbour while the hop budget lasts.
        ttl = pkt.ttl - 1
        if ttl > 0:
            for e in self.view.own_edges:
                if e != back and self.view.local_up(e):
                    self._send_copy(msg, e, ttl, forwarded=True)

        return msg

    def on_ack(self, ack: AckMessage, in_edge: int) -> None:
        out_edge = in_edge ^ 1
        self.view.count("acks_received")
        if self._pending.pop((ack.key, out_edge), None) is not None:
            self.view.cancel_timer(("rtx", ack.key, out_edge))

    def on_timer(self, key) -> bool:
        if not (isinstance(key, tuple) and key and key[0] == "rtx"):
            return False

        _, msg_key, e = key
        pending = self._pending.get((msg_key, e))
        if pending is None:
            return True

        msg, ttl, retries = pending

        # Give up on a link the owner already knows is down.
        if not self.view.local_up(e):
            del self._pending[(msg_key, e)]
            self.view.count("flood_abandoned_link_down")
            return True

        if retries >= self.cfg.max_retries:
            del self._pending[(msg_key, e)]
            self.view.count("flood_lost_updates")
            return True

        self._pending[(msg_key, e)] = (msg, ttl, retries + 1)
        self._send_copy(msg, e, ttl, retransmission=True)
        return True

    def pending_count(self) -> int:
        return len(self._pending)

    def seen_count(self) -> int:
        return sum(len(s) for s in self._seen.values())

    def _send_copy(self, msg: FloodMessage, e: int, ttl: int, forwarded: bool = False, retransmission: bool = False) -> None:
        pkt = ControlPacket("flood", msg, msg.size_bits, msg.type_name, ttl, retransmission)
        if not self.view.send_control(e, pkt):
            self.view.count("control_not_sent")
            self._retry_later(msg, e)
            return

        if forwarded:
            self.view.count("flood_forwarded_copies")

        if retransmission:
            self.view.count("flood_retransmissions")
        else:
            self._pending[(msg.key, e)] = (msg, ttl, 0)

        self.view.set_timer(self.cfg.ack_timeout_s, ("rtx", msg.key, e))

    def _retry_later(self, msg: FloodMessage, e: int) -> None:
        """A refused retransmission keeps its pending record and a future attempt, or is closed."""
        pending = self._pending.get((msg.key, e))
        if pending is None:
            return

        _, _, retries = pending
        if retries >= self.cfg.max_retries:
            del self._pending[(msg.key, e)]
            self.view.count("flood_lost_updates")
            return

        self.view.set_timer(self.cfg.ack_timeout_s, ("rtx", msg.key, e))

    def _send_ack(self, msg: FloodMessage, e: int) -> None:
        if not self.view.local_up(e):
            self.view.count("acks_not_sent")
            return

        ack = AckMessage(msg.msg_type, msg.author, msg.epoch, msg.seq)
        pkt = ControlPacket("ack", ack, self._ack_bits, "ack")
        if self.view.send_control(e, pkt):
            self.view.count("acks_sent")

    def _seen_before(self, key: tuple) -> bool:
        seen = self._seen.get((key[0], key[1]))
        return seen is not None and (key[2], key[3]) in seen

    def _remember(self, key: tuple) -> None:
        seen = self._seen.setdefault((key[0], key[1]), set())
        seen.add((key[2], key[3]))

        # Bound memory: keep only the newest dedup_window (epoch, seq) per author.
        if len(seen) > 2 * self.cfg.dedup_window:
            keep = sorted(seen)[-self.cfg.dedup_window :]
            seen.clear()
            seen.update(keep)

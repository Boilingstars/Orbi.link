"""Link-state databases held by each node.

``RouterLsdb`` keeps the newest router-LSA per author (B1-B3): the author's full set
of live outgoing ISLs. ``EdgeLsdb`` keeps the newest record per directed ISL from its
owner (B5/B6/B8 absolute states, Orbi.link residuals). "Newest" is the (epoch, seq)
order of the owner, so a late or duplicated message can never roll state back.
Expiry and prediction-interval checks belong to the protocol that reads the record.
"""

from __future__ import annotations

from dataclasses import dataclass

from orbilink.control.messages import FloodMessage

LSA_RECORD_BYTES = 16
EDGE_RECORD_BYTES = 32


@dataclass(slots=True)
class RouterRecord:
    epoch: int
    seq: int
    t_gen: float
    t_recv: float
    entries: dict


@dataclass(slots=True)
class EdgeRecord:
    epoch: int
    seq: int
    t_gen: float
    t_recv: float
    entry: object


class RouterLsdb:
    def __init__(self) -> None:
        self.records: dict[int, RouterRecord] = {}
        self.rejected_stale = 0

    def install(self, msg: FloodMessage, now: float) -> list[int] | None:
        old = self.records.get(msg.author)
        if old is not None and (msg.epoch, msg.seq) <= (old.epoch, old.seq):
            self.rejected_stale += 1
            return None

        # Replace the author's whole link set; report every edge it touched before or now.
        entries = {entry.edge: entry for entry in msg.entries}
        self.records[msg.author] = RouterRecord(msg.epoch, msg.seq, msg.timestamp, now, entries)
        touched = set(entries)
        if old is not None:
            touched.update(old.entries)

        return sorted(touched)

    def lookup(self, author: int) -> RouterRecord | None:
        return self.records.get(author)

    def size_bytes(self) -> int:
        return sum(LSA_RECORD_BYTES + 9 * len(r.entries) for r in self.records.values())


class EdgeLsdb:
    def __init__(self) -> None:
        self.records: dict[int, EdgeRecord] = {}
        self.rejected_stale = 0

    def install(self, msg: FloodMessage, now: float) -> list[int]:
        changed = []

        # Keep a record only if it is newer than what this edge already has.
        for entry in msg.entries:
            old = self.records.get(entry.edge)
            if old is not None and (msg.epoch, msg.seq) <= (old.epoch, old.seq):
                self.rejected_stale += 1
                continue

            self.records[entry.edge] = EdgeRecord(msg.epoch, msg.seq, msg.timestamp, now, entry)
            changed.append(entry.edge)

        return changed

    def get(self, e: int) -> EdgeRecord | None:
        return self.records.get(e)

    def size_bytes(self) -> int:
        return EDGE_RECORD_BYTES * len(self.records)

"""Event kinds, their fixed tie-break priority and the event heap.

Simultaneous events run in this order: geometry, failure and interference,
detection, local measurement, packet arrival (data and control), protocol timers,
end of serialization, traffic generation, observer snapshot. A sequence number
breaks the remaining ties in insertion order, so a run is fully deterministic.
"""

from __future__ import annotations

import heapq
import itertools
import math
from enum import IntEnum


class Ev(IntEnum):
    ORBIT = 0
    LINK_FAIL = 1
    LINK_RECOVER = 2
    NODE_FAIL = 3
    NODE_RECOVER = 4
    INTERFERENCE = 5
    DETECT = 6
    OBSERVE = 7
    ARRIVE = 8
    TIMER = 9
    HELLO = 10
    TX_END = 11
    GENERATE = 12
    SNAPSHOT = 13
    END = 14
    FLUID = 15


PRIORITY = {
    Ev.ORBIT: 0,
    Ev.LINK_FAIL: 1,
    Ev.LINK_RECOVER: 1,
    Ev.NODE_FAIL: 1,
    Ev.NODE_RECOVER: 1,
    Ev.INTERFERENCE: 1,
    Ev.DETECT: 2,
    Ev.OBSERVE: 3,
    Ev.ARRIVE: 4,
    Ev.TIMER: 5,
    Ev.HELLO: 5,
    Ev.TX_END: 6,
    Ev.GENERATE: 7,
    Ev.SNAPSHOT: 8,
    Ev.END: 9,
    Ev.FLUID: 7,
}


class EventQueue:
    def __init__(self) -> None:
        self._heap: list = []
        self._seq = itertools.count()
        self.processed = 0
        self.skipped = 0

    def push(self, t: float, kind: Ev, a=None, b=None, c=None) -> None:
        heapq.heappush(self._heap, (t, _PRIO[kind], next(self._seq), kind, a, b, c))

    def pop(self):
        self.processed += 1
        return heapq.heappop(self._heap)

    def dispatch(self, handlers: list, clock, until: float = math.inf) -> None:
        """Pop events in order, set ``clock.t`` and call ``handlers[kind](a, b, c)`` while ``clock.running``.

        Events later than ``until`` stay in the heap for the next call.
        """
        heap = self._heap
        pop = heapq.heappop
        processed = 0
        while heap and clock.running and heap[0][0] <= until:
            t, _, _, kind, a, b, c = pop(heap)
            clock.t = t
            processed += 1
            handlers[kind](a, b, c)

        self.processed += processed

    def __len__(self) -> int:
        return len(self._heap)


_PRIO = [PRIORITY[kind] for kind in Ev]

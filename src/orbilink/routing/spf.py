"""The one Dijkstra used by every method and by the metric observer.

Ties are broken deterministically: among paths of equal cost (within ``TIE_TOL_S``)
the one with the smaller next-hop id wins, then the lexicographically smaller node
sequence. An unreachable destination has no path, never a sentinel weight.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Callable

TIE_TOL_S = 1e-12


@dataclass
class SpfResult:
    source: int
    dist: list
    first_edge: list
    pred_edge: list

    def reachable(self, dst: int) -> bool:
        return self.first_edge[dst] >= 0 or dst == self.source

    def path_edges(self, dst: int, tail: list) -> list[int] | None:
        if dst == self.source:
            return []

        if self.first_edge[dst] < 0:
            return None

        # Walk the predecessor edges back to the source.
        edges = []
        node = dst
        while node != self.source:
            e = self.pred_edge[node]
            edges.append(e)
            node = tail[e]

        edges.reverse()
        return edges


def shortest_paths(source: int, n: int, out_edges: list, head: list, weight_of: Callable[[int], float | None],
                  target: int | None = None) -> SpfResult:
    dist = [math.inf] * n
    key: list = [None] * n
    first = [-1] * n
    pred = [-1] * n
    pred_node = [-1] * n
    done = [False] * n

    dist[source] = 0.0
    key[source] = (source,)
    heap = [(0.0, (source,), source)]

    # Settle nodes by (cost, node sequence) so equal-cost ties are deterministic.
    while heap:
        d_u, key_u, u = heapq.heappop(heap)
        if done[u]:
            continue

        done[u] = True

        # Forwarding needs only the destination; the heap order already fixed its path.
        if target is not None and u == target:
            break

        for e in out_edges[u]:
            w = weight_of(e)
            if w is None:
                continue

            v = head[e]
            if done[v]:
                continue

            nd = d_u + w
            better = nd < dist[v] - TIE_TOL_S
            tie = False
            if not better and abs(nd - dist[v]) <= TIE_TOL_S:
                tie = key[v] is None or _sequence_less(key_u, v, key[v])

            if better or tie:
                dist[v] = nd
                key[v] = key_u + (v,)
                pred[v] = e
                pred_node[v] = u
                first[v] = e if u == source else first[u]
                heapq.heappush(heap, (nd, key[v], v))

    return SpfResult(source=source, dist=dist, first_edge=first, pred_edge=pred)


def _sequence_less(prefix: tuple, node: int, current: tuple) -> bool:
    """True when ``prefix + (node,)`` is lexicographically smaller than ``current``."""
    limit = min(len(prefix) + 1, len(current))
    for i in range(limit):
        left = node if i == len(prefix) else prefix[i]
        if left != current[i]:
            return left < current[i]

    return len(prefix) + 1 < len(current)

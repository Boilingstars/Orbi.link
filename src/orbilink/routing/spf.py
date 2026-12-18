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


def shortest_paths(source: int, n: int, out_edges: list, head: list, weight_of: Callable[[int], float | None]) -> SpfResult:
    dist = [math.inf] * n
    key: list = [None] * n
    first = [-1] * n
    pred = [-1] * n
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
        for e in out_edges[u]:
            w = weight_of(e)
            if w is None:
                continue

            v = head[e]
            if done[v]:
                continue

            nd = d_u + w
            nk = key_u + (v,)
            better = nd < dist[v] - TIE_TOL_S
            tie = not better and abs(nd - dist[v]) <= TIE_TOL_S and (key[v] is None or nk < key[v])
            if better or tie:
                dist[v] = nd
                key[v] = nk
                pred[v] = e
                first[v] = e if u == source else first[u]
                heapq.heappush(heap, (nd, nk, v))

    return SpfResult(source=source, dist=dist, first_edge=first, pred_edge=pred)

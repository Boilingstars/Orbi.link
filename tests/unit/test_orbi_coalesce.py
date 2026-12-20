"""Simultaneous Orbi.link weight timers become one message when coalesce is on."""

from __future__ import annotations

from orbilink.routing.orbilink import OrbiLinkProtocol
from orbilink.control.timers import TIMER_WEIGHT

from fakes import FLOODING, FakeView, capture_originations, orbilink_method
from orbilink.topology import PotentialGraph


def _protocol(coalesce: bool):
    graph = PotentialGraph(4, [(0, 1), (0, 2), (1, 3), (2, 3)], physical=False)
    view = FakeView(graph, 0)
    view.orbi_coalesce = coalesce
    protocol = OrbiLinkProtocol(view, orbilink_method(period_s=1.0), FLOODING)
    sent = capture_originations(protocol)
    protocol.on_init()
    return protocol, view, sent


def test_coalesce_joins_two_due_weight_timers():
    protocol, view, sent = _protocol(True)
    before = len(sent)
    view.t = 1.0
    protocol.on_timer((TIMER_WEIGHT, view.own_edges[0]))
    new = sent[before:]
    assert len(new) == 1
    assert len(new[0].entries) >= 2


def test_without_coalesce_one_timer_sends_one_edge():
    protocol, view, sent = _protocol(False)
    before = len(sent)
    view.t = 1.0
    protocol.on_timer((TIMER_WEIGHT, view.own_edges[0]))
    new = sent[before:]
    assert len(new) == 1
    assert {entry.edge for entry in new[0].entries} == {view.own_edges[0]}

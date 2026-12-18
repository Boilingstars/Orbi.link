"""Orbi.link owner and receiver rules on a fake node view.

Weights are binary fractions (0.25, 0.0625, ...) so threshold comparisons are exact.
Node 0 owns edge 0 (0 -> 1); edge 1 (1 -> 0) is a remote edge owned by node 1.
"""

from __future__ import annotations

import pytest

from orbilink.control.messages import MSG_ORBI, WEIGHT_ABSOLUTE, WEIGHT_NONE, WEIGHT_RESIDUAL, EdgeEntry, FloodMessage
from orbilink.orbit import SPEED_OF_LIGHT_M_S
from orbilink.routing.orbilink import OrbiLinkProtocol
from orbilink.topology import PotentialGraph

from fakes import FLOODING, FakeView, capture_originations, orbilink_method

THETA = 0.0625


def test_init_announces_live_link_with_its_residual():
    view, proto, sent = _owner(w=0.375)
    proto.on_init()
    assert _entries(sent) == [(0, WEIGHT_RESIDUAL, 0.125)]


def test_threshold_is_strict():
    view, proto, sent = _owner(w=0.375)
    proto.on_init()

    # |0.1875 - 0.125| equals theta: nothing is sent.
    _observe(view, proto, 0.5, w=0.4375)
    assert len(sent) == 1

    # Just above theta: the new residual goes out.
    _observe(view, proto, 1.0, w=0.4375 + 2**-10)
    assert _entries(sent[1:]) == [(0, WEIGHT_RESIDUAL, 0.1875 + 2**-10)]


def test_small_changes_accumulate_against_last_announced():
    view, proto, sent = _owner(w=0.25)
    proto.on_init()
    for t, w in ((0.5, 0.28125), (1.0, 0.3125)):
        _observe(view, proto, t, w=w)

    assert len(sent) == 1
    _observe(view, proto, 1.5, w=0.34375)
    assert _entries(sent[1:]) == [(0, WEIGHT_RESIDUAL, 0.09375)]


def test_refresh_after_period_without_change():
    view, proto, sent = _owner(w=0.25)
    proto.on_init()
    _observe(view, proto, 4.5, w=0.25)
    assert len(sent) == 1

    _observe(view, proto, 5.0, w=0.25)
    assert _entries(sent[1:]) == [(0, WEIGHT_RESIDUAL, 0.0)]


def test_failure_is_sent_at_once_without_weight():
    view, proto, sent = _owner(w=0.25)
    proto.on_init()
    _observe(view, proto, 0.7, up=False)
    assert _entries(sent[1:]) == [(-1, WEIGHT_NONE, 0.0)]

    # Recovery returns to da = 0 with a fresh residual.
    _observe(view, proto, 1.2, up=True, w=0.25)
    assert _entries(sent[2:]) == [(0, WEIGHT_RESIDUAL, 0.0)]


def test_unexpected_link_carries_absolute_weight():
    view, proto, sent = _owner(w=0.375)
    view.forecast.available[0] = False
    view.forecast.weights[0] = None
    proto.on_init()
    assert _entries(sent) == [(1, WEIGHT_ABSOLUTE, 0.375)]


def test_planned_switch_needs_no_message_and_resets_the_residual():
    view, proto, sent = _owner(w=0.375)
    proto.on_init()

    # The forecast closes the link and the link really goes: da stays 0.
    view.forecast.available[0] = False
    view.forecast.interval_ids[0] = 1
    _observe(view, proto, 1.0, up=False)
    assert len(sent) == 1

    # The next contact opens a new interval; the live link is announced again.
    view.forecast.available[0] = True
    view.forecast.interval_ids[0] = 2
    _observe(view, proto, 2.0, up=True, w=0.375)
    assert _entries(sent[1:]) == [(0, WEIGHT_RESIDUAL, 0.125)]
    assert sent[1].entries[0].interval_id == 2


def test_receiver_applies_residual():
    view, proto = _receiver()
    _receive(view, proto, seq=1, value=0.125)
    assert proto.estimate(1) == 0.375


def test_receiver_applies_failure():
    view, proto = _receiver()
    _receive(view, proto, seq=1, avail=-1, kind=WEIGHT_NONE)
    assert proto.estimate(1) is None


def test_receiver_clips_availability():
    view, proto = _receiver()
    _receive(view, proto, seq=1, avail=1, value=0.0)
    assert proto.estimate(1) == 0.25


def test_receiver_uses_absolute_weight_when_forecast_has_none():
    view, proto = _receiver()
    view.forecast.available[1] = False
    view.forecast.weights[1] = None
    assert proto.estimate(1) is None

    _receive(view, proto, seq=1, avail=1, kind=WEIGHT_ABSOLUTE, value=0.5)
    assert proto.estimate(1) == 0.5


def test_receiver_rejects_other_model_version():
    view, proto = _receiver()
    _receive(view, proto, seq=1, value=0.125, version=2)
    assert proto.estimate(1) == 0.25
    assert view.counts["orbi_incompatible_version"] == 1


def test_late_and_duplicate_messages_never_roll_back():
    view, proto = _receiver()
    _receive(view, proto, seq=5, value=0.125)
    _receive(view, proto, seq=4, value=0.0)
    _receive(view, proto, seq=5, value=0.5)
    assert proto.estimate(1) == 0.375

    # A restarted owner (new epoch) starts its sequence again and is accepted.
    _receive(view, proto, seq=1, epoch=1, value=0.0)
    assert proto.estimate(1) == 0.25


def test_record_expires_after_expiry_window():
    view, proto = _receiver()
    _receive(view, proto, seq=1, value=0.125)
    view.t = 15.0
    assert proto.estimate(1) == 0.375

    view.t = 15.01
    assert proto.estimate(1) == 0.25


def test_record_of_old_prediction_interval_is_ignored():
    view, proto = _receiver()
    _receive(view, proto, seq=1, avail=-1, kind=WEIGHT_NONE)
    view.forecast.interval_ids[1] = 1
    assert proto.estimate(1) == 0.25


def test_weight_is_clamped_to_propagation_floor():
    view, proto = _receiver()
    _receive(view, proto, seq=1, value=-0.5)
    assert proto.estimate(1) == pytest.approx(1.0e6 / SPEED_OF_LIGHT_M_S)
    assert view.counts["orbi_weight_clamped"] == 1


def test_own_link_comes_from_local_measurement():
    view, proto = _receiver()
    view.w[0] = 0.5
    msg = FloodMessage(MSG_ORBI, 1, 0, 1, 1, 64, 0.0, (EdgeEntry(0, -1, WEIGHT_NONE, 0, 0.0),))
    proto.on_control_message(msg, 1)
    assert proto.estimate(0) == 0.5


def _owner(w: float, theta: float = THETA):
    graph = PotentialGraph(2, [(0, 1)], physical=False)
    view = FakeView(graph, 0)
    view.w[0] = w
    proto = OrbiLinkProtocol(view, orbilink_method({"kind": "fixed", "theta_s": theta}), FLOODING)
    return view, proto, capture_originations(proto)


def _receiver():
    view, proto, _ = _owner(w=0.25)
    return view, proto


def _observe(view: FakeView, proto: OrbiLinkProtocol, t: float, up: bool = True, w: float | None = None) -> None:
    view.t = t
    view.up[0] = up
    if w is not None:
        view.w[0] = w

    proto.on_local_observation([0], "periodic")


def _receive(view: FakeView, proto: OrbiLinkProtocol, *, seq: int, avail: int = 0, kind: int = WEIGHT_RESIDUAL, value: float = 0.0,
             interval: int = 0, epoch: int = 0, version: int = 1) -> None:
    msg = FloodMessage(MSG_ORBI, 1, epoch, seq, version, 64, view.t, (EdgeEntry(1, avail, kind, interval, value),))
    proto.on_control_message(msg, 1)


def _entries(messages: list) -> list[tuple]:
    return [(e.avail, e.weight_kind, e.value) for msg in messages for e in msg.entries]

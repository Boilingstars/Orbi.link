"""Reliable flooding inside the full simulator on chain, tree, cycle and partitioned graphs."""

from __future__ import annotations

from dataclasses import replace

import pytest

from orbilink.control.messages import MSG_AVAIL, MSG_LSA, MSG_ORBI, EdgeEntry, FloodMessage, LsEntry
from orbilink.control.wire_format import deserialize, message_bits, serialize

TREE = [(0, 1), (1, 2), (1, 3), (3, 4)]
CHAIN4 = [(0, 1), (1, 2), (2, 3)]
RING6 = [(i, (i + 1) % 6) for i in range(6)]


def test_tree_needs_exactly_n_times_n_minus_one_copies(make_world, run_sim):
    world = make_world(5, TREE, 1e6)
    sim = run_sim(world, "B3_threshold", windows=(0.0, 2.0, 0.5))
    obs = sim.observer

    # Each of the 5 initial LSAs crosses each of the 4 tree links once, every copy is acknowledged.
    assert obs.tx_count["lsa"] == 5 * 4
    assert obs.tx_count["ack"] == 5 * 4
    assert obs.window["flood_duplicates"] == 0
    _assert_everyone_knows_the_truth(sim)


def test_cycle_duplicates_are_suppressed(make_world, run_sim):
    world = make_world(6, RING6, 1e6)
    sim = run_sim(world, "B3_threshold", windows=(0.0, 2.0, 0.5))
    obs = sim.observer

    # Per LSA: 2 copies from the author, one forward by each of the 5 others; 2 duplicates.
    assert obs.tx_count["lsa"] == 6 * 7
    assert obs.window["flood_duplicates"] == 6 * 2
    _assert_everyone_knows_the_truth(sim)


@pytest.mark.parametrize("hop_limit, reached", [(1, 1), (2, 2), (64, 3)])
def test_hop_limit_bounds_the_flood(make_world, make_sim, hop_limit, reached):
    world = make_world(4, CHAIN4, 1e6)
    sim = make_sim(world, "B3_threshold", windows=(0.0, 5.0, 0.5))
    sim.start()
    sim.advance(until=1.5)

    # A foreign-type update from node 0 that B3 ignores but still floods.
    msg = FloodMessage(MSG_AVAIL, 0, 0, 999, 1, 0, sim.t, (EdgeEntry(0, 1, 0, 0, 0.0),))
    sim.protocols[0].flooder.originate(msg, hop_limit)
    sim.advance(until=2.5)
    assert sim.observer.control_rx["avail"] == reached


def test_lost_copy_is_retransmitted_then_abandoned(make_world, run_sim):
    world = make_world(3, [(0, 1), (1, 2)], 1e6)

    # Link 0 breaks while the first LSAs are in flight; the owner knows only after 0.3 s.
    sim = run_sim(world, "B3_threshold", isl_failures=[(0.001, 5.0, 0)], windows=(0.0, 3.0, 0.5))
    w = sim.observer.window
    assert w["flood_retransmissions"] >= 1
    assert w["flood_abandoned_link_down"] >= 1


def test_retries_run_out_on_a_silent_dead_link(make_world, run_sim, sim_cfg):
    world = make_world(3, [(0, 1), (1, 2)], 1e6)
    slow = replace(sim_cfg, detect_down_delay_s=10.0)
    sim = run_sim(world, "B3_threshold", isl_failures=[(0.001, 20.0, 0)], sim=slow, windows=(0.0, 3.0, 0.5))
    w = sim.observer.window
    assert w["flood_retransmissions"] >= 3
    assert w["flood_lost_updates"] >= 1


@pytest.mark.parametrize("method", ["B3_threshold", "B5", "O1"])
def test_partition_heals_and_state_resynchronises(make_world, run_sim, method):
    world = make_world(4, CHAIN4, 1e6)

    # Link 1-2 splits the chain for 5 s; after the merge everyone agrees with the truth.
    sim = run_sim(world, method, isl_failures=[(1.0, 6.0, 1)], windows=(0.5, 8.0, 1.0))
    _assert_everyone_knows_the_truth(sim)


def test_wire_sizes_match_the_documented_layout():
    orbi = FloodMessage(MSG_ORBI, 3, 0, 1, 1, 64, 0.0, (EdgeEntry(5, -1, 0, 2, 0.0),))
    lsa = FloodMessage(MSG_LSA, 3, 0, 1, 1, 64, 0.0, (LsEntry(5, True, 0.01), LsEntry(6, True, 0.02)))
    assert len(serialize(orbi)) == 45
    assert len(serialize(lsa)) == 8 + 24 + 2 * 9
    assert message_bits(lsa, "rfc_like") > message_bits(lsa, "abstract")


def test_wire_round_trip_and_crc():
    msg = FloodMessage(MSG_ORBI, 3, 2, 17, 1, 9, 12.5, (EdgeEntry(5, 1, 2, 4, 0.125),))
    blob = serialize(msg)
    back = deserialize(blob)
    assert (back.author, back.epoch, back.seq, back.hop_limit, back.entries) == (3, 2, 17, 9, msg.entries)

    broken = bytearray(blob)
    broken[10] ^= 0xFF
    with pytest.raises(ValueError):
        deserialize(bytes(broken))


def _assert_everyone_knows_the_truth(sim) -> None:
    graph, truth = sim.graph, sim.truth
    for node, proto in enumerate(sim.protocols):
        for e in range(graph.num_edges):
            assert (proto.estimate(e) is not None) == truth.up[e], (node, e)

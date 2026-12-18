"""Event order, the per-ISL FIFO and the delay of single packets."""

from __future__ import annotations

from dataclasses import replace

import pytest

from orbilink.config import ScenarioConfig
from orbilink.events import Ev, EventQueue
from orbilink.orbit import SPEED_OF_LIGHT_M_S
from orbilink.packets import ControlPacket, DataPacket
from orbilink.queues import LinkTransmitter

DISTANCE_M = 1.0e6


def test_simultaneous_events_follow_priority_then_insertion():
    q = EventQueue()
    q.push(1.0, Ev.GENERATE, "gen")
    q.push(1.0, Ev.ARRIVE, "arrive-1")
    q.push(1.0, Ev.LINK_FAIL, "fail")
    q.push(1.0, Ev.ARRIVE, "arrive-2")
    q.push(0.5, Ev.END, "early")
    order = [q.pop()[4] for _ in range(len(q))]
    assert order == ["early", "fail", "arrive-1", "arrive-2", "gen"]


def test_dispatch_stops_at_until_and_resumes():
    q = EventQueue()
    seen = []
    clock = type("Clock", (), {"running": True, "t": 0.0})()
    handlers = [lambda a, b, c: seen.append(a)] * len(Ev)
    for t in (1.0, 2.0, 3.0):
        q.push(t, Ev.TIMER, t)

    q.dispatch(handlers, clock, until=2.0)
    assert seen == [1.0, 2.0]
    q.dispatch(handlers, clock)
    assert seen == [1.0, 2.0, 3.0]


def test_fifo_and_drop_tail():
    tx = LinkTransmitter(0, buffer_bits=3000)
    packets = [DataPacket(i, 0, 1, 1000, 800, 0.0, 64) for i in range(4)]
    accepted = [tx.offer(p, control_priority=False) for p in packets]
    assert accepted == [True, True, True, False]
    assert [tx.pop().pid for _ in range(3)] == [0, 1, 2]
    assert tx.pop() is None


def test_control_shares_fifo_unless_priority():
    tx = LinkTransmitter(0, buffer_bits=10_000)
    data = DataPacket(0, 0, 1, 1000, 800, 0.0, 64)
    ctrl = ControlPacket("flood", None, 400, "lsa")
    tx.offer(data, control_priority=False)
    tx.offer(ctrl, control_priority=False)
    assert tx.pop() is data

    tx.offer(data, control_priority=True)
    tx.offer(ctrl, control_priority=True)
    assert tx.pop() is ctrl


def test_backlog_counts_remaining_bits_on_air():
    tx = LinkTransmitter(0, buffer_bits=10_000)
    tx.busy, tx.rate, tx.end_t = True, 1000.0, 2.0
    tx.offer(DataPacket(0, 0, 1, 500, 400, 0.0, 64), control_priority=False)
    assert tx.backlog_bits(1.5) == pytest.approx(500 + 500)


def test_single_packet_delay_is_analytic(make_world, run_sim):
    world = make_world(2, [(0, 1)], DISTANCE_M)
    sim = run_sim(world, "B7", packets=[(1.5, 0, 1)])
    r = sim.observer.result
    assert r["delivered"] == 1
    assert r["delay_mean_ms"] == pytest.approx(1e3 * _hop_delay(sim), rel=1e-9)


def test_second_packet_waits_one_serialization(make_world, run_sim):
    world = make_world(2, [(0, 1)], DISTANCE_M)
    sim = run_sim(world, "B7", packets=[(1.5, 0, 1), (1.5, 0, 1)])
    ser = sim.data_bits / sim.truth.capacity[0]
    assert sim.observer.result["delay_mean_ms"] == pytest.approx(1e3 * (_hop_delay(sim) + ser / 2), rel=1e-9)
    assert sim.observer.result["delay_max_ms"] == pytest.approx(1e3 * (_hop_delay(sim) + ser), rel=1e-9)


def test_buffer_overflow_is_a_loss(make_world, run_sim):
    world = make_world(2, [(0, 1)], DISTANCE_M)
    small = replace(_scenario(2), buffer_bytes=3000)
    sim = run_sim(world, "B7", packets=[(1.5, 0, 1)] * 5, scenario=small)
    r = sim.observer.result

    # One packet goes straight on the air, two fit the 3000-byte buffer.
    assert r["delivered"] == 3
    assert r["lost_buffer_overflow"] == 2


def test_ttl_expiry(make_world, run_sim, sim_cfg):
    world = make_world(4, [(0, 1), (1, 2), (2, 3)], DISTANCE_M)
    sim = run_sim(world, "B7", packets=[(1.5, 0, 3), (1.6, 0, 2)], sim=replace(sim_cfg, ttl_hops=2))
    assert sim.observer.result["lost_ttl"] == 1
    assert sim.observer.result["delivered"] == 1


def test_break_during_flight_loses_the_packet(make_world, run_sim):
    world = make_world(2, [(0, 1)], DISTANCE_M)
    sim = run_sim(world, "B4", packets=[(1.5, 0, 1)], isl_failures=[(1.5005, 3.0, 0)])
    assert sim.observer.result["lost_link_break"] == 1


def test_undetected_dead_link_burns_air_time(make_world, run_sim):
    world = make_world(2, [(0, 1)], DISTANCE_M)
    sim = run_sim(world, "B4", packets=[(1.1, 0, 1)], isl_failures=[(1.0, 3.0, 0)])
    r = sim.observer.result
    assert r["lost_link_down"] == 1
    assert r["attempted_bits_dead_link"] >= sim.data_bits


def test_after_detection_there_is_no_route(make_world, run_sim):
    world = make_world(2, [(0, 1)], DISTANCE_M)
    sim = run_sim(world, "B4", packets=[(1.4, 0, 1)], isl_failures=[(1.0, 3.0, 0)])
    assert sim.observer.result["lost_no_route"] == 1


def test_control_and_payload_share_the_queue(make_world, run_sim):
    world = make_world(2, [(0, 1)], DISTANCE_M)

    # The initial LSA leaves at t = 0; a payload packet born then waits for it.
    sim = run_sim(world, "B3_threshold", packets=[(0.0, 0, 1)], windows=(0.0, 1.0, 0.5))
    lsa_bits = sim.observer.tx_bits["lsa"] / max(1, sim.observer.tx_count["lsa"])
    wait = lsa_bits / sim.truth.capacity[0]
    assert sim.observer.result["delay_mean_ms"] == pytest.approx(1e3 * (_hop_delay(sim) + wait), rel=1e-9)


def test_cohort_conservation(make_world, run_sim):
    world = make_world(4, [(0, 1), (1, 3), (0, 2), (2, 3)], DISTANCE_M)
    packets = [(1.0 + 0.01 * i, i % 4, (i + 1 + i // 4) % 4) for i in range(200)]
    packets = [p for p in packets if p[1] != p[2]]
    sim = run_sim(world, "B3_threshold", packets=packets, isl_failures=[(2.0, 3.0, 1)])
    r = sim.observer.result
    assert r["generated"] == len(packets)
    assert r["delivered"] + r["lost"] + r["unfinished"] == r["generated"]
    assert r["conservation_ok"]


def _hop_delay(sim) -> float:
    return sim.data_bits / sim.truth.capacity[0] + DISTANCE_M / SPEED_OF_LIGHT_M_S + sim.processing_s


def _scenario(n: int) -> ScenarioConfig:
    return ScenarioConfig(id="fixture", n=n, dynamic=False, rho=0.0)

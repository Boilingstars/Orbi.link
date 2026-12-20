"""Routing queue EMA, reset rules and raw default."""

from __future__ import annotations

import math
from dataclasses import replace

from orbilink.routing.weights import link_weight


def test_raw_mode_keeps_measured_weight_on_real_queue(make_world, make_sim, sim_cfg):
    world = make_world(4, [(0, 1), (1, 2), (2, 3), (3, 0)])
    sim = make_sim(world, "B4", packets=[(0.2, 0, 2)], sim=replace(sim_cfg, queue_estimate="raw"))
    sim.start()
    e = world.graph.out_edges[0][0]
    sim._measure(e)
    raw = sim.measured_w[e]
    q = sim.tx[e].backlog_bits(sim.t)
    expect = link_weight(sim.truth.distance[e], sim.truth.capacity[e], sim.packet_bits_ref, q, sim.processing_s)
    assert raw == expect


def test_ema_first_sample_equals_raw_and_same_time_does_not_advance(make_world, make_sim, sim_cfg):
    world = make_world(4, [(0, 1), (1, 2), (2, 3), (3, 0)])
    cfg = replace(sim_cfg, queue_estimate="ema", queue_ema_tau_s=1.0)
    sim = make_sim(world, "B4", packets=[], sim=cfg)
    sim.start()
    e = world.graph.out_edges[0][0]
    first = sim.queue_hat[e]
    t0 = sim.queue_hat_t[e]
    sim._measure(e)
    assert sim.queue_hat_t[e] == t0
    assert sim.queue_hat[e] == first


def test_ema_moves_toward_new_queue_and_resets_on_detect(make_world, make_sim, sim_cfg):
    world = make_world(4, [(0, 1), (1, 2), (2, 3), (3, 0)])
    cfg = replace(sim_cfg, queue_estimate="ema", queue_ema_tau_s=1.0)
    sim = make_sim(world, "B4", packets=[], sim=cfg)
    sim.start()
    e = world.graph.out_edges[0][0]
    sim.queue_hat[e] = 0.0
    sim.queue_hat_t[e] = sim.t
    sim.t = sim.t + 1.0
    sim.tx[e].queued_bits = 8000.0
    sim._measure(e)
    alpha = 1.0 - math.exp(-1.0)
    assert abs(sim.queue_hat[e] - alpha * sim.tx[e].backlog_bits(sim.t)) < 1e-6

    sim._reset_queue_hat(e)
    assert sim.queue_hat_t[e] is None
    sim._measure(e)
    assert sim.queue_hat[e] == sim.tx[e].backlog_bits(sim.t)


def test_oracle_true_weight_ignores_ema(make_world, make_sim, sim_cfg):
    world = make_world(4, [(0, 1), (1, 2), (2, 3), (3, 0)])
    cfg = replace(sim_cfg, queue_estimate="ema", queue_ema_tau_s=1.0)
    sim = make_sim(world, "B7", packets=[], sim=cfg)
    sim.start()
    e = world.graph.out_edges[0][0]
    sim.tx[e].queued_bits = 4000.0
    sim.queue_hat[e] = 0.0
    true_w = sim.true_weights()[e]
    raw = link_weight(sim.truth.distance[e], sim.truth.capacity[e], sim.packet_bits_ref, sim.tx[e].backlog_bits(sim.t), sim.processing_s)
    assert abs(true_w - raw) < 1e-12

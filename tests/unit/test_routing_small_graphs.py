"""The one weight and the one Dijkstra on hand-checked graphs."""

from __future__ import annotations

import math

import numpy as np
import pytest

from orbilink.control.wire_format import data_packet_bits
from orbilink.orbit import SPEED_OF_LIGHT_M_S
from orbilink.routing.spf import shortest_paths
from orbilink.routing.weights import link_weight
from orbilink.topology import Forecast, PotentialGraph, TrueNetwork

SQUARE = [(0, 1), (1, 3), (0, 2), (2, 3)]


def test_weight_is_propagation_plus_serialization_plus_processing():
    w = link_weight(1.0e6, 1.0e7, 11424, 0.0, 1.0e-4)
    assert w == pytest.approx(1.0e6 / SPEED_OF_LIGHT_M_S + 11424 / 1.0e7 + 1.0e-4, rel=1e-15)


def test_queue_adds_its_drain_time():
    assert link_weight(1.0e6, 1.0e7, 1000, 9000.0, 0.0) - link_weight(1.0e6, 1.0e7, 1000, 0.0, 0.0) == pytest.approx(9000 / 1.0e7)


def test_zero_capacity_has_no_weight():
    assert math.isnan(link_weight(1.0e6, 0.0, 1000))
    assert np.isnan(link_weight(np.array([1.0e6, 1.0e6]), np.array([1.0e7, 0.0]), 1000)).tolist() == [False, True]


def test_two_nodes_analytic():
    graph = PotentialGraph(2, [(0, 1)], physical=False)
    tree = shortest_paths(0, 2, graph.out_edges, graph.head, {0: 0.004, 1: 0.004}.get)
    assert tree.dist[1] == 0.004
    assert tree.path_edges(1, graph.tail) == [0]


def test_square_picks_cheaper_side():
    graph = PotentialGraph(4, SQUARE, physical=False)
    weights = _symmetric(graph, {(0, 1): 2.0, (1, 3): 2.0, (0, 2): 1.0, (2, 3): 1.5})
    tree = shortest_paths(0, 4, graph.out_edges, graph.head, weights.get)
    assert tree.path_edges(3, graph.tail) == [graph.edge(0, 2), graph.edge(2, 3)]
    assert tree.dist[3] == pytest.approx(2.5)


def test_equal_cost_tie_goes_to_smaller_next_hop():
    graph = PotentialGraph(4, SQUARE, physical=False)
    weights = _symmetric(graph, {(0, 1): 1.0, (1, 3): 1.0, (0, 2): 1.0, (2, 3): 1.0})
    tree = shortest_paths(0, 4, graph.out_edges, graph.head, weights.get)
    assert tree.first_edge[3] == graph.edge(0, 1)


def test_directed_weights_give_different_paths_each_way():
    graph = PotentialGraph(4, SQUARE, physical=False)
    weights = _symmetric(graph, {(0, 1): 1.0, (1, 3): 1.0, (0, 2): 1.0, (2, 3): 1.0})
    weights[graph.edge(3, 1)] = 5.0
    back = shortest_paths(3, 4, graph.out_edges, graph.head, weights.get)
    assert back.first_edge[0] == graph.edge(3, 2)
    assert shortest_paths(0, 4, graph.out_edges, graph.head, weights.get).first_edge[3] == graph.edge(0, 1)


def test_unreachable_has_no_path_and_no_sentinel():
    graph = PotentialGraph(4, SQUARE, physical=False)
    weights = _symmetric(graph, {(0, 1): 1.0, (1, 3): None, (0, 2): 1.0, (2, 3): None})
    tree = shortest_paths(0, 4, graph.out_edges, graph.head, weights.get)
    assert not tree.reachable(3)
    assert tree.path_edges(3, graph.tail) is None
    assert math.isinf(tree.dist[3])


def test_queue_moves_the_route():
    graph = PotentialGraph(4, SQUARE, physical=False)
    base = {(0, 1): 1e6, (1, 3): 1e6, (0, 2): 1e6, (2, 3): 1e6}
    weights = {e: link_weight(base[_pair(graph, e)], 1.0e7, 11424, 0.0, 1e-4) for e in range(graph.num_edges)}
    assert shortest_paths(0, 4, graph.out_edges, graph.head, weights.get).first_edge[3] == graph.edge(0, 1)

    # A long queue on 0 -> 1 sends the traffic around through node 2.
    weights[graph.edge(0, 1)] = link_weight(1e6, 1.0e7, 11424, 5e5, 1e-4)
    assert shortest_paths(0, 4, graph.out_edges, graph.head, weights.get).first_edge[3] == graph.edge(0, 2)


def test_ring_of_eight_opposite_node():
    pairs = [(i, (i + 1) % 8) for i in range(8)]
    graph = PotentialGraph(8, pairs, physical=False)
    tree = shortest_paths(0, 8, graph.out_edges, graph.head, lambda e: 0.01)
    assert tree.dist[4] == pytest.approx(0.04)
    assert len(tree.path_edges(4, graph.tail)) == 4


def test_forecast_equals_truth_without_errors(make_world, sim_cfg):
    world = make_world(4, SQUARE, [1.0e6, 2.0e6, 1.5e6, 3.0e6])
    bits = data_packet_bits(sim_cfg.payload_bytes, sim_cfg.framing_profile)
    tau = world.radio.cfg.processing_delay_s
    forecast = Forecast(world.graph, world.catalog, world.radio, 1.0, bits, tau)
    truth = TrueNetwork(world.graph, world.catalog, world.radio, 1.0)
    forecast.advance(0.0)
    truth.update_geometry(0.0)

    # Same availability and the same weight formula with q = 0.
    assert forecast.available == truth.up
    for e in range(world.graph.num_edges):
        assert forecast.weight(e) == link_weight(truth.distance[e], truth.capacity[e], bits, 0.0, tau)


def _symmetric(graph: PotentialGraph, by_pair: dict) -> dict:
    weights = {}
    for (u, v), w in by_pair.items():
        weights[graph.edge(u, v)] = w
        weights[graph.edge(v, u)] = w

    return weights


def _pair(graph: PotentialGraph, e: int) -> tuple[int, int]:
    u, v = graph.tail[e], graph.head[e]
    return (u, v) if (u, v) in {(0, 1), (1, 3), (0, 2), (2, 3)} else (v, u)

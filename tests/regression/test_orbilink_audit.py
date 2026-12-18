"""Regression cases for Boilingstars/Orbi.link at 0e1f9b9.

To run, place this file under tests/regression/ in a working copy and use
python -m pytest -v tests/regression/test_orbilink_audit.py
These checks assert the desired behaviour. Failures on the reviewed commit
are intentional. They use the repository's own test fixtures and fake view.
"""
from dataclasses import replace
import numpy as np
from conftest import CONFIGS
from fakes import FLOODING, FakeView, orbilink_method
from orbilink.config import load_constellations
from orbilink.constellation import Constellation
from orbilink.control.messages import WEIGHT_NONE
from orbilink.routing.lofi import LofiProtocol
from orbilink.routing.orbilink import OrbiLinkProtocol
from orbilink.routing.spf import shortest_paths
from orbilink.topology import PotentialGraph, graph_statistics


def test_distinct_spacecraft_positions_at_epoch():
    shell = Constellation(load_constellations(CONFIGS / "constellations.yaml")[48])
    xyz = shell.propagator().positions(0)
    i, j = np.triu_indices(48, 1)
    # A numerical coincidence tolerance, not an operational separation limit.
    d = np.linalg.norm(xyz[i] - xyz[j], axis=1)
    assert d.min() > 1e-5, list(zip(i[d < 1e-5].tolist(), j[d < 1e-5].tolist()))


def test_sample_is_not_partition(make_sim, make_world):
    n = 256
    world = make_world(n, [(i, (i + 1) % n) for i in range(n)])
    sim = make_sim(world, "B4", windows=(1, 3, 1), isl_failures=[(1.1, 2.4, 0)])
    sim.start()
    sim.advance(1.2)
    assert graph_statistics(n, sim.truth.up, sim.graph)["strong_components"] == 1
    sim.advance()
    sim.finish()
    assert sim.observer.result["convergence_partitioning_events"] == 0


def test_terminal_deadline(make_world, make_sim, sim_cfg):
    sim = make_sim(make_world(2, [(0, 1)]), "B4", packets=[(0.1, 0, 1)],
                   sim=replace(sim_cfg, max_packet_age_s=0.001), windows=(0, 1, 1))
    sim.run()
    r = sim.observer.result
    assert (r["delivered"], r["lost_max_age"]) == (0, 1), r["delay_max_ms"]


def test_instantaneous_oracle(make_world, make_sim):
    w = make_world(4, [(0, 1), (1, 3), (0, 2), (2, 3)])
    sim = make_sim(w, "B7", packets=[(0.1, 0, 3)] * 40, windows=(0, 1, 1))
    sim.start()
    sim.advance(0.1001)
    tree = shortest_paths(0, 4, w.graph.out_edges, w.graph.head, sim.true_weights().__getitem__)
    assert sim.protocols[0].next_hop(3) == tree.first_edge[3]


def test_retry_cannot_be_left_pending_without_timer():
    view = FakeView(PotentialGraph(2, [(0, 1)], physical=False), 0)
    p = OrbiLinkProtocol(view, orbilink_method(), FLOODING)
    p.on_init()
    key = next(k for k in view.timers if k[0] == "rtx")
    view.t = view.timers.pop(key)
    # The outgoing FIFO is full exactly on the retransmission attempt.
    view.send_control = lambda edge, packet: False
    p.on_timer(key)
    assert p.flooder.pending_count() == 0 or key in view.timers


def test_lofi_does_not_send_weight_globally_on_recovery(protocols):
    view = FakeView(PotentialGraph(3, [(0, 1), (0, 2)], physical=False), 0)
    p = LofiProtocol(view, protocols.method("B6"), FLOODING)
    sent = []
    p.flooder.originate = lambda msg, hop_limit=None: sent.append((msg, hop_limit))
    p.on_init()
    e = view.own_edges[0]
    view.t = 1.0
    view.up[e] = False
    p.on_local_observation([e], "detect")
    sent.clear()
    view.t = 2.0
    view.up[e] = True
    view.w[e] += 0.02
    p.on_local_observation([e], "detect")
    assert sent
    assert all(limit is not None and limit <= 2 for msg, limit in sent
               for item in msg.entries if item.weight_kind != WEIGHT_NONE)


def test_trackers_released_after_convergence(make_world, make_sim, sim_cfg):
    w = make_world(4, [(0, 1), (1, 2), (2, 3), (3, 0)])
    sim = make_sim(w, "B7", sim=replace(sim_cfg, convergence_max_active=2),
                   windows=(1, 4, 1), isl_failures=[(1.1, 1.9, 0), (2.5, 3.4, 2)])
    sim.run()
    r = sim.observer.result
    # Two distinct undirected links, each down and up, two directions each.
    assert r["unplanned_link_changes"] == 8
    assert r["convergence_events"] == 8


def test_undetected_missing_packet_is_not_conservation(make_world, make_sim):
    sim = make_sim(make_world(2, [(0, 1)]), "B4", packets=[(0.1, 0, 1)], windows=(0, 1, 1))
    # Fault injection: remove the packet at the application boundary without a terminal record.
    sim.observer.on_delivered = lambda packet, t: None
    sim.run()
    assert not sim.observer.result["conservation_ok"]

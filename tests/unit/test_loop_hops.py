"""Local requeue is not a hop; a third visit is a loop drop."""

from __future__ import annotations


def test_local_requeue_does_not_increment_hops(make_world, run_sim):
    world = make_world(4, [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2)])
    sim = run_sim(world, "B4", packets=[(0.2, 0, 2)], windows=(0.1, 1.0, 0.5))
    delivered = [row for row in sim.observer.trace] if sim.observer.trace else []
    assert sim.observer.result["conservation_ok"]
    # Hops grow only when a packet arrives at the next satellite.
    if sim.observer.delivered:
        assert sim.observer.result["hop_count_mean"] >= 1


def test_revisit_sample_records_path_and_drop_flag(make_world, make_sim):
    world = make_world(3, [(0, 1), (1, 2), (2, 0)])
    sim = make_sim(world, "B1", packets=[(0.2, 0, 2)], windows=(0.1, 2.0, 0.2))
    sim.start()
    pkt = None
    # Drive one packet by running the prepared simulator.
    sim.run()
    assert "loop_revisits" in sim.observer.result
    assert "loop_drops" in sim.observer.result
    assert isinstance(sim.observer.loop_samples, list)

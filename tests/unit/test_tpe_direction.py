"""TPE minimises a known constrained objective and proposes new points after startup."""

from __future__ import annotations

import optuna


def test_tpe_finds_the_feasible_minimum_and_keeps_proposing():
    def objective(trial: optuna.Trial) -> float:
        x = trial.suggest_float("x", 0.0, 1.0)
        y = trial.suggest_float("y", 0.0, 1.0)
        trial.set_constraint("budget", x + y - 0.4)
        return (x - 0.2) ** 2 + (y - 0.2) ** 2

    sampler = optuna.samplers.TPESampler(seed=7, n_startup_trials=4)
    study = optuna.create_study(direction="minimize", sampler=sampler)
    study.optimize(objective, n_trials=12)
    seen = {(round(t.params["x"], 6), round(t.params["y"], 6)) for t in study.trials}
    feasible = [t for t in study.trials if t.constraints["budget"] <= 0.0]
    assert len(seen) == len(study.trials)
    assert feasible
    best = min(feasible, key=lambda t: t.value)
    assert best.params["x"] + best.params["y"] <= 0.4 + 1e-9
    assert best.value < 0.05

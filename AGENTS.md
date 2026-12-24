# Working in this repository

## How to write it

Open a file on the thing a reader came for. The class, then its main methods, then the private functions those methods call. A helper does not sit above the class it serves.

Inside a function, a blank line separates steps. A short comment on the line above says what that step does: what is computed, what is updated, where it is written. Do not comment a one-line function, and do not restate the syntax.

Separate `if`s are separate blocks. Two `if`s in a row have a blank line between them. `elif` and `else` stay on that same condition. A comment belongs to the `if` under it, so the blank line goes above the comment:

```python
if job is None:
    return False, "unknown_job"

if not self.available(k):
    return False, "satellite_unavailable"
```

One implementation. Call it. A report, a horizon walk, a hyperparameter list, and an episode loop each live in one place. A new reward term goes on the reward that already exists. A new decoder does not sit beside the old one.

Names and feature indices that other files already use stay as they are. A style edit does not change a mask, a reward number, or a tensor column.

Code, names and comments are in English. `README.md`, `results/README.md`, `summary.md` and other reports are in Russian.

## Project layout

```text
src/orbilink/      the package (see README.md, "Модули")
  routing/         one file per method, the one weight (weights.py) and the one Dijkstra (spf.py)
  control/         messages, byte-exact wire format, the one reliable flooding, LSDBs, timer keys
configs/           every number the simulator uses; strict YAML, unknown keys are errors
  experiments/     one YAML per campaign, profiles smoke and full
tests/
  unit/ integration/ regression/   default pytest
  perf/                            explicit only, not in testpaths
  conftest.py, fakes.py            shared fixtures and the fake NodeView
results/           run outputs, git-ignored except results/README.md
  final/           article archive: tables, plot.py, and plots/
  runs/            every new campaign, labelled by experiment, code word, date and time
```

## Results

`results/final/` holds the full experiment history, not only the rows drawn on the current article figures. Each `results/final/experimentN/` keeps `results.csv` (and any extra `results_*.csv` slices), seed-level `runs.csv` when those runs still exist, `plot.py`, and a `plots/` folder for the figures. Columns `campaign`, `variant`, and `chart` mark the source campaign, the parameter set, and whether a row belongs to the current chart subset. Extra loads, thresholds, seeds, constellation sizes, and scenarios stay in the same tables so they can be plotted or analysed later.

Any new run writes under `results/runs/`. The directory name is `<experiment>_<code>_<YYYYMMDD>_<HHMMSS>`, for example `exp3_n96adapt_20261224_205500`. Pass the code word with `--code`. `--resume` continues the latest directory with the same experiment and code word. After the useful tables are copied into `results/final/`, the labelled run directory can be removed.

Exp6 remains in the simulator, but its calibration path still needs further work before it is treated as a finished article series.

## Where a change goes

- A constant or a parameter goes into `configs/*.yaml` and its dataclass in `config.py`, not into code.
- A new method is a class in `routing/` registered in `routing/__init__.py`, with its parameters in `configs/protocols.yaml`. It sees the network only through `NodeView`; it never imports `TrueNetwork`, the simulator or the observer.
- A new message type goes into `control/messages.py` and `control/wire_format.py`; packet sizes always come from `len(serialize(...))`.
- Any distribution of state uses `control/flooding.py`. Any path uses `routing/spf.py`. Any link cost uses `routing/weights.py`.
- A new metric goes into `MetricObserver` in `metrics.py`, with an `na_reasons` entry when it does not apply, and into `results/README.md`.
- A new experiment is a YAML in `configs/experiments/`; seeds must stay inside their stage range in `configs/seeds.yaml`.
- Output paths come from `--out`; no absolute paths in code. New campaigns land in `results/runs/<experiment>_<code>_<date>_<time>/`.

## What must not change silently

- Edge ids: directed edge `2*l` is `u -> v` of link `l`, `2*l + 1` is `v -> u`; the tail owns the edge.
- RNG streams in `tape.py` and `metrics.py` (traffic 1, orbit 2, interference 3, failures 4, protocol 5, observer 6, metric snapshots 18). A new random draw gets a new stream; reusing one changes every tape.
- Event priorities in `events.py`, loss reasons in `packets.py`, column names in `runs.csv` and the `inf`/`NA`/`null` rules.
- The wire layout: one Orbi.link record of one ISL is 45 bytes in the `abstract` profile.
- `NodeView` raises `PermissionError` on any edge the node does not own; only `OracleView` (B7) sees the truth.

Any edit under `src/` changes the source hash and therefore every `run_id`. Old run directories stay on disk and drop out of the tables; rerun with `--resume` into the same `--out`.

## Tests

The default run collects `tests/unit`, `tests/integration` and `tests/regression`:

```bash
py -3 -m pytest -q
```

Run one file or one case while working, then the default run before handing over:

```bash
py -3 -m pytest -q tests/unit/test_queues_events.py
py -3 -m pytest -q tests/integration/test_flooding.py -k tree
```

| File | What it guards | Run it when you touch |
|---|---|---|
| `unit/test_orbit_geometry.py` | Kepler period and radius, determinism, in-plane chord, mutual neighbour rule with degree ≤ 4, adjacent-plane links, line of sight, range, smoke validation of N=16, SGP4 adapter (skipped without `sgp4`) | `orbit.py`, `constellation.py`, `topology.py` geometry, `configs/constellations.yaml` |
| `unit/test_rf_link.py` | free-space SNR against an independent formula, `1/d²`, SINR with interference, Shannon rate with efficiency and cap, threshold, `nominal_capped`, noise counted once, Doppler | `rf_channel.py`, radio YAML |
| `unit/test_routing_small_graphs.py` | the weight formula, queue term, undefined weight at `C = 0`, Dijkstra on 2/4/8 nodes, tie-break, directed weights, unreachable without sentinel, forecast equals truth without errors | `routing/weights.py`, `routing/spf.py`, `Forecast`, `TrueNetwork` |
| `unit/test_queues_events.py` | event priority order, `dispatch(until)`, FIFO and drop-tail, control priority mode, backlog, analytic one-hop delay, FIFO wait, buffer overflow, TTL, break in flight, undetected dead link, no route after detection, control and payload in one queue, cohort conservation | `events.py`, `queues.py`, `packets.py`, `simulator.py` |
| `unit/test_orbilink_residuals.py` | owner rules (strict theta, accumulation, refresh, failure, absolute weight, planned switch) and receiver rules (residual, clip, version, stale and duplicate messages, epochs, expiry, prediction interval, floor clamp, own link first) on a fake view | `routing/orbilink.py`, `control/lsdb.py` |
| `unit/test_adaptive_threshold.py` | O2 formula and bounds, monotonicity, zero coefficients equal O1, invalid parameters, EMA of local features, availability never delayed, no access beyond the local view | `AdaptiveThreshold`, O2 parameters |
| `unit/test_metrics_trace.py` | PDR/PLR/unfinished, jitter, stretch 1 for the Oracle, `inf` stretch on a dead path, unreachable pairs out of the denominator, per-hop control bits, NA convergence, convergence after the flood, reservoir, CI and `inf` runs, JSON without NaN/Inf | `metrics.py`, `provenance.to_jsonable` |
| `integration/test_flooding.py` | exactly `N(N−1)` copies on a tree, duplicate suppression on a cycle, hop limit, retransmission, abandon and lost update, resynchronisation after a partition for B3/B5/O1, wire sizes, round trip and CRC | `control/flooding.py`, `control/wire_format.py`, any flooding method |
| `integration/test_reproducibility.py` | same seed gives identical metrics and events, one tape for all methods, same offered traffic, `PermissionError` on remote reads, perfect information gives the Oracle route | the simulator loop, `tape.py`, `node.py`, any protocol |
| `integration/test_pipeline_smoke.py` | a tiny campaign writes every artifact, one tape per scenario, `--resume`, `--dry-run`, full series refuse a missing or smoke-only frozen file, a short run on every constellation size | `experiments.py`, `cli.py`, configs layout |
| `regression/test_method_differences.py` | B1 ≠ B2, B8 detects faster than B5, O1 learns a remote failure and B4 does not, O2 with zero coefficients equals O1, halving the orbit step keeps results | any protocol, detection delays, orbit step |
| `regression/test_orbilink_audit.py` | distinct N=48 positions, partition is not the observer sample, delivery deadline, instantaneous B7, a refused flood retry is not left pending, LoFi weight stays inside its hop limit, trackers free their slot at 100%, a vanished packet fails conservation | the audit fixes: constellation, metrics, oracle, flooding, B6 |
| `perf/test_profile_sizes.py` | events per second, wall-clock and peak RSS of short runs on N = 256/512/1024 for B3, O1, O2; prints the numbers | performance work, before trusting `--dry-run` estimates on new hardware |

```bash
py -3 -m pytest -q tests/perf -s
```

Tests never start a campaign. Do not start a full campaign to confirm a refactor: the default tests plus, when the step itself changed, one smoke series are enough:

```bash
py -3 -m orbilink validate --profile smoke --n 16
py -3 -m orbilink experiment --name exp1 --profile smoke --scenario S6 --code smoke --out results
```

Before a full campaign, check its size with `--dry-run` and keep the campaign order from `README.md`: `validate`, `exp1`, `exp7-pilot`, `exp6`, then `exp3`, `exp2`, `exp7-final`, `exp4`, `sensitivity` with the frozen protocol file stored under `results/final/`.

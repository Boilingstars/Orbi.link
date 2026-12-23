"""Command line interface: ``validate``, ``experiment`` and ``summarize``.

The CLI only parses arguments and hands them to ``orbilink.experiments``.
No campaign starts on import, on install or under pytest.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    import os

    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.handler(args) or 0)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="orbilink", description="Orbi.link RF-ISL routing simulator")
    sub = parser.add_subparsers(dest="command", required=True)

    # Constellation diagnostics before any network experiment.
    validate = sub.add_parser("validate", help="constellation and topology diagnostics")
    validate.add_argument("--config", default=None, help="constellations.yaml (default: configs/constellations.yaml)")
    validate.add_argument("--radio", default=None, help="radio YAML (default: configs/radio_rf.yaml)")
    validate.add_argument("--profile", choices=("smoke", "research", "full"), default="full")
    validate.add_argument("--n", type=int, action="append", help="restrict to these sizes")
    validate.add_argument("--out", default="results", help="results root")
    validate.set_defaults(handler=_run_validate)

    # One experiment campaign.
    experiment = sub.add_parser("experiment", help="run an experiment campaign")
    experiment.add_argument("--name", required=True, help="exp0, exp0_scale_threshold, exp1, exp7-pilot, exp6, exp3, exp2, exp7-final, exp4, sensitivity")
    experiment.add_argument("--profile", choices=("smoke", "research", "full"), default="smoke")
    experiment.add_argument("--seed", type=int, action="append", help="restrict to these seeds")
    experiment.add_argument("--n", type=int, action="append", help="restrict to these sizes")
    experiment.add_argument("--method", action="append", help="restrict to these method ids")
    experiment.add_argument("--scenario", action="append", help="restrict to these scenario ids")
    experiment.add_argument("--protocols", default=None, help="frozen_protocols.yaml for post-calibration series")
    experiment.add_argument("--resume", action="store_true", help="skip runs that already succeeded with the same hash")
    experiment.add_argument("--dry-run", action="store_true", help="write the manifest and resource estimate only")
    experiment.add_argument("--jobs", type=int, default=1, help="parallel worker processes")
    experiment.add_argument("--out", default="results", help="results root")
    experiment.add_argument("--configs", default=None, help="configs directory (default: ./configs)")
    experiment.add_argument("--reuse-from", default=None, help="import matching Exp3 B5/B6 runs from this results root")
    experiment.set_defaults(handler=_run_experiment)

    # Rebuild series tables from per-run outputs.
    summarize = sub.add_parser("summarize", help="rebuild CSV tables and summaries from run outputs")
    summarize.add_argument("--results", default="results")
    summarize.set_defaults(handler=_run_summarize)

    # Plan the research or full programme; a run starts only with --run.
    queue = sub.add_parser("queue", help="plan or run the campaign order")
    queue.add_argument("--profile", choices=("smoke", "research", "full"), default="research")
    queue.add_argument("--jobs", type=int, default=1)
    queue.add_argument("--out", default="results")
    queue.add_argument("--resume", action="store_true")
    queue.add_argument("--run", action="store_true", help="execute the planned stages")
    queue.add_argument("--protocols", default=None)
    queue.add_argument("--configs", default=None, help="configs directory (default: ./configs)")
    queue.add_argument("--pilot-choice", default=None, help="pilot choice.yaml applied before a research run")
    queue.set_defaults(handler=_run_queue)

    # Short model pilot on seeds 90-91, before a new research series.
    pilot = sub.add_parser("pilot", help="run the short model pilot and freeze the choice")
    pilot.add_argument("--jobs", type=int, default=1)
    pilot.add_argument("--out", default="results/pilot_v2")
    pilot.add_argument("--configs", default=None)
    pilot.set_defaults(handler=_run_pilot)

    # Import the already measured historical Exp2 series; does not rerun simulations.
    import_exp2 = sub.add_parser("import-exp2", help="import legacy Exp2 measurements")
    import_exp2.add_argument("--legacy", default="legacy", help="legacy archive root")
    import_exp2.add_argument("--out", default="results/final/experiment2", help="export directory")
    import_exp2.set_defaults(handler=_run_import_exp2)

    return parser


def _run_validate(args) -> int:
    from orbilink.experiments import run_validation

    report = run_validation(
        constellations_path=args.config,
        radio_path=args.radio,
        profile=args.profile,
        sizes=args.n,
        out_root=Path(args.out),
    )
    print(report["summary_line"])
    return 0 if report["status"] == "PASS" else 1


def _run_experiment(args) -> int:
    from orbilink.experiments import run_campaign

    status = run_campaign(
        name=args.name,
        profile=args.profile,
        out_root=Path(args.out),
        configs=Path(args.configs) if args.configs else None,
        protocols_path=args.protocols,
        seeds=args.seed,
        sizes=args.n,
        methods=args.method,
        scenarios=args.scenario,
        resume=args.resume,
        dry_run=args.dry_run,
        jobs=args.jobs,
        reuse_from=args.reuse_from,
    )
    print(status["summary_line"])
    return 0 if status["failed"] == 0 else 1


def _run_pilot(args) -> int:
    from orbilink.pilot import run_pilot

    status = run_pilot(out_root=Path(args.out), configs=Path(args.configs) if args.configs else None, jobs=args.jobs)
    print(status["summary_line"])
    return 0 if status["failed"] == 0 else 1


def _run_queue(args) -> int:
    from orbilink.experiments import run_campaign, run_validation
    from orbilink.pilot import apply_choice

    configs = Path(args.configs) if args.configs else None
    if args.profile == "research":
        if not args.pilot_choice:
            print("research queue needs an explicit --pilot-choice; refusing to fall back to raw")
            return 1

        choice = Path(args.pilot_choice)
        if not choice.exists():
            print(f"research queue choice file is missing: {choice}")
            return 1

        apply_choice(configs or Path("configs"), choice)
        from orbilink.config import load_sim
        import yaml
        chosen = yaml.safe_load(choice.read_text(encoding="utf-8"))
        sim = load_sim((configs or Path("configs")) / "sim.yaml")
        if sim.queue_estimate != chosen.get("queue_estimate"):
            print(f"queue_estimate {sim.queue_estimate!r} does not match choice {chosen.get('queue_estimate')!r}")
            return 1

        manifest_path = Path(args.out) / "campaign_manifest.json"
        if args.resume and manifest_path.exists():
            from orbilink.provenance import read_json
            manifest = read_json(manifest_path)
            previous = (manifest.get("choice") or {}).get("queue_estimate")
            if previous and previous != chosen.get("queue_estimate"):
                print(f"resume choice mismatch: manifest has {previous!r}, choice has {chosen.get('queue_estimate')!r}")
                return 1

    failed = 0
    if args.run:
        report = run_validation(profile=args.profile, out_root=Path(args.out))
        print(report["summary_line"])
        failed += 0 if report["status"] == "PASS" else 1
        if failed:
            return 1
    else:
        print(f"validate {args.profile}: plan only, results are not written")

    names = ("exp0",)
    protocols = args.protocols
    from orbilink.analytical import write_analytical_freeze
    from orbilink.config import load_sim
    freeze_path = Path(args.out) / "analytical" / "frozen_protocols.yaml"
    sim = load_sim((configs or Path("configs")) / "sim.yaml")
    write_analytical_freeze(configs or Path("configs"), freeze_path, queue_estimate=sim.queue_estimate, profile=args.profile)
    protocols = str(freeze_path)
    if args.run:
        from orbilink.provenance import read_json, write_json
        manifest_path = Path(args.out) / "campaign_manifest.json"
        manifest = read_json(manifest_path) if manifest_path.exists() else {"experiments": {}}
        if args.pilot_choice:
            import yaml
            manifest["choice"] = yaml.safe_load(Path(args.pilot_choice).read_text(encoding="utf-8"))
            write_json(manifest_path, manifest)

    for name in names:
        try:
            status = run_campaign(
                name=name,
                profile=args.profile,
                out_root=Path(args.out),
                configs=configs,
                protocols_path=protocols,
                resume=args.resume,
                dry_run=not args.run,
                jobs=args.jobs,
            )
        except Exception as exc:
            print(f"{name} {args.profile}: {exc}")
            return 1

        print(status["summary_line"])
        failed += int(status["failed"])
        if args.run and status["failed"]:
            print(f"{name} {args.profile}: stage failed; later stages are blocked")
            return 1

    return 0 if failed == 0 else 1


def _run_import_exp2(args) -> int:
    from orbilink.experiments import import_exp2_legacy

    status = import_exp2_legacy(Path(args.legacy), Path(args.out))
    print(status["summary_line"])
    return 0 if status["failed"] == 0 else 1


def _run_summarize(args) -> int:
    from orbilink.experiments import summarize_results

    lines = summarize_results(Path(args.results))
    for line in lines:
        print(line)

    return 0

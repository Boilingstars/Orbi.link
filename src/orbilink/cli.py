"""Command line interface: ``validate``, ``experiment`` and ``summarize``.

The CLI only parses arguments and hands them to ``orbilink.experiments``.
No campaign starts on import, on install or under pytest.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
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
    experiment.add_argument("--name", required=True, help="exp0, exp1, exp7-pilot, exp6, exp3, exp2, exp7-final, exp4, sensitivity")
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
    queue.set_defaults(handler=_run_queue)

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
    )
    print(status["summary_line"])
    return 0 if status["failed"] == 0 else 1


def _run_queue(args) -> int:
    from orbilink.experiments import run_campaign

    from orbilink.experiments import run_validation

    failed = 0
    if args.run:
        report = run_validation(profile=args.profile, out_root=Path(args.out))
        print(report["summary_line"])
        failed += 0 if report["status"] == "PASS" else 1
    else:
        print(f"validate {args.profile}: plan only, results are not written")

    names = ("exp1", "exp6", "exp0", "exp3", "exp2", "exp4")
    protocols = args.protocols
    for name in names:
        status = run_campaign(
            name=name,
            profile=args.profile,
            out_root=Path(args.out),
            protocols_path=protocols,
            resume=args.resume,
            dry_run=not args.run,
            jobs=args.jobs,
        )
        frozen = Path(args.out) / "exp6" / args.profile / "frozen_protocols.yaml"
        if name == "exp6" and frozen.exists():
            from orbilink.config import load_protocols

            loaded = load_protocols(frozen)
            meta_partial = loaded.smoke_only
            if args.run and meta_partial:
                print(f"exp6 {args.profile}: frozen file is partial or smoke-only; later stages are blocked")
                return 1

            protocols = str(frozen)
        print(status["summary_line"])
        failed += int(status["failed"])

    return 0 if failed == 0 else 1


def _run_summarize(args) -> int:
    from orbilink.experiments import summarize_results

    lines = summarize_results(Path(args.results))
    for line in lines:
        print(line)

    return 0

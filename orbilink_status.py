"""Read-only progress for Orbi.link. Example: python orbilink_status.py results --watch 60"""
from argparse import ArgumentParser
from datetime import datetime
import json
from pathlib import Path
import time


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def show(root, profile, name):
    print(datetime.now().astimezone().isoformat(timespec="seconds"), root.resolve(), flush=True)
    found = False
    for stage in ([name] if name else ["exp1", "exp6", "exp0", "exp3", "exp2", "exp4"]):
        folder = root / stage / profile
        if not folder.exists():
            continue
        found = True
        manifest = read(folder / "manifest.json")
        planned = {r["run_id"] for r in manifest.get("runs", [])}
        if manifest.get("dry_run"):
            print(f"{stage}  dry-run plan: {len(planned)}. No verified denominator.")
            planned = set()
        statuses = {}
        newest = 0
        for path in (folder / "runs").glob("*/status.json"):
            if planned and path.parent.name not in planned:
                continue
            record = read(path)
            if record.get("status"):
                statuses[path.parent.name] = record
                newest = max(newest, path.stat().st_mtime)
        ok = sum(r["status"] == "ok" for r in statuses.values())
        failed = {k: r for k, r in statuses.items() if r["status"] == "failed"}
        stamp = datetime.fromtimestamp(newest).astimezone().isoformat(timespec="seconds") if newest else "-"
        total = len(planned) or "?"
        print(f"{stage}  ok={ok}/{total}  failed={len(failed)}  latest status={stamp}")
        pending = sorted(p.stem for p in (folder / "logs").glob("*.log")
                         if p.stem not in statuses and (not planned or p.stem in planned))
        if pending:
            print(f"  logs without final status ({len(pending)}, possibly interrupted):", ", ".join(pending[:16]))
        for job, record in list(failed.items())[-3:]:
            print("  FAILED", job, record.get("error", "see logs"))
    if not found:
        print("No matching experiment directories. Check output root and profile.")
    print(flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, nargs="?", default=Path("results"))
    cli.add_argument("--profile", default="research")
    cli.add_argument("--experiment")
    cli.add_argument("--watch", type=int, default=0, help="seconds between checks; 0 for a single reading")
    args = cli.parse_args()
    if args.watch < 0:
        cli.error("--watch must be non-negative")
    try:
        while True:
            show(args.root, args.profile, args.experiment)
            if not args.watch:
                break
            time.sleep(args.watch)
    except KeyboardInterrupt:
        pass

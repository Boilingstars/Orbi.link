"""Run every campaign from the shortest estimate to the longest, with a live status line.

Full profiles that require frozen protocols are placed after ``exp6 full``, because that
is the run which writes the file they need. Restarting this script continues finished
runs (``--resume``).

    py -3 scripts/run_queue.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)

from orbilink.config import load_experiment  # noqa: E402
from orbilink.experiments import run_campaign  # noqa: E402

OUT = ROOT / "results"
QUEUE_DIR = OUT / "_queue"
EXPERIMENTS = ("exp1", "exp7-pilot", "exp6", "exp3", "exp2", "exp7-final", "exp4", "sensitivity")
FROZEN = OUT / "exp6" / "full" / "frozen_protocols.yaml"
JOBS = max(1, (os.cpu_count() or 1))


@dataclass
class Item:
    kind: str
    name: str
    profile: str
    runs: int
    cpu_hours: float
    needs_frozen: bool

    @property
    def title(self) -> str:
        return self.name if self.kind == "validate" else f"{self.name} {self.profile}"


def main() -> int:
    _configure_stdio()
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    jobs = JOBS
    print(f"Orbi.link: оценка очереди, затем прогоны в {OUT}")
    print(f"Процессов: {jobs}. Повторный запуск продолжает уже готовые прогоны.")
    print()

    items = _plan()
    _print_plan(items, jobs)
    (QUEUE_DIR / "plan.txt").write_text("\n".join(_plan_lines(items, jobs)) + "\n", encoding="utf-8")

    started = time.perf_counter()
    done_wall = 0.0
    done_estimate = 0.0
    for index, item in enumerate(items, start=1):
        wall = _run_item(index, len(items), item, items[index:], jobs, started, done_wall, done_estimate)
        done_wall += wall
        done_estimate += item.cpu_hours * 3600.0 / jobs

    print()
    print(f"Очередь завершена за {_fmt(time.perf_counter() - started)}. Итог: {OUT}")
    return 0


def _plan() -> list[Item]:
    protocols = _estimation_protocols()
    items = [Item("validate", "validate", "full", 6, 0.07, False)]
    for name in EXPERIMENTS:
        exp = load_experiment(ROOT / "configs" / "experiments" / f"{name}.yaml")
        for profile in ("smoke", "full"):
            needs = bool(exp.requires_frozen and profile == "full")
            print(f"  оценка {name} {profile} ...", flush=True)
            run_campaign(
                name=name,
                profile=profile,
                out_root=OUT,
                protocols_path=str(protocols) if needs else None,
                dry_run=True,
                jobs=JOBS,
            )
            manifest = json.loads((OUT / name / profile / "manifest.json").read_text(encoding="utf-8"))
            items.append(Item("experiment", name, profile, manifest["counts"]["runs"], manifest["estimate"]["cpu_hours"], needs))

    ready = sorted((item for item in items if not item.needs_frozen), key=lambda item: item.cpu_hours)
    blocked = sorted((item for item in items if item.needs_frozen), key=lambda item: item.cpu_hours)
    return ready + blocked


def _run_item(index: int, total: int, item: Item, later: list[Item], jobs: int, queue_started: float, done_wall: float, done_estimate: float) -> float:
    prefix = f"[{index}/{total}] {item.title}"
    print()
    print(f">> {prefix}: {item.runs} прогонов, оценка {item.cpu_hours:.2f} CPU-ч (~{_fmt(item.cpu_hours * 3600.0 / jobs)} при {jobs} процессах)")
    _remember(f"{prefix} старт")
    if item.needs_frozen and not FROZEN.exists():
        message = f"{prefix} пропущен: нет {FROZEN}"
        print(message)
        _remember(message)
        return 0.0

    log_path = QUEUE_DIR / f"{item.name}_{item.profile}.log"
    cmd = _command(item, jobs)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    started_at = time.time()
    started = time.perf_counter()
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        (QUEUE_DIR / "pid.txt").write_text(str(proc.pid), encoding="utf-8")
        planned = done = ok = failed = 0
        while proc.poll() is None:
            planned, ok, failed = _counts(item, started_at)
            done = ok + failed
            _show(prefix, item, planned, ok, failed, time.perf_counter() - started, later, jobs, queue_started, done_wall, done_estimate)
            time.sleep(2)

    wall = time.perf_counter() - started
    planned, ok, failed = _counts(item, started_at)
    print()
    state = "ok" if proc.returncode == 0 else f"код {proc.returncode}"
    print(f"<< {prefix} завершён за {_fmt(wall)}: {ok}/{planned or item.runs} ok, ошибок {failed}, {state}. Журнал: {log_path.name}")
    _remember(f"{prefix} конец {_fmt(wall)} ok={ok} failed={failed} code={proc.returncode}")
    return wall


def _show(prefix, item, planned, ok, failed, elapsed, later, jobs, queue_started, done_wall, done_estimate) -> None:
    done = ok + failed
    target = planned or item.runs
    if done:
        eta_item = elapsed / done * max(0, target - done)
    else:
        eta_item = max(0.0, item.cpu_hours * 3600.0 / jobs - elapsed)

    scale = done_wall / done_estimate if done_estimate > 0 and done_wall > 0 else 1.0
    eta_queue = eta_item + sum(other.cpu_hours * 3600.0 / jobs for other in later) * scale
    line = (f"{prefix} | {done}/{target} (ok {ok}, ошибок {failed}) | прошло {_fmt(elapsed)} | "
            f"этот ~{_fmt(eta_item)} | очередь ~{_fmt(eta_queue)} | с начала {_fmt(time.perf_counter() - queue_started)}")
    print("\r" + line[:200].ljust(200), end="", flush=True)
    _remember(line, live=True)


def _counts(item: Item, started_at: float) -> tuple[int, int, int]:
    if item.kind == "validate":
        report = OUT / "validation" / item.profile / "report.md"
        fresh = report.exists() and report.stat().st_mtime >= started_at - 1.0
        return (1, 1, 0) if fresh else (1, 0, 0)

    series = OUT / item.name / item.profile
    manifest_path = series / "manifest.json"
    if not manifest_path.exists():
        return 0, 0, 0

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    ok = failed = 0
    for run in manifest.get("runs", ()):
        path = series / "runs" / run["run_id"] / "status.json"
        if not path.exists():
            continue

        status = json.loads(path.read_text(encoding="utf-8")).get("status")
        if status == "ok":
            ok += 1
        elif status == "failed":
            failed += 1

    return len(manifest.get("runs", ())), ok, failed


def _command(item: Item, jobs: int) -> list[str]:
    if item.kind == "validate":
        return [sys.executable, "-m", "orbilink", "validate", "--profile", item.profile, "--out", "results"]

    cmd = [sys.executable, "-m", "orbilink", "experiment", "--name", item.name, "--profile", item.profile,
           "--jobs", str(jobs), "--resume", "--out", "results"]
    if item.needs_frozen:
        cmd += ["--protocols", str(FROZEN)]

    return cmd


def _estimation_protocols() -> Path:
    """A stand-in frozen file so full-series dry-runs can be counted before Exp6 exists."""
    path = QUEUE_DIR / "estimate_protocols.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    body = (ROOT / "configs" / "protocols.yaml").read_text(encoding="utf-8")
    path.write_text(body + "\nfrozen_metadata: {untuned_smoke: false, partial: false}\n", encoding="utf-8")
    return path


def _print_plan(items: list[Item], jobs: int) -> None:
    print()
    print("Порядок: от короткой оценки к длинной. Полные серии после калибровки стоят после exp6 full.")
    print()
    for line in _plan_lines(items, jobs):
        print(line)

    total = sum(item.cpu_hours for item in items)
    print()
    print(f"Сумма оценок: {total:.0f} CPU-ч, около {_fmt(total * 3600.0 / jobs)} при {jobs} процессах.")
    print("Оценка грубая. Полные сетки больших N занимают недели и больше; окно можно закрыть, повтор продолжит готовое.")
    print()


def _plan_lines(items: list[Item], jobs: int) -> list[str]:
    lines = []
    for index, item in enumerate(items, start=1):
        mark = " после exp6" if item.needs_frozen else ""
        lines.append(f"  {index:2d}. {item.title:<22} {item.runs:6d} прогонов   {item.cpu_hours:10.2f} CPU-ч   ~{_fmt(item.cpu_hours * 3600.0 / jobs)}{mark}")

    return lines


def _remember(text: str, live: bool = False) -> None:
    path = QUEUE_DIR / ("live.txt" if live else "queue.log")
    if live:
        path.write_text(text + "\n", encoding="utf-8")
        return

    with open(path, "a", encoding="utf-8") as fh:
        fh.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")


def _fmt(seconds: float) -> str:
    seconds = max(0, int(seconds))
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    if days:
        return f"{days}д {hours:02d}:{minutes:02d}:{seconds:02d}"

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print()
        print("Остановлено. Повторный запуск продолжит прогоны со статусом ok.")
        raise SystemExit(130)

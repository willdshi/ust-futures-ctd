"""Collect the previous business day D, derive it, run the model and publish it (roadmap 1e.5, 1f.4; operations.md §1).

    python scripts/morning.py [--no-notify]

Run by the scheduled task ``ctd-morning`` at 09:15 on weekdays (``register_morning_tasks.ps1``); log in
``data/morning.log``. The steps, each its own process, in order:

1. ``ctd fetch --catch-up --notify``: every daily source for D, Databento included (queryable from 09:00),
   and the 4 business days before it still missing;
2. ``scripts/morning_sofr.py``: D's SOFR, published about 08:00, under today's as-of date;
3. ``scripts/morning_derive.py``: ``ctd derive --notify`` if D's data is now stored, otherwise a desktop
   alert naming what's missing;
4. ``scripts/morning_run.py``: ``ctd run`` and ``ctd report`` for D, and for earlier dates within the
   catch-up's reach that have no saved result, the pages written into the ``gh-pages`` worktree;
5. ``scripts/morning_publish.py``: commit and push those pages.

One task rather than one per step (until 2026-10-28 there were four): steps that start together after a
missed start collide, as two ``ctd fetch`` runs did sweeping the Downloads folder on 2026-10-28, and a
derive waiting on other tasks has to guess when they're done. A failed collection step doesn't stop
the later ones (the derive check decides for itself whether D is complete), but the run only starts if the
derive exited 0, and the publish only if the run did, or ran D but left an earlier date unfilled
(``morning_run.PARTIAL``, counted as failed): a partial day is never published. A skipped step is
logged and counted as failed, so the morning check starts the task again. Exit 1 if any step failed, with
one desktop alert listing the failed steps; the run and publish steps raise none of their own.

The PC is held awake until the last step ends: after the task's timer wake Windows would otherwise sleep
again within minutes, mid-run (operations.md §3). Each run records when it started and finished, and which steps
failed, in ``data/morning_status.json``, which ``scripts/morning_check.py`` reads, and appends one line to
``data/morning_runs.log``, the history of runs at a glance.
"""

import argparse
import ctypes
import json
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def status_path() -> Path:
    from ctd import cli

    return cli.data_root() / "morning_status.json"


def write_status(path: Path, status: dict) -> None:
    """Replace the run record atomically, so a check never reads half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(status, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_status(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def summary_line(started: datetime, finished: datetime, asof: date | None, failed: list[str], rerun: bool) -> str:
    """The run's line in ``data/morning_runs.log``: start, D (``-`` when there is nothing to run), outcome,
    duration, ``(rerun)`` for a second run the same day, and the failed steps."""
    took = int((finished - started).total_seconds())
    line = (f"{started:%Y-%m-%dT%H:%M}  D={str(asof) if asof else '-':<10}  {'FAILED' if failed else 'ok':<6}  "
            f"{took // 60:>2}m{took % 60:02d}s")
    if rerun:
        line += "  (rerun)"
    if failed:
        line += "  " + ", ".join(failed)
    return line


def _stay_awake(on: bool) -> None:
    """Hold the PC awake (or release it) for this process's lifetime; a no-op off Windows."""
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))


def package_mismatch() -> str | None:
    """A message if ``ctd`` is imported from a different checkout than this script's (the editable install
    points at one checkout; the scheduled task sets PYTHONPATH to run from another), else None."""
    import ctd

    repo = SCRIPTS.parent
    if Path(ctd.__file__).resolve().is_relative_to(repo):
        return None
    return f"ctd is imported from {ctd.__file__}, not from {repo}; is PYTHONPATH set to {repo / 'src'}?"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-notify", action="store_true", help="no desktop alerts")
    args = ap.parse_args()
    if message := package_mismatch():
        print(message, flush=True)
        if not args.no_notify:
            from ctd.data import alert

            alert.notify("ctd-morning", message)
        return 1
    from ctd.data import alert
    from morning_run import PARTIAL, choose_asof

    py = [sys.executable, "-u"]  # unbuffered, so the log shows a step while it runs
    steps = [
        ("fetch", py + ["-m", "ctd.cli", "fetch", "--catch-up"] + ([] if args.no_notify else ["--notify"])),
        ("sofr", py + [str(SCRIPTS / "morning_sofr.py")]),
        ("derive", py + [str(SCRIPTS / "morning_derive.py")]),
        ("run", py + [str(SCRIPTS / "morning_run.py"), "--no-notify"]),  # the alert below covers these two
        ("publish", py + [str(SCRIPTS / "morning_publish.py"), "--no-notify"]),
    ]
    gated = {"run": "derive", "publish": "run"}  # runs only if this earlier step succeeded
    passes = {"derive": {0}, "run": {0, PARTIAL}}  # exit codes a gated step runs after
    codes, failed, path = {}, [], status_path()
    started = datetime.now()
    previous = read_status(path)
    rerun = bool(previous) and datetime.fromisoformat(previous["started"]).date() == started.date()
    asof = choose_asof(started.date())[0]
    status = {"started": f"{started:%Y-%m-%dT%H:%M:%S}", "finished": None, "failed": []}
    write_status(path, status)
    _stay_awake(True)
    try:
        for name, cmd in steps:
            print(f"==== {datetime.now():%Y-%m-%dT%H:%M:%S} {name}", flush=True)
            if (after := gated.get(name)) and codes.get(after) not in passes[after]:
                print(f"skipped: {after} failed", flush=True)
                failed.append(f"{name} (skipped)")
                continue
            codes[name] = code = subprocess.call(cmd)
            if name == "run" and code == PARTIAL:
                failed.append("run (earlier dates not filled)")
            elif code:
                failed.append(f"{name} (exit {code})")
    finally:
        _stay_awake(False)
    finished = datetime.now()
    print(f"==== {finished:%Y-%m-%dT%H:%M:%S} done" + (f"; failed: {', '.join(failed)}" if failed else ""),
          flush=True)
    write_status(path, {**status, "finished": f"{finished:%Y-%m-%dT%H:%M:%S}", "failed": failed})
    with open(path.with_name("morning_runs.log"), "a", encoding="utf-8") as f:
        f.write(summary_line(started, finished, asof, failed, rerun) + "\n")
    if failed and not args.no_notify:
        alert.notify(f"ctd-morning failed for {asof or started.date()}",
                     f"{', '.join(failed)}\nSee data\\morning.log")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

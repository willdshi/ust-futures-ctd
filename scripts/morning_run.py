"""Run the light model for the previous business day and build its report pages (roadmap 1f.3).

    python scripts/morning_run.py [--asof 2026-10-28] [--no-notify]

Run as a step of ``scripts/morning.py`` (scheduled task ``ctd-morning``), after ``morning_derive.py``. The
as-of date D is the previous day that was a business day on both the ``cme`` and ``sifma`` calendars
(``choose_asof``, shared with the derive and publish steps): the day after a bond-market holiday such as
Veterans Day is D's day, not the holiday. Nothing happens, with exit 0, when today isn't a business day on
both (TreasuryDirect's end-of-day prices for D come the next bond-market morning), or when ``--asof`` names a
``sifma`` holiday (no prices). Otherwise:

1. ``ctd run --asof D``: every contract of the run window (design 7), so the 2026-11-13 roll needs no
   change here, saving each result in the checkout's ``results/``;
2. ``ctd report --asof D --out <output dir>``: the pages in ``$CTD_OUTPUT_DIR``, the ``gh-pages`` worktree
   (``prod_env.ps1``), so ``archive.html`` lists every published date. ``ctd report`` fails if any of D's
   contracts has no saved result, so a partly failed run never builds a page;
3. ``D.html`` copied to ``index.html``.

Before D, it fills earlier dates that have no saved result, or one whose strikes-traded labels were run
before the day's option volume was published (``dates_to_fill``, ``has_results``): business days on both
calendars among the ``CATCH_UP_DAYS`` ``cme`` business days ending on D (the reach of ``ctd fetch
--catch-up``), oldest first, each that passes the derive step's data check (``morning_derive.missing``) run
and reported like D. A date whose data still isn't complete is left for the next run. D is always run, even
with a saved result (a rerun after a failed publish).

A failure for D stops it, raises a desktop alert and exits 1. If D succeeds but an earlier date failed or
wasn't ready, it exits 2, which ``morning.py`` publishes on but counts as failed, so the morning check
retries it. ``scripts/morning_publish.py`` pushes the pages.
"""

import argparse
import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path

from ctd import cli
from ctd.data import alert, refdata
from ctd.report.results import labels_published, light_path

PARTIAL = 2  # exit code: D done, an earlier date failed or wasn't ready


def choose_asof(today: date, asof: date | None = None) -> tuple[date | None, str]:
    """(D, "") for the date to run, or (None, why not) when there is nothing to run today."""
    cme, sifma = refdata.calendar("cme"), refdata.calendar("sifma")
    if asof is None:
        if not cme.is_business_day(today):
            return None, f"{today} isn't a cme business day"
        if not sifma.is_business_day(today):
            return None, f"{today} isn't a bond-market business day (no end-of-day prices for D yet)"
        asof = today - timedelta(days=1)
        while not (cme.is_business_day(asof) and sifma.is_business_day(asof)):
            asof -= timedelta(days=1)
    if not sifma.is_business_day(asof):
        return None, f"{asof} isn't a bond-market business day (no TreasuryDirect prices)"
    return asof, ""


def has_results(results_dir: Path, asof: date) -> bool:
    """Whether every contract that runs on ``asof`` has a saved light-model result with its strikes-traded
    labels known (a result run before the day's option volume was published is run again once it is)."""
    for c in refdata.contracts_on(asof):
        path = light_path(results_dir, c, asof)
        if not path.exists() or not labels_published(json.loads(path.read_text(encoding="utf-8"))):
            return False
    return True


def dates_to_fill(asof: date, done: Callable[[date], bool]) -> list[date]:
    """The dates before ``asof``, oldest first, that the run should fill: business days on both calendars
    among the ``cli.CATCH_UP_DAYS`` ``cme`` business days ending on ``asof``, for which ``done`` is false."""
    sifma = refdata.calendar("sifma")
    days = refdata.calendar("cme").trailing_business_days(asof, cli.CATCH_UP_DAYS)
    return [d for d in days if d < asof and sifma.is_business_day(d) and not done(d)]


def run_steps(asof: date, out: Path, py: list[str], index: bool = True) -> str | None:
    """The model run, the report and (with ``index``) the ``index.html`` copy; None on success, else what
    failed."""
    for name, args in (("run", ["run", "--asof", asof.isoformat()]),
                       ("report", ["report", "--asof", asof.isoformat(), "--out", str(out)])):
        print(f"{datetime.now():%Y-%m-%dT%H:%M:%S} ctd {name} {asof}", flush=True)
        code = subprocess.call(py + ["-m", "ctd.cli"] + args)
        if code:
            return f"ctd {name} {asof} exited {code}"
    if index:
        shutil.copyfile(out / f"{asof.isoformat()}.html", out / "index.html")
    return None


def fill_earlier(asof: date, out: Path, py: list[str]) -> list[str]:
    """Run and report each date ``dates_to_fill`` gives whose data is complete; what failed or wasn't ready."""
    from morning_derive import missing  # here: morning_derive imports this module
    from ctd.data.store import RawStore

    store, today, problems = RawStore(cli.data_root()), date.today(), []
    for d in dates_to_fill(asof, lambda d: has_results(cli.results_dir(), d)):
        if gaps := missing(store, d, today):
            problems.append(f"{d} not ready: {'; '.join(gaps)}")
        elif problem := run_steps(d, out, py, index=False):
            problems.append(problem)
        else:
            continue
        print(f"{datetime.now():%Y-%m-%dT%H:%M:%S} {problems[-1]}", flush=True)
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--asof", type=date.fromisoformat)
    ap.add_argument("--no-notify", action="store_true", help="no desktop alert on failure")
    args = ap.parse_args()
    asof, why = choose_asof(date.today(), args.asof)
    if asof is None:
        print(f"{datetime.now():%Y-%m-%dT%H:%M:%S} {why}: nothing to run")
        return 0
    out = cli.output_dir()
    print(f"{datetime.now():%Y-%m-%dT%H:%M:%S} morning run for {asof}: results {cli.results_dir()},"
          f" pages {out}", flush=True)
    py = [sys.executable, "-u"]
    earlier = fill_earlier(asof, out, py)
    problem = run_steps(asof, out, py)
    if problem:
        print(f"{datetime.now():%Y-%m-%dT%H:%M:%S} {problem}")
        if not args.no_notify:
            alert.notify(f"ctd run failed for {asof}", "\n".join([problem, *earlier])[:250] + "\nSee data\\morning.log")
        return 1
    print(f"{datetime.now():%Y-%m-%dT%H:%M:%S} {asof}: pages and index.html written to {out}")
    if earlier:
        if not args.no_notify:
            alert.notify("ctd run: earlier dates not filled", "\n".join(earlier)[:250] + "\nSee data\\morning.log")
        return PARTIAL
    return 0


if __name__ == "__main__":
    sys.exit(main())

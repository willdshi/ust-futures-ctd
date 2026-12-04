# Operations

How the daily collection, derive, model run and publishing are run and kept running: the scheduled tasks, the production checkout, and what to do by hand. The sources and the store are in [data.md](data.md); what gets published, and how it looks, in [outputs.md](outputs.md).

## 1. The morning task

One scheduled task, `ctd-morning`, collects the previous business day D, derives it, runs the model and publishes the report. `scripts/register_morning_tasks.ps1` registers it to run `scripts/morning.py` at 09:15 Eastern on weekdays. A second task, `ctd-morning-check`, makes sure it ran (§3).

- **D** is the previous day that was a business day on both the `cme` and `sifma` calendars (`morning_run.choose_asof`, shared by the derive, run and publish steps). On a day that isn't a business day on both, those steps do nothing (exit 0); collection still runs.
  - **Why both calendars:** the model needs cash prices, so a day the bond market was closed is never a D, and TreasuryDirect's end-of-day prices for D arrive the next bond-market morning, so the steps wait for a day that is a business day on both. On 2026-11-11 (Veterans Day: CME open, bond market closed) D=2026-11-10 was refused as provisional; on 2026-11-12 D=2026-11-11 had no prices (`not_expected`), so 2026-11-10, whose final prices had just been fetched, was never derived until run by hand.

| Step | Command |
|---|---|
| 1. Collection | `ctd fetch --catch-up --notify`: every daily source for D, Databento included (queryable from 09:00 Eastern, data.md §5.14). TreasuryDirect's file then has its end-of-day prices (data.md §5.1). `--catch-up` also retries the 4 business days before D. |
| 2. SOFR | `scripts/morning_sofr.py`: only `nyfed_rates`, under today's as-of date, and only once D's SOFR is published, so a file without it can't make a later fetch skip it. Other sources are left out of that manifest, not recorded as missing. |
| 3. Derive | `scripts/morning_derive.py`: `ctd derive --notify` if D's data is stored, otherwise an alert (§2). |
| 4. Run | `scripts/morning_run.py`: `ctd run --asof D` (every contract of the run window, so the roll needs no change), then `ctd report --asof D --out $CTD_OUTPUT_DIR`, then `D.html` copied to `index.html`. First it fills earlier dates: each business day on both calendars among the 5 `cme` business days ending on D (`--catch-up`'s reach) with no saved result for one of its contracts, or one whose strikes-traded labels were "not yet published" (design §3.1), oldest first, run and reported the same way if its data passes the derive gate (§2). With `--asof`, a D on which the bond market was closed is skipped. `ctd report` fails if any of D's contracts has no saved result, so a partly failed run builds no page. |
| 5. Publish | `scripts/morning_publish.py`: in the `gh-pages` worktree (§4), `git fetch`, a fast-forward to `origin/gh-pages`, `git add -A`, commit "upload D" and push. Nothing to commit is not an error; an unpushed earlier commit goes out with the next run; never forced. The code checkout must be on `main` and clean, the worktree on `gh-pages`. Prompts are off (`GCM_INTERACTIVE=never`, `GIT_TERMINAL_PROMPT=0`), so an expired credential fails at once with an alert. |

- **Order and gating.** Each step is its own process, run one after another. A failed collection step doesn't stop the later ones (the derive gate decides for itself whether D is complete), but the run starts only if the derive exited 0 and the publish only if the run did, so a partial day is never published. A run that did D but left an earlier date unfilled (its data incomplete, or its run failed) exits 2: the publish goes ahead, and the step counts as failed, so the morning check retries the earlier date.
  - **Why fill earlier dates:** the run used to do only D, so a day whose data came late was never run. 2026-12-01 to 12-03 were blocked by a Treasury par-curve outage and late Databento open interest, and their data was complete before any page was built. Each date adds about 25 s (40–60 s in a roll week). **Rejected:** going back to the last saved result however far, since beyond the catch-up's reach the data is filled by hand anyway (§5), and re-running every date, which would change published results. A skipped step is logged and counted as failed, so the morning check starts the task again (§3). The task exits 1 if any step failed.
- **Why one task, steps in order:** separate tasks collide when they start together. After a missed 09:00 start on 2026-10-28 all four morning tasks then in use started at once; both `ctd fetch` runs swept the Downloads folder into the inbox together, one deleted a duplicate download while the other was reading it, and the Databento fetch crashed before pulling D (`collect_downloads` now skips a file another sweep has taken). Two tasks appending to one log also lose the second one's output. Collection had been split only because the main fetch used to run in the evening, before Databento's data was available.
- **Alerts** (Windows notifications, `ctd.data.alert`):
  - `ctd fetch --notify`: gaps on dates before the newest one in the run (they survived a retry), and manual files ingest refused. The newest date's gaps aren't alerted: the next morning's run retries them.
  - The derive step: D's data incomplete, naming what's missing (§2). `ctd derive --notify`: a raw file that fails to read.
  - `morning.py`: whenever any step fails or is skipped, one alert at the end listing the failed steps. The run and publish steps raise none of their own (`--no-notify`), since their details are in `data/morning.log`.
  - **Why one alert at the end:** a step that crashes raises nothing itself; the end of the run sees every failure, and gives one alert instead of one per step.
- **Logs and state,** in the data root (data.md §2.1):
  - `morning.log`: the task's output, current month. Just before `morning.py`, `scripts/rotate_logs.py` moves earlier months to `log_archive/morning-<YYYY-MM>.log` (a run that crosses a month end stays whole in the earlier month). It runs outside the log redirect, because PowerShell holds the file open during a run, and its failure doesn't stop the run.
  - `morning_runs.log`: one line per run, for example `2026-11-05T09:15  D=2026-11-04  ok       6m46s`, or `FAILED` with `(rerun)` for a second run that day and the failed steps.
  - `morning_status.json`: the last run's start, finish and failed steps, written by `morning.py` when it starts and finishes.
  - `morning_check.log`, `morning_check.json`: the morning check's output (and `rotate_logs.py`'s) and what it has done today (§3).

## 2. The derive gate

`scripts/morning_derive.py` gates on the **stored data**, not on the earlier steps' exit codes. It checks D's manifest for `databento_daily` `ok`, `td_prices` `ok` and not provisional, and `par_curve` `ok`, and that D's SOFR is stored (under today's as-of date).

- If all are there it runs `ctd derive --notify`.
- Otherwise it doesn't derive: it logs what's missing, raises a desktop alert and exits 1. The morning check reruns the whole task every 30 minutes from 10:30 to 15:00 (§3); after that the derive is rerun by hand (the script with `--asof D`, or `ctd derive`) once the data is in. There's no automatic retry after 15:00: a source still missing by then usually needs attention.
- It checks once (`--timeout-minutes 0`, the default): the collection steps are over by the time it runs, so waiting can't bring anything new. A larger `--timeout-minutes` checks again every minute until then, for use by hand.
- **Why not gate on exit codes:** they can't be trusted. On 2026-10-27 a task reported 0 without running its command, and a derive gated on the tasks ran without D's Databento data.

## 3. When the PC is asleep or off, or a run fails

- **Wake.** If the PC is asleep at the scheduled time, the task wakes it (`-WakeToRun`: Task Scheduler's "Wake the computer to run this task"). Windows sets the wake timer 30 seconds before the start; `powercfg /waketimers` lists it. This needs "Allow wake timers" enabled in the power plan (`powercfg /query SCHEME_CURRENT SUB_SLEEP RTCWAKE`). It doesn't work from shutdown, waking from hibernation depends on the hardware, and laptops on battery often ignore wake timers. The task runs only while the user is logged in.
  - The power plan on AC sleeps after 30 minutes idle and hibernates 3 hours later, so after an idle night the wake is from hibernation.
  - `scripts/morning.py` holds the PC awake while it runs (`SetThreadExecutionState`). After an unattended timer wake, Windows sleeps again after the unattended sleep timeout (2 minutes by default), and a run takes far longer: 18 minutes on 2026-10-29 for one day (1.5 minutes for the public sources, 9 for Databento, 8 for the derive).
  - "Run as soon as possible after a missed start" is also on, for when the PC can't be woken. It fires about 15 minutes after wake.
  - **Why wake the PC:** on 2026-10-29 the PC was hibernating (sleep 01:09, hibernate 04:09) through the 09:15 start. The missed run started at 10:06, 16 minutes after the PC woke at 09:50, and finished at 10:24.
- **The morning check** (`ctd-morning-check`, `scripts/morning_check.py`) runs 15 minutes after logon or unlock (resuming from sleep is an unlock, not a logon) and every 30 minutes from 10:30 to 15:00 on weekdays. It reads `data/morning_status.json`. On a `cme` business day from 09:45:
  - no run started today: it starts `ctd-morning` and raises an alert saying so (once a day);
  - today's run failed a step: from 10:30 to 15:00, it starts `ctd-morning` again, without an alert (each rerun alerts if it fails again), at most once every 25 minutes, so each half-hourly check can retry but an unlock between them adds none;
  - today's run has been going for more than 2 hours (the task's time limit) without finishing: an alert.

  It raises each alert once a day and records what it has done today, including its last start, in `data/morning_check.json`, and is otherwise silent. It starts the task rather than running `morning.py` itself, so there's never more than one run (the task ignores a second start). The 15-minute delay lets a catch-up run that the wake set off start first.
  - **Why:** a run that never starts raises nothing on its own. On 2026-10-29 the missed run was noticed only by reading the log, and Windows Update restarts (2026-09-19, 09-21, 10-19) leave the user logged out, so the task can't run until the next logon.
  - **Why retry until 15:00:** Databento's cutoff sometimes stalls until well after 10:30 (data.md §5.14), so a single 10:30 retry can miss it, as it did on 2026-11-19. 15:00 leaves twice the longest delay seen; later than that, a missing source usually needs attention. **Rejected:** a later 09:15 start, which would delay the page on the days the data is on time.
- **A missed day is delayed, not lost.** Almost every source can be fetched later for a past date (data.md §2.6), so hibernation delays collection rather than losing it, unless the PC is off for longer than `--catch-up` reaches (D and the 4 business days before). The bookmarklet sources don't depend on the schedule. After a longer absence, fill the dates by hand (§5).
- **Rejected for now: an always-on machine** (mini PC, NAS, small cloud server). It guarantees runs but means moving and backing up the store.

## 4. Production checkout and environment

- **Code:** the tasks run `main`, checked out permanently in the worktree `..\ctd-prod`; development is on `dev` in `..\ctd`. Deploying is `git -C ..\ctd-prod merge --ff-only dev`; `ctd-prod` is never edited. `morning.py` exits with an alert if `ctd` is imported from another checkout than its own.
- **Data:** `ctd-prod\data` is a junction to `ctd\data`: one raw store and one set of derived tables, so a paid Databento pull is made once.
- **Results:** model output is not in the store: it is in `results\light\<contract>\<asof>.json` at the root of each checkout (gitignored), so production's (`ctd-prod\results`) are apart from development's (`ctd\results`) and a dev run, or a different model version, never changes what is published. `ctd run`, `history` and `report` use `--results-dir`, else `$CTD_RESULTS_DIR`, else `<repo>\results`.
- **Pages:** `ctd report` writes to `--out`, else `$CTD_OUTPUT_DIR`, else `<repo>\output`. Production sets it to `..\ctd-pages`, the worktree of the `gh-pages` branch, so `archive.html` lists every published date. Only the task touches that worktree.
- **Environment in one file:** `scripts/prod_env.ps1` sets `PYTHONPATH` and `CTD_OUTPUT_DIR` from its own location, for the current process only. The scheduled tasks dot-source it; for a manual production run, `. ..\ctd-prod\scripts\prod_env.ps1` first. It is not set machine-wide, which would leak into development shells.
- **Why separate results but shared data:** raw files can't all be re-fetched and derived tables are a cache of them, so sharing costs nothing; results are what gets published, and a development experiment must not overwrite them.

## 5. By hand

Run any command as `& "$env:USERPROFILE\miniconda3\envs\ctd\python.exe" -m ctd.cli <command>` (for production, after loading `prod_env.ps1`, §4). Without `--asof`, a command takes the latest `cme` business day whose session has closed: today after 18:00 local time (`--cutoff-hour`, or `CTD_FETCH_CUTOFF_HOUR`), otherwise the business day before.

| Task | Command |
|---|---|
| Check | `ctd check [--from D] [--to D]`: gaps and warnings across stored dates (data.md §2.3); exits 1 if any |
| One date / one source | `ctd fetch --asof D [--source ID ...]` |
| After a longer absence | `ctd fetch --asof D` for each day `--catch-up` no longer reaches, or `ctd backfill` |
| One-off history | `ctd backfill [--asof D] [--prices-from D]`: par curve years, NY Fed since 2018, every TCF file on CME's FTP, Yahoo histories, and (with `--prices-from`) TreasuryDirect prices by date |
| Derive after a gap | `scripts/morning_derive.py --asof D` (checks D's data first, §2), or `ctd derive` |
| CME files (optional) | Click the bookmarklet on a cmegroup.com tab late on D+1 (data.md §2.4), then `ctd ingest` (or leave it for the next morning's run) |
| Rebuild the bookmarklet | `ctd bookmarklet` (after editing `cme_products.toml`) |

# Register the weekday-morning scheduled task that collects the previous business day D and derives it, and
# the task that checks it ran (roadmap 1b.B7, 1e.5 and 1f.10; operations.md sections 1 and 3):
#
#   ctd-morning  09:15  scripts\morning.py, one step after another:
#                         1. ctd fetch --catch-up --notify: every daily source for D (end-of-day TreasuryDirect
#                            prices, never the provisional same-evening file; Databento, queryable from 09:00)
#                            and the 4 business days before it still missing
#                         2. scripts\morning_sofr.py: D's SOFR, published about 08:00
#                         3. scripts\morning_derive.py: ctd derive --notify if D's data is stored, else an alert
#                         4. scripts\morning_run.py: ctd run and ctd report for D, into the gh-pages worktree (only
#                            if the derive succeeded)
#                         5. scripts\morning_publish.py: commit and push the pages (only if the run succeeded)
#
#   ctd-morning-check   15 minutes after logon or unlock, and every 30 minutes from 10:30 to 15:00 on weekdays:
#                       scripts\morning_check.py starts ctd-morning if it hasn't run today (with an alert) or,
#                       from 10:30 to 15:00, if it failed a step; alerts if it has been running for more than
#                       2 hours. Silent otherwise.
#
#   powershell -ExecutionPolicy Bypass -File scripts\register_morning_tasks.ps1
#
# Times are local (Eastern). The task appends to data\morning.log, as UTF-8. Until 2026-10-28 there were four
# tasks (ctd-daily-fetch, ctd-morning-sofr, ctd-morning-databento, ctd-morning-derive, logging to fetch.log,
# sofr.log, databento.log and derive.log); this script removes them. Steps run as separate tasks collided
# when they started together after a missed start (2026-10-27, 2026-10-28). A non-zero exit code means a gap
# (see data\gaps.log and `ctd check`), a failed build, or a derive skipped for missing data (with a desktop
# alert).
# The task wakes the PC to run (-WakeToRun; Windows sets the wake timer 30 seconds early, listed by
# `powercfg /waketimers`) and needs "Allow wake timers" on in the power plan (operations.md section 3).
#
# Both tasks launch through `conhost.exe --headless`, so no console window opens over the user's work (they run
# in the interactive session, where a plain powershell.exe action opens a window even with -NonInteractive).
# Everything they start (python, git, the toast's PowerShell) inherits the hidden console.
#
# Remove with: Unregister-ScheduledTask -TaskName ctd-morning; Unregister-ScheduledTask -TaskName ctd-morning-check
param(
    [string]$At = "09:15",
    [switch]$NoNotify
)

$repo = Split-Path -Parent $PSScriptRoot
$py = "$env:USERPROFILE\miniconda3\envs\ctd\python.exe"
$days = "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"
$notify = if ($NoNotify) { " --no-notify" } else { "" }

foreach ($old in "ctd-daily-fetch", "ctd-morning-sofr", "ctd-morning-databento", "ctd-morning-derive") {
    if (Get-ScheduledTask -TaskName $old -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $old -Confirm:$false
        "removed $old"
    }
}

$utf8 = "`$PSDefaultParameterValues['Out-File:Encoding'] = 'utf8'; "  # >> writes UTF-16 by default
# The editable install points at one checkout. prod_env.ps1 makes the tasks import ctd from the checkout they run
# from, and sets where results and reports go (PYTHONPATH, CTD_OUTPUT_DIR).
$pypath = ". '$repo\scripts\prod_env.ps1'; "
# rotate_logs.py archives earlier months of the log first, while nothing holds it open; its failure is ignored.
$rotate = "& '$py' '$repo\scripts\rotate_logs.py' *>> '$repo\data\morning_check.log'; "
$run = "$utf8$pypath$rotate& '$py' '$repo\scripts\morning.py'$notify *>> '$repo\data\morning.log'; exit `$LASTEXITCODE"
$action = New-ScheduledTaskAction -Execute "conhost.exe" `
    -Argument "--headless powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command `"$run`"" -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At $At
# -At writes today's UTC offset into the start time, which pins the task to UTC and shifts it an hour at each
# daylight-saving change; without an offset it stays at local time.
$trigger.StartBoundary = ([datetime]$trigger.StartBoundary).ToString("yyyy-MM-ddTHH:mm:ss")
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "ctd-morning" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Previous business day's raw snapshot and derived tables for the CTD model (roadmap 1e.5)" `
    -Force | Out-Null
"ctd-morning at $At, log data\morning.log"

# The check: logon and unlock (resuming from sleep is an unlock, not a logon), each 15 minutes later so a
# catch-up run that the wake set off has started; and every 30 minutes from 10:30 to 15:00 (morning_check.py's
# retry window), run on wake if the PC was asleep then. A weekly trigger can't take a repetition directly, so it
# borrows one from a -Once trigger; a 4h45m duration fires 10:30 to 15:00 and not 15:30.
$user = "$env:USERDOMAIN\$env:USERNAME"
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$logon.Delay = "PT15M"
$unlockClass = Get-CimClass -Namespace ROOT\Microsoft\Windows\TaskScheduler -ClassName MSFT_TaskSessionStateChangeTrigger
$unlock = New-CimInstance -CimClass $unlockClass -ClientOnly
$unlock.StateChange = 8  # TASK_SESSION_UNLOCK
$unlock.UserId = $user
$unlock.Delay = "PT15M"
$unlock.Enabled = $true
$late = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At "10:30"
$late.StartBoundary = ([datetime]$late.StartBoundary).ToString("yyyy-MM-ddTHH:mm:ss")  # local time, as above
$late.Repetition = (New-ScheduledTaskTrigger -Once -At "10:30" -RepetitionInterval (New-TimeSpan -Minutes 30) `
    -RepetitionDuration (New-TimeSpan -Hours 4 -Minutes 45)).Repetition
$check = "$utf8$pypath& '$py' '$repo\scripts\morning_check.py' *>> '$repo\data\morning_check.log'; exit `$LASTEXITCODE"
$checkAction = New-ScheduledTaskAction -Execute "conhost.exe" `
    -Argument "--headless powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command `"$check`"" -WorkingDirectory $repo
$checkSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
Register-ScheduledTask -TaskName "ctd-morning-check" -Action $checkAction -Trigger $logon, $unlock, $late `
    -Settings $checkSettings -Description "Starts ctd-morning if it hasn't run today; alerts if it's stuck (roadmap 1f.10)" `
    -Force | Out-Null
"ctd-morning-check after logon and unlock (+15 min) and every 30 min from 10:30 to 15:00, log data\morning_check.log"

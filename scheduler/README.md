# Sector Desk external scheduler

GitHub's own cron for the two workflows ran hours late (16:30 IST build ran next morning; intraday flow only fired at night). This scheduler fires the *same* workflows on time with `gh workflow run` (workflow_dispatch). GitHub's cron is left in place as a backup. The `guard_asof.py` stale-data check inside both workflows is untouched, so a late or duplicate run can never roll data back.

## Schedule (IST, Mon-Fri)
- Money flow (`flow.yml`): 09:45, 10:15, 10:45 ... 15:15, plus 15:30 closing snapshot (same slots as the repo's cron).
- Full build (`update.yml`): 16:30.
- Retry at 17:00: fires the full build only if no non-failed full-build run was created today after 16:00.
- If the daemon was down, a missed slot is fired only within 20 min (flow) / 90 min (build) / 60 min (retry); otherwise skipped and logged.
- NSE holidays are not skipped: the build just produces no change (harmless).

## Files (on the box, /workspace/sector-desk-scheduler)
- `scheduler.py` - daemon (`daemon`) and manual trigger (`trigger flow|update`).
- `ensure.sh` - idempotent starter (flock + pgrep). Also called from ~/.bashrc, so any new shell restarts a dead daemon.
- `logs/triggers.log` - one line per trigger (OK/FAIL + run URL); `logs/daemon.out`, `logs/state.json`.

## Limitations
- The box has no cron/crond and systemd is not running (no root), so this is a user-space daemon. It survives as long as the box process tree lives. If the box is restarted or replaced, it is NOT started automatically until a shell/agent runs `ensure.sh` (or the line below).
- It needs the box's `gh` login (scopes repo + workflow).

## (Re)install one-liner
```
mkdir -p /workspace/sector-desk-scheduler && gh repo clone Ankit1000-wq/sector-desk /tmp/sd-sched -- --depth 1 && cp /tmp/sd-sched/scheduler/* /workspace/sector-desk-scheduler/ && chmod +x /workspace/sector-desk-scheduler/*.sh /workspace/sector-desk-scheduler/*.py && /workspace/sector-desk-scheduler/ensure.sh
```
Check: `pgrep -af scheduler.py; tail /workspace/sector-desk-scheduler/logs/triggers.log`

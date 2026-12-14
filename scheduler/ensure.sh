#!/bin/bash
# Idempotent: starts the scheduler daemon if it is not running. Safe to run from anywhere, any time.
D=/workspace/sector-desk-scheduler
mkdir -p $D/logs
exec 9>$D/logs/ensure.lock
flock -n 9 || exit 0
if pgrep -f "$D/scheduler.py daemon" >/dev/null; then exit 0; fi
setsid nohup python3 $D/scheduler.py daemon >>$D/logs/daemon.out 2>&1 < /dev/null 9>&- &
sleep 1; echo "started scheduler daemon"

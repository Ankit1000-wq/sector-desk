#!/usr/bin/env python3
"""Sector Desk external scheduler.
Fires the existing GitHub workflows via workflow_dispatch (gh CLI) on time (IST).
GitHub's own cron stays in place as a backup; guard_asof.py in the workflows still
blocks any stale/late run from rolling data back. Nothing here bypasses it.
Usage: scheduler.py daemon | scheduler.py trigger flow|update
"""
import json, os, subprocess, sys, time, datetime as dt
from zoneinfo import ZoneInfo

REPO = "Ankit1000-wq/sector-desk"
IST = ZoneInfo("Asia/Kolkata")
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "logs", "triggers.log")
STATE = os.path.join(HERE, "logs", "state.json")
GRACE_MIN = {"flow": 20, "update": 90, "update-retry": 60}  # fire a missed slot only this late

def slots():
    out = []
    t = dt.datetime(2000, 1, 1, 9, 45)
    while t <= dt.datetime(2000, 1, 1, 15, 15):
        out.append((t.strftime("%H:%M"), "flow")); t += dt.timedelta(minutes=30)
    out.append(("15:30", "flow"))          # closing snapshot, same as the repo's own cron
    out.append(("16:30", "update"))        # full build after close
    out.append(("17:00", "update-retry"))  # only if no full build today
    return out

def log(msg):
    line = f"{dt.datetime.now(IST):%Y-%m-%d %H:%M:%S} IST  {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f: f.write(line + "\n")

def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60)

def dispatch(kind):
    wf = "flow.yml" if kind == "flow" else "update.yml"
    r = gh("workflow", "run", wf, "-R", REPO, "--ref", "main")
    ok = r.returncode == 0
    log(f"TRIGGER {wf} -> {'OK' if ok else 'FAIL'} {(r.stdout + r.stderr).strip()[:200]}")
    return ok

def build_ran_today():
    r = gh("run", "list", "-R", REPO, "--workflow", "update.yml", "--limit", "10",
           "--json", "createdAt,status,conclusion")
    if r.returncode != 0:
        log(f"retry-check failed: {r.stderr.strip()[:150]}"); return False
    today = dt.datetime.now(IST).date()
    for x in json.loads(r.stdout):
        c = dt.datetime.fromisoformat(x["createdAt"].replace("Z", "+00:00")).astimezone(IST)
        if c.date() == today and c.hour >= 16 and (x["status"] != "completed" or x["conclusion"] == "success"):
            return True
    return False

def load():
    try: return json.load(open(STATE))
    except Exception: return {}

def daemon():
    log("daemon start pid=%d" % os.getpid())
    st = load()
    while True:
        now = dt.datetime.now(IST)
        today = now.strftime("%Y-%m-%d")
        if now.weekday() < 5:
            for hhmm, kind in slots():
                key = f"{today} {hhmm} {kind}"
                if key in st: continue
                h, m = map(int, hhmm.split(":"))
                due = now.replace(hour=h, minute=m, second=0, microsecond=0)
                late = (now - due).total_seconds() / 60
                if late < 0: continue
                st[key] = "seen"
                if late > GRACE_MIN[kind]:
                    log(f"SKIP {key}: {late:.0f} min late (daemon was down)"); continue
                if kind == "update-retry":
                    if build_ran_today(): log(f"retry not needed ({key})"); continue
                    dispatch("update")
                else:
                    dispatch(kind)
            st = {k: v for k, v in st.items() if k.startswith(today)}
            json.dump(st, open(STATE, "w"))
        time.sleep(15)

if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "daemon": daemon()
    elif len(sys.argv) == 3 and sys.argv[1] == "trigger" and sys.argv[2] in ("flow", "update"):
        sys.exit(0 if dispatch(sys.argv[2]) else 1)
    else: sys.exit(__doc__)

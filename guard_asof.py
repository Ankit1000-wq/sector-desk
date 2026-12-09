"""Stale-publish guard for Sector Desk.

Run after the build and before `git add`/commit (inside the fetch/reset retry loop, so it is
re-checked against the latest remote on every retry). Compares the asof of the newly built
docs/data.json (daily data) and docs/flow.json (money flow) with the versions committed on the
remote branch. If a newly built file is OLDER, the published copy of that part is restored from
the remote so it is not rolled back. Equal or newer asof is kept (same-day re-runs are fine).

Daily part = docs/data.json + docs/swing.html + everything in docs/index.html outside the
             <!--FLOW--> ... <!--/FLOW--> block.
Flow part  = docs/flow.json + the <!--FLOW--> ... <!--/FLOW--> block in docs/index.html.

Always exits 0: a skipped publish is not a failure.
"""
import datetime as dt
import json
import subprocess
import sys

REMOTE = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
FLOW_START, FLOW_END = "<!--FLOW-->", "<!--/FLOW-->"


def log(msg):
    print(f"[guard] {msg}", flush=True)


def remote_text(path):
    r = subprocess.run(["git", "show", f"{REMOTE}:{path}"], capture_output=True)
    return r.stdout.decode("utf-8") if r.returncode == 0 else None


def asof_of(text):
    if text is None:
        return None
    try:
        v = json.loads(text).get("asof")
    except Exception:
        return None
    if not v:
        return None
    v = str(v).strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(v, fmt)
        except ValueError:
            pass
    return None


def split_flow(s):
    a, b = s.find(FLOW_START), s.find(FLOW_END)
    if a < 0 or b < 0 or b < a:
        return None
    return s[: a + len(FLOW_START)], s[a + len(FLOW_START): b], s[b:]


def main():
    def local_text(path):
        try:
            return open(path, encoding="utf-8").read()
        except OSError:
            return None

    new_index = local_text("docs/index.html")
    rem_index = remote_text("docs/index.html")
    if new_index is None:
        log("docs/index.html missing after build; nothing guarded for the page")
        new_index = rem_index or ""

    # ---- daily part ----
    new_d = asof_of(local_text("docs/data.json"))
    rem_d = asof_of(remote_text("docs/data.json"))
    daily_stale = bool(rem_d and (new_d is None or new_d < rem_d))
    if daily_stale:
        log(f"SKIP daily publish: new data.json asof {new_d.strftime('%Y-%m-%d') if new_d else 'MISSING/UNREADABLE'} is older than {REMOTE} data.json asof {rem_d:%Y-%m-%d}; keeping the published daily data")
    else:
        log(f"daily ok: new data.json asof {new_d}, {REMOTE} asof {rem_d}")

    # ---- flow part ----
    new_f = asof_of(local_text("docs/flow.json"))
    rem_f = asof_of(remote_text("docs/flow.json"))
    flow_stale = bool(rem_f and (new_f is None or new_f < rem_f))
    if flow_stale:
        log(f"SKIP flow publish: new flow.json asof {new_f.strftime('%Y-%m-%d %H:%M') if new_f else 'MISSING/UNREADABLE'} is older than {REMOTE} flow.json asof {rem_f:%Y-%m-%d %H:%M}; keeping the published flow")
    else:
        log(f"flow ok: new flow.json asof {new_f}, {REMOTE} asof {rem_f}")

    if not daily_stale and not flow_stale:
        return 0

    if flow_stale:
        t = remote_text("docs/flow.json")
        if t is not None:
            open("docs/flow.json", "w", encoding="utf-8").write(t)

    if daily_stale:
        for p in ("docs/data.json", "docs/swing.html"):
            t = remote_text(p)
            if t is not None:
                open(p, "w", encoding="utf-8").write(t)

    if rem_index is None:
        log("remote index.html not found; cannot splice, leaving index.html as built")
        return 0
    ni, ri = split_flow(new_index), split_flow(rem_index)
    if ni is None or ri is None:
        # no flow markers: index.html belongs to the daily part
        if daily_stale:
            open("docs/index.html", "w", encoding="utf-8").write(rem_index)
        return 0
    daily_src = ri if daily_stale else ni      # outside the flow block
    flow_src = ri if flow_stale else ni        # inside the flow block
    merged = daily_src[0] + flow_src[1] + daily_src[2]
    open("docs/index.html", "w", encoding="utf-8").write(merged)
    log("restored stale part(s) from " + REMOTE)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # never fail the job because of the guard itself
        log(f"guard error (ignored, publishing as built): {e}")
        sys.exit(0)

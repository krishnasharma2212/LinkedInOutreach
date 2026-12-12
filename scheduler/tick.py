"""The scheduler tick (cross-platform). Your OS scheduler runs this every 30 minutes:
  Windows: scheduler/install_task.ps1   ·   macOS/Linux: `*/30 * * * * cd /path/to/repo && python3 scheduler/tick.py`

Every tick:
  1. `python -m salesman poll` — reads Send / Skip / Stop taps and change requests from Telegram (no AI, cheap).
  2. Inside your targets' working hours (salesman.toml [schedule]) it starts at most ONE background Claude Code session:
       - the daily run (agent/DAILY.md) once a day, or
       - after it, a quick check (agent/QUICK.md) when something was approved on Telegram or the last inbox check is
         older than check_every_hours (max 6 a day).
Flags: --dry-run (say what would happen, start nothing) · --force (run the daily routine now, any day/time)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from salesman.config import load  # noqa: E402

MAX_DAILY_TRIES, MAX_QUICK, RUN_HOURS = 3, 6, 2.5


def log(state: Path, msg: str) -> None:
    with open(state / "scheduler.log", "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


def main(argv: list[str]) -> int:
    dry, force = "--dry-run" in argv, "--force" in argv
    cfg = load()
    state = Path(cfg.data_dir) / "state"
    state.mkdir(parents=True, exist_ok=True)
    say = (lambda m: print("SKIP:", m)) if dry else (lambda m: log(state, "skip: " + m))

    # 1. Telegram taps (any time the computer is on)
    approved = 0
    try:
        out = subprocess.run([sys.executable, "-m", "salesman", "poll"], cwd=ROOT, capture_output=True, text=True,
                             timeout=120).stdout
        m = re.search(r"APPROVED_WAITING=(\d+)", out)
        approved = int(m.group(1)) if m else 0
    except Exception as e:  # noqa: BLE001
        log(state, f"poll error: {e}")
    if dry:
        print(f"Telegram: {approved} approved message(s) waiting")
    if (state / "paused").exists() and not force:
        say("paused from Telegram (/resume to start again)"); return 0

    # 2. targets' working days + hours
    sc = cfg.schedule
    now = dt.datetime.now(ZoneInfo(sc.timezone))
    if not force:
        if now.strftime("%a") not in sc.days:
            say(f"not a working day in {sc.timezone}"); return 0
        if not (sc.from_hour <= now.hour < sc.to_hour):
            say(f"outside {sc.from_hour}:00-{sc.to_hour}:00 {sc.timezone} (now {now:%H:%M})"); return 0

    # 3. one session at a time
    lock = state / "busy.lock"
    if lock.exists():
        started = dt.datetime.fromisoformat(lock.read_text().strip())
        if (dt.datetime.now() - started).total_seconds() < RUN_HOURS * 3600:
            say(f"a run started at {started:%H:%M} is still going"); return 0
        lock.unlink()

    # 4. daily run or quick check?
    today = dt.date.today().isoformat()
    runs_f = state / "runs.json"
    runs = json.loads(runs_f.read_text()) if runs_f.exists() else {}
    r = runs.get(today, {"daily_tries": 0, "daily_done": False, "quick": 0})
    last_check = state / "last_check.txt"
    stale = (not last_check.exists() or
             (dt.datetime.now() - dt.datetime.fromisoformat(last_check.read_text().strip())).total_seconds()
             > sc.check_every_hours * 3600)
    if force or (not r["daily_done"] and r["daily_tries"] < MAX_DAILY_TRIES):
        prompt, kind = ROOT / "agent" / "DAILY.md", "daily"
        r["daily_tries"] += 1
    elif r["daily_done"] and r["quick"] < MAX_QUICK and (approved > 0 or stale):
        prompt, kind = ROOT / "agent" / "QUICK.md", "quick"
        r["quick"] += 1
    else:
        say("nothing to do now"); return 0
    claude = shutil.which("claude") or shutil.which("claude.cmd")
    if not claude:
        say("Claude Code CLI not found on PATH"); return 1
    if dry:
        print(f"WOULD START a {kind} run with {prompt.name}"); return 0
    runs[today] = r
    runs_f.write_text(json.dumps(runs, indent=1))
    lock.write_text(dt.datetime.now().isoformat(timespec="seconds"))
    text = prompt.read_text(encoding="utf-8")
    # background, non-interactive Claude Code session in this folder (it uses your MCP config: Playwright extension)
    subprocess.Popen([claude, "-p", text, "--permission-mode", "acceptEdits"], cwd=ROOT,
                     stdout=open(state / f"{kind}-{today}.log", "a", encoding="utf-8"), stderr=subprocess.STDOUT,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    log(state, f"started {kind} run")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

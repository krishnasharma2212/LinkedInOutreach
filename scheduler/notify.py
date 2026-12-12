"""End-of-run notification: one Telegram line + releases the scheduler's busy lock.
  python scheduler/notify.py "<title>" "<one line>" [--done | --failed | --quick]
--done marks today's daily run as finished (no more daily retries); --failed leaves it open so the next tick retries.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from salesman.core import Salesman  # noqa: E402
from salesman.config import load  # noqa: E402


def main(a: list[str]) -> None:
    title, line = (a + ["", ""])[:2]
    cfg = load()
    s = Salesman(cfg)
    state = Path(cfg.data_dir) / "state"
    icon = "⚠️" if "--failed" in a else ("🔎" if "--quick" in a else "✅")
    s.bot.send(f"{icon} <b>{title}</b>\n{line}")
    if "--done" in a:
        runs_f = state / "runs.json"
        runs = json.loads(runs_f.read_text()) if runs_f.exists() else {}
        today = dt.date.today().isoformat()
        runs.setdefault(today, {"daily_tries": 1, "daily_done": False, "quick": 0})["daily_done"] = True
        runs_f.write_text(json.dumps(runs, indent=1))
    (state / "busy.lock").unlink(missing_ok=True)


if __name__ == "__main__":
    main(sys.argv[1:])

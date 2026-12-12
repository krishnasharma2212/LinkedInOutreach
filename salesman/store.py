"""Plain-CSV records (open them in Excel any time): the tracker (everyone you invited), the queue (who to invite next)
and the activity log (every action with its date). Paths come from the config's data_dir.

Statuses (one per person):
    invited -> accepted -> hook -> pain -> deepen -> invite -> meeting
    replied   = they wrote; our answer is not sent yet (a draft is being written / waits for approval)
    exits     = not_fit | stop (never message again) | no_reply (follow-up got no answer) | manual (you took over)
"""
from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

from .config import Config

T_FIELDS = ["name", "greet", "company", "field", "title", "linkedin", "invite_sent", "status", "notes",
            "stage_date", "followup_sent", "last_reply", "draft"]
Q_FIELDS = ["name", "greet", "company", "field", "title", "linkedin", "source"]
L_FIELDS = ["date", "time", "action", "name", "linkedin", "result"]
STAGES = ("hook", "pain", "deepen", "invite", "meeting", "not_fit", "stop")
# statuses whose inbox we watch for new replies (never: invited, stop, withdrawn)
WATCH = {"hook", "pain", "deepen", "invite", "meeting", "not_fit", "no_reply", "replied", "manual"}
OPEN_CONVERSATION = ("hook", "pain", "deepen")


class Store:
    def __init__(self, cfg: Config, today: dt.date | None = None):
        self.cfg = cfg
        self.dir = Path(cfg.data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.tracker = self.dir / "tracker.csv"
        self.queue = self.dir / "queue.csv"
        self.log_file = self.dir / "activity_log.csv"
        self.state = self.dir / "state"
        self.state.mkdir(exist_ok=True)
        self.today = today or dt.date.today()

    # ---- csv
    @staticmethod
    def read(p: Path) -> list[dict]:
        return list(csv.DictReader(open(p, encoding="utf-8-sig"))) if p.exists() else []

    @staticmethod
    def write(p: Path, rows: list[dict], fields: list[str]) -> None:
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    def people(self) -> list[dict]:
        return self.read(self.tracker)

    def save_people(self, rows: list[dict]) -> None:
        self.write(self.tracker, rows, T_FIELDS)

    def next_up(self) -> list[dict]:
        return self.read(self.queue)

    def save_queue(self, rows: list[dict]) -> None:
        self.write(self.queue, rows, Q_FIELDS)

    def log(self, action: str, row: dict, result: str) -> None:
        new = not self.log_file.exists()
        with open(self.log_file, "a", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(L_FIELDS)
            w.writerow([self.today.isoformat(), dt.datetime.now().strftime("%H:%M"), action, row.get("name", ""),
                        row.get("linkedin", ""), result])

    def actions_today(self, action: str | tuple[str, ...], result: str | None = None) -> int:
        acts = (action,) if isinstance(action, str) else action
        return sum(1 for r in self.read(self.log_file) if r["date"] == self.today.isoformat()
                   and r["action"] in acts and (result is None or r["result"] == result))

    # ---- helpers
    def note(self, row: dict, text: str) -> None:
        row["notes"] = (row["notes"] + " | " if row.get("notes") else "") + f"{self.today}: {text}"

    @property
    def paused(self) -> bool:
        return (self.state / "paused").exists()

    def require_running(self) -> None:
        if self.paused:
            raise SystemExit("PAUSED from Telegram (/pause). Nothing is sent until someone sends /resume to the bot.")


def key(url: str | None) -> str:
    return (url or "").strip().rstrip("/").lower()


def day(s: str | None) -> dt.date | None:
    return dt.date.fromisoformat(s) if s else None


def greeting(row: dict) -> str:
    """The name to greet with: the `greet` column (e.g. a vocative form your language needs) or the first name."""
    return (row.get("greet") or row.get("name", "").split(" ")[0]).strip()

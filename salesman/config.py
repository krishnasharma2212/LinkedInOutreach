"""Configuration: `salesman.toml` (what you sell, who you target, language, limits, schedule) + `.env` (secrets).

Everything the agent and the scripts need to know about YOU lives in these two files. Nothing about a person or a
company is hard-coded anywhere else.
"""
from __future__ import annotations

import datetime as dt
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(os.environ.get("SALESMAN_HOME", Path(__file__).resolve().parent.parent))


def _env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


@dataclass
class Limits:
    invites_per_day_start: int = 15      # first `ramp_days` days: a new automation pattern stays small
    invites_per_day: int = 25
    ramp_days: int = 14
    messages_per_day: int = 25           # first messages + replies + follow-ups, like a busy human
    first_messages_per_run: int = 6
    sends_per_run: int = 4
    followup_after_days: int = 4
    close_after_days: int = 7
    withdraw_invites_after_days: int = 21
    min_gap_seconds: int = 25            # random pause between two LinkedIn actions: min ..
    max_gap_seconds: int = 55            # .. max
    max_message_chars: int = 1100


@dataclass
class Schedule:
    timezone: str = "Europe/Berlin"      # the TARGETS' time zone: messages arrive in their working hours
    days: list[str] = field(default_factory=lambda: ["Mon", "Tue", "Wed", "Thu", "Fri"])
    from_hour: int = 9
    to_hour: int = 17
    check_every_hours: float = 2.0


@dataclass
class Config:
    you_name: str = "Your Name"
    linkedin_name: str = "Your Name"     # how LinkedIn shows YOUR name in a thread (tells your messages from theirs)
    company: str = ""
    offer: str = ""
    proof: list[str] = field(default_factory=list)
    meeting: str = "a 15-minute call"
    price_policy: str = "Never mention a price in a message. If they ask, say it depends on scope and offer a call."
    titles: list[str] = field(default_factory=list)
    industries: list[str] = field(default_factory=list)
    countries: list[str] = field(default_factory=list)
    company_size: str = ""
    skip: list[str] = field(default_factory=list)
    language: str = "English"
    tone: str = "warm, plain, short"
    approve_first_messages: bool = True  # every first message waits for Send on Telegram (replies ALWAYS do)
    followups: dict[str, str] = field(default_factory=dict)
    start_date: dt.date = field(default_factory=dt.date.today)
    limits: Limits = field(default_factory=Limits)
    schedule: Schedule = field(default_factory=Schedule)
    data_dir: Path = ROOT / "data"
    env: dict[str, str] = field(default_factory=dict)

    # ---- derived
    @property
    def telegram_token(self) -> str:
        return self.env.get("TELEGRAM_BOT_TOKEN", "")

    @property
    def telegram_chats(self) -> list[str]:
        return [c.strip() for c in self.env.get("TELEGRAM_CHAT_IDS", "").split(",") if c.strip()]

    def invite_limit(self, today: dt.date | None = None) -> int:
        today = today or dt.date.today()
        ramp = (today - self.start_date).days < self.limits.ramp_days
        return self.limits.invites_per_day_start if ramp else self.limits.invites_per_day


def load(path: Path | None = None) -> Config:
    """Read salesman.toml (falls back to salesman.example.toml so the demo runs out of the box) and .env."""
    path = path or (ROOT / "salesman.toml")
    if not path.exists():
        path = ROOT / "salesman.example.toml"
    raw = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    you, tg, msg = raw.get("you", {}), raw.get("targets", {}), raw.get("messages", {})
    cfg = Config(
        you_name=you.get("name", "Your Name"),
        linkedin_name=you.get("linkedin_name", you.get("name", "Your Name")),
        company=you.get("company", ""),
        offer=you.get("offer", ""),
        proof=list(you.get("proof", [])),
        meeting=you.get("meeting", "a 15-minute call"),
        price_policy=you.get("price_policy", Config.price_policy),
        titles=list(tg.get("titles", [])),
        industries=list(tg.get("industries", [])),
        countries=list(tg.get("countries", [])),
        company_size=tg.get("company_size", ""),
        skip=list(tg.get("skip", [])),
        language=msg.get("language", "English"),
        tone=msg.get("tone", "warm, plain, short"),
        approve_first_messages=bool(raw.get("approval", {}).get("first_messages", True)),
        followups=dict(raw.get("followups", {})),
        limits=Limits(**{k: v for k, v in raw.get("limits", {}).items() if k in Limits.__dataclass_fields__}),
        schedule=Schedule(**{k: v for k, v in raw.get("schedule", {}).items() if k in Schedule.__dataclass_fields__}),
    )
    sd = raw.get("limits", {}).get("start_date") or raw.get("start_date")
    if sd:
        cfg.start_date = sd if isinstance(sd, dt.date) else dt.date.fromisoformat(str(sd))
    d = raw.get("data_dir")
    if d:
        cfg.data_dir = (ROOT / d) if not Path(d).is_absolute() else Path(d)
    cfg.env = _env(ROOT / ".env")
    # environment variables win over .env (handy in CI / containers)
    for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_IDS"):
        if os.environ.get(k):
            cfg.env[k] = os.environ[k]
    return cfg

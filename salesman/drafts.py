"""Drafts: one JSON file per message the salesman wants to send. Nothing reaches LinkedIn unless its draft is `approved`.

States:  pending  (waits for a tap on Telegram)  -> approved -> sent
         revise   (you replied on Telegram "change it like this": the next run rewrites it)
         skipped | stop | superseded | failed | nomsg (closed, nothing sent)
"""
from __future__ import annotations

import datetime as dt
import json
import re
import secrets
from pathlib import Path

OPEN = ("pending", "approved", "revise")      # states that can still change
KIND = {"hook": "First message", "reply": "Reply", "followup": "Follow-up"}


class Drafts:
    def __init__(self, data_dir: Path):
        self.dir = Path(data_dir) / "drafts"

    @staticmethod
    def new_id() -> str:
        return "d" + dt.datetime.now().strftime("%m%d") + secrets.token_hex(3)

    def load(self, did: str | None) -> dict | None:
        p = self.dir / f"{did}.json"
        return json.loads(p.read_text(encoding="utf-8")) if did and p.exists() else None

    def save(self, d: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        d["updated"] = dt.datetime.now().isoformat(timespec="seconds")
        (self.dir / f"{d['id']}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")

    def all(self) -> list[dict]:
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(self.dir.glob("d*.json"))] if self.dir.exists() else []

    def open_for(self, row: dict) -> dict | None:
        d = self.load(row.get("draft"))
        return d if d and d["state"] in OPEN else None


PRICE = re.compile(r"(\d[\d.,\s]*\s?(€|eur|euro|usd|\$|£|gbp|inr|₹|rs\.?)\b)|((€|\$|£|₹)\s?\d)", re.I)
LINK = re.compile(r"https?://|www\.|\b[a-z0-9-]+\.(com|io|ai|co|net|org|dev|app)\b", re.I)


def check(text: str, stage: str, kind: str, max_chars: int = 1100) -> str | None:
    """Rules every message must pass before it can even be shown to you. Returns the problem, or None."""
    if not text:
        return None if stage in ("stop", "not_fit", "meeting") else "empty text"
    if "{" in text or "}" in text:
        return "a {placeholder} is left in the text"
    if len(text) > max_chars:
        return f"too long ({len(text)} chars): 2-4 sentences please"
    if PRICE.search(text):
        return "mentions a price: never put prices in a message"
    if kind == "hook":
        if LINK.search(text):
            return "a link in the first message: the first message only starts a conversation"
        if text.count("?") != 1:
            return f"the first message needs exactly ONE question (found {text.count('?')})"
        if len(re.findall(r"[.!?](\s|$)", text)) > 4:
            return "the first message is longer than 4 sentences"
    return None

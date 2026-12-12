"""Offline tests: no LinkedIn, no Telegram, no network.  Run: python -m pytest -q"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from salesman import browser
from salesman.config import Config, Limits
from salesman.core import Salesman
from salesman.drafts import check
from salesman.telegram import Bot

GOOD_HOOK = ("Hi Tomas, thanks for connecting! Twelve years of running freight across the Baltics is impressive. "
             "Where do most of your new clients come from these days?")


class NullBot:
    def __init__(self):
        self.sent, self.posted, self.stamped = [], [], []

    def post(self, d, status=""):
        self.posted.append((d["id"], d["state"])); return {}

    def restamp(self, d, status):
        self.stamped.append((d["id"], status))

    def send(self, text, *a, **k):
        self.sent.append(text); return {}


def make(tmp_path: Path, today=dt.date(2026, 12, 20), **kw) -> Salesman:
    cfg = Config(data_dir=tmp_path, linkedin_name="Alex Doe", start_date=dt.date(2026, 12, 15),
                 followups={"hook": "{greet}, just bumping this up.", "default": "{greet}, any thoughts?"}, **kw)
    return Salesman(cfg, bot=NullBot(), today=today)


def person(name="Tomas Kalnas", status="accepted", **kw):
    row = {"name": name, "greet": name.split()[0], "company": "Baltic Lane Freight", "field": "logistics", "title": "CEO",
           "linkedin": f"https://www.linkedin.com/in/example-{name.split()[0].lower()}", "invite_sent": "2026-12-15",
           "status": status, "notes": "", "stage_date": "", "followup_sent": "", "last_reply": "", "draft": ""}
    row.update(kw)
    return row


def write_json(tmp_path: Path, name: str, obj) -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return p


# ---------------------------------------------------------------- message rules
@pytest.mark.parametrize("text, problem", [
    ("Hi! We build websites from €499. Want a call?", "price"),
    ("Hi Tomas, see www.example.com for our work. Interested?", "link"),
    ("Hi Tomas! How are you? What do you do?", "ONE question"),
    ("Hi {name}, great company. How is it going?", "placeholder"),
    ("Hi Tomas, nice profile.", "ONE question"),
])
def test_first_message_rules_reject(text, problem):
    assert problem in (check(text, "hook", "hook") or "")


def test_good_first_message_passes():
    assert check(GOOD_HOOK, "hook", "hook") is None


def test_reply_may_have_two_questions_but_no_price():
    assert check("Got it! How many a month? And since when?", "pain", "reply") is None
    assert "price" in check("It costs 300 EUR, ok?", "invite", "reply")


def test_too_long():
    assert "too long" in check("Hi. " + "x" * 2000 + "?", "pain", "reply")


# ---------------------------------------------------------------- limits + plan
def test_invite_limit_ramps_up(tmp_path):
    s = make(tmp_path)
    assert s.cfg.invite_limit(dt.date(2026, 12, 20)) == Limits().invites_per_day_start
    assert s.cfg.invite_limit(dt.date(2027, 1, 10)) == Limits().invites_per_day


def test_followup_due_after_silence_and_closed_later(tmp_path):
    s = make(tmp_path)
    s.store.save_people([person(status="hook", stage_date="2026-12-15")])
    _, hooks, reads, fups = s.due()
    assert [r["name"] for r in fups] == ["Tomas Kalnas"]
    # follow-up sent 8 days ago, still silent -> closed as no_reply
    s.store.save_people([person(status="hook", stage_date="2026-12-01", followup_sent="2026-12-12")])
    s.close_silent(s.store.people())
    assert s.store.people()[0]["status"] == "no_reply"


def test_no_followup_if_they_replied(tmp_path):
    s = make(tmp_path)
    s.store.save_people([person(status="hook", stage_date="2026-12-15", last_reply="2026-12-16")])
    assert s.due()[3] == []


# ---------------------------------------------------------------- drafts + approval
def test_first_message_waits_for_approval(tmp_path):
    s = make(tmp_path)
    s.store.save_people([person()])
    made = s.add_drafts(write_json(tmp_path, "in.json", [{"url": person()["linkedin"], "kind": "hook", "stage": "hook",
                                                         "text": GOOD_HOOK}]))
    assert made[0]["state"] == "pending" and s.store.people()[0]["draft"] == made[0]["id"]


def test_auto_approved_first_messages_but_never_replies(tmp_path):
    s = make(tmp_path, approve_first_messages=False)
    s.store.save_people([person(), person("Eva Lindqvist", status="replied")])
    made = s.add_drafts(write_json(tmp_path, "in.json", [
        {"url": person()["linkedin"], "kind": "hook", "stage": "hook", "text": GOOD_HOOK},
        {"url": person("Eva Lindqvist")["linkedin"], "kind": "reply", "stage": "pain", "text": "Makes sense! Since when?"}]))
    assert [d["state"] for d in made] == ["approved", "pending"]


def test_salesy_draft_never_reaches_telegram(tmp_path):
    s = make(tmp_path)
    s.store.save_people([person()])
    made = s.add_drafts(write_json(tmp_path, "in.json", [{"url": person()["linkedin"], "kind": "hook", "stage": "hook",
                                                         "text": "We sell websites from €499. Call?"}]))
    assert made == [] and s.bot.posted == []


def test_stop_on_telegram_means_never_again(tmp_path):
    s = make(tmp_path)
    s.store.save_people([person()])
    d = s.add_drafts(write_json(tmp_path, "in.json", [{"url": person()["linkedin"], "kind": "hook", "stage": "hook",
                                                      "text": GOOD_HOOK}]))[0]
    d = s.drafts.load(d["id"]); d["state"] = "stop"; s.drafts.save(d)
    s.due()
    assert s.store.people()[0]["status"] == "stop"
    again = s.add_drafts(write_json(tmp_path, "in2.json", [{"url": person()["linkedin"], "kind": "reply", "stage": "pain",
                                                           "text": "Hi again! Any news?"}]))
    assert again == []


# ---------------------------------------------------------------- browser results back
def test_record_invites_and_sends(tmp_path):
    s = make(tmp_path)
    q = [{"name": "Tomas Kalnas", "greet": "Tomas", "company": "Baltic Lane Freight", "field": "logistics", "title": "CEO",
          "linkedin": person()["linkedin"], "source": "test"}]
    s.store.save_queue(q)
    s.record(write_json(tmp_path, "res.json", [{"url": q[0]["linkedin"], "r": "sent"}]))
    assert s.store.people()[0]["status"] == "invited" and s.store.next_up() == []
    s.record(write_json(tmp_path, "res2.json", [{"connections": "tomas kalnas connected"}, {"inbox": []}]))
    assert s.store.people()[0]["status"] == "accepted"
    d = s.add_drafts(write_json(tmp_path, "in.json", [{"url": q[0]["linkedin"], "kind": "hook", "stage": "hook",
                                                      "text": GOOD_HOOK}]))[0]
    d = s.drafts.load(d["id"]); d["state"] = "approved"; s.drafts.save(d)
    s.record(write_json(tmp_path, "res3.json", [{"id": d["id"], "url": q[0]["linkedin"], "r": "sent"}]))
    r = s.store.people()[0]
    assert r["status"] == "hook" and r["stage_date"] == "2026-12-20" and s.drafts.load(d["id"])["state"] == "sent"


def test_they_replied_while_sending_supersedes(tmp_path):
    s = make(tmp_path)
    s.store.save_people([person()])
    d = s.add_drafts(write_json(tmp_path, "in.json", [{"url": person()["linkedin"], "kind": "hook", "stage": "hook",
                                                      "text": GOOD_HOOK}]))[0]
    s.record(write_json(tmp_path, "res.json", [{"id": d["id"], "url": person()["linkedin"], "r": "they_replied"}]))
    assert s.drafts.load(d["id"])["state"] == "superseded" and s.store.people()[0]["status"] == "replied"


def test_inbox_reply_found_once(tmp_path):
    s = make(tmp_path)
    s.store.save_people([person(status="hook", stage_date="2026-12-18")])
    line = "Tomas Kalnas 9:12 AM Tomas: Mostly referrals. Why?"
    s.record(write_json(tmp_path, "r1.json", [{"inbox": [line]}]))
    assert s.store.people()[0]["status"] == "replied"
    s.store.save_people([dict(s.store.people()[0], status="pain")])
    s.record(write_json(tmp_path, "r2.json", [{"inbox": [line]}]))       # same message again: not a new reply
    assert s.store.people()[0]["status"] == "pain"


def test_own_message_is_not_a_reply(tmp_path):
    s = make(tmp_path)
    s.store.save_people([person(status="hook", stage_date="2026-12-18")])
    s.record(write_json(tmp_path, "r.json", [{"inbox": ["Tomas Kalnas Dec 18 You: Hi Tomas, thanks for connecting"]}]))
    assert s.store.people()[0]["status"] == "hook"


# ---------------------------------------------------------------- generated scripts + cards
def test_browser_script_has_config_and_data(tmp_path):
    s = make(tmp_path)
    s.store.save_queue([{"name": "Tomas Kalnas", "linkedin": person()["linkedin"]}])
    js = Path(s.gen("invites")).read_text(encoding="utf-8")
    assert '"me": "Alex Doe"' in js and person()["linkedin"] in js and "__DATA__" not in js and "__CFG__" not in js


def test_send_respects_daily_cap(tmp_path):
    s = make(tmp_path, limits=Limits(messages_per_day=0))
    s.store.save_people([person()])
    with pytest.raises(SystemExit):
        s.gen("send")


def test_card_escapes_html():
    card = Bot.card({"name": "<b>x</b>", "kind": "hook", "url": "u", "id": "d1", "state": "pending", "text": "a < b"})
    assert "&lt;b&gt;x&lt;/b&gt;" in card and "a &lt; b" in card


def test_no_personal_data_in_package():
    root = Path(__file__).resolve().parent.parent
    banned = ["martyn", "vilnius", "168.231", "linkdinnotify", "krishna"]
    for p in list((root / "salesman").glob("*.py")) + [root / "PLAYBOOK.md", root / "RUNBOOK.md"]:
        low = p.read_text(encoding="utf-8").lower()
        for b in banned:
            assert b not in low, f"{b} found in {p.name}"

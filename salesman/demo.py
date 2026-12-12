"""`python -m salesman demo`: the whole loop offline, in your terminal, with FICTIONAL people (no LinkedIn, no Telegram,
no AI key). It uses the real code paths (tracker, limits, drafts, checks, approval states, record) and fakes only the
two outside worlds: the browser results and the Telegram taps. The messages shown are hand-written examples of what the
agent writes following PLAYBOOK.md.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
import textwrap
import time

from .config import ROOT, load
from .core import Salesman

C = {"dim": "\033[2m", "b": "\033[1m", "blue": "\033[38;5;39m", "green": "\033[38;5;42m", "gold": "\033[38;5;221m",
     "grey": "\033[38;5;245m", "red": "\033[38;5;203m", "x": "\033[0m"}
PEOPLE = [   # fictional: names, companies and URLs are invented for the demo
    ("Tomas Kalnas", "Tomas", "Baltic Lane Freight", "logistics", "CEO", 12),
    ("Eva Lindqvist", "Eva", "Lindqvist Interiors", "interior design", "Founder", 7),
    ("Marco Bellini", "Marco", "Bellini & Co Studio", "brand design", "Owner", 9),
    ("Ingrid Vos", "Ingrid", "Vos Metalworks", "manufacturing", "CEO", 21),
    ("Lukas Weber", "Lukas", "Weber Accounting", "accounting", "Managing Partner", 14),
]
HOOKS = {
    "Tomas": ("Hi Tomas, thanks for connecting! Twelve years of running freight across the Baltics is impressive, "
              "especially through the last few years. Where do most of your new clients come from these days?"),
    "Eva": ("Hi Eva, thanks for connecting. Your Riga loft project is beautiful, the light in those photos is "
            "something else. Do most of your clients find you through referrals?"),
    "Ingrid": ("Hi Ingrid, thank you for connecting! 21 years of metalworking and still growing is rare. "
               "How do new customers usually find Vos Metalworks?"),
}


class TerminalBot:
    """Draws Telegram cards in the terminal instead of sending them."""

    def __init__(self, slow: float):
        self.slow = slow

    def _box(self, lines: list[str], colour: str) -> None:
        w = min(78, max(_width(x) for x in lines) + 4)
        print(f"{colour}╭{'─' * (w - 2)}╮{C['x']}")
        for ln in lines:
            pad = w - 4 - _width(ln)
            print(f"{colour}│{C['x']} {ln}{' ' * max(pad, 0)} {colour}│{C['x']}")
        print(f"{colour}╰{'─' * (w - 2)}╯{C['x']}")
        time.sleep(self.slow)

    def post(self, d: dict, status: str = "") -> dict:
        if d["kind"] == "reply":
            lines = [f"{C['b']}💬 {d['name']} replied{C['x']}  {C['dim']}({d.get('company')}){C['x']}", "",
                     f"{C['dim']}They wrote:{C['x']}"]
            lines += [f"{C['grey']}▍ {w}{C['x']}" for w in textwrap.wrap(d.get("their_last", ""), 66)]
            lines += ["", f"{C['dim']}Will send (stage: {d.get('stage')}):{C['x']}"]
        else:
            lines = [f"{C['b']}👋 First message for {d['name']}{C['x']}  {C['dim']}({d.get('company')}){C['x']}", ""]
        for w in textwrap.wrap(d["text"], 66):
            lines.append(f"{C['blue']}▍{C['x']} {w}")
        lines += ["", f"{C['green']}[ ✅ Send ]{C['x']}   [ ⏭ Skip ]   {C['red']}[ 🛑 Stop ]{C['x']}"]
        print(f"\n{C['grey']}Telegram · AI Salesman{C['x']}")
        self._box(lines, C["blue"])
        return {}

    def restamp(self, d: dict, status: str) -> None:
        print(f"   {C['grey']}↳ {_strip(status)}{C['x']}")

    def send(self, text: str, *a, **k) -> dict:
        print(f"\n{C['grey']}Telegram · AI Salesman{C['x']}\n{C['gold']}●{C['x']} {_strip(text)}")
        time.sleep(self.slow / 2)
        return {}


def _strip(s: str) -> str:
    import re
    return re.sub(r"<[^>]+>|\033\[[0-9;]*m", "", s)


def _width(s: str) -> int:
    """terminal columns: wide/emoji characters take 2, variation selectors and joiners 0"""
    import unicodedata
    n = 0
    for ch in _strip(s):
        o = ord(ch)
        if o in (0xFE0F, 0x200D) or unicodedata.combining(ch):
            continue
        n += 2 if (unicodedata.east_asian_width(ch) in ("W", "F") or 0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF
                   or 0x23E9 <= o <= 0x23FA) else 1
    return n


def step(title: str, slow: float) -> None:
    print(f"\n{C['b']}{C['gold']}▸ {title}{C['x']}")
    time.sleep(slow)


def run() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    slow = 0.0 if "--fast" in sys.argv else 0.8
    cfg = load()
    cfg.data_dir = ROOT / "data" / "demo"
    shutil.rmtree(cfg.data_dir, ignore_errors=True)
    cfg.start_date = dt.date.today() - dt.timedelta(days=2)
    s = Salesman(cfg, bot=TerminalBot(slow))
    q = [{"name": n, "greet": g, "company": c, "field": f, "title": t, "linkedin": f"https://www.linkedin.com/in/example-{g.lower()}",
          "source": "demo"} for n, g, c, f, t, _ in PEOPLE]
    s.store.save_queue(q)
    print(f"{C['b']}AI Salesman for LinkedIn · offline demo{C['x']}  {C['dim']}(fictional people; nothing leaves this computer){C['x']}")

    step("1 · Dhoondhta (find): invite today's people from the queue", slow)
    print(f"   daily invite limit while the account warms up: {cfg.invite_limit(s.today)}")
    s.gen("invites")
    res = [{"url": r["linkedin"], "r": "sent"} for r in q]
    _record(s, res)

    step("2 · Two days later: who accepted?", slow)
    _record(s, [{"connections": " ".join(n for n, *_ in PEOPLE[:4]) + " connected"}, {"inbox": []}])

    step("3 · Padhta (read): their profile + company page, for the first message", slow)
    s.gen("info")
    print(f"   {C['dim']}(Claude reads each profile and company page, then follows PLAYBOOK.md){C['x']}")

    step("4 · Likhta (write): one compliment + one question. No pitch, no link, no price.", slow)
    t = s.store.people()
    bad = {"url": next(r["linkedin"] for r in t if r["greet"] == "Marco"), "kind": "hook", "stage": "hook",
           "text": "Hi Marco! We build websites for studios like yours, from 499 EUR. Want a quick call? www.example.com"}
    print(f"   {C['red']}A salesy draft is rejected before you ever see it:{C['x']}")
    _drafts(s, [bad])
    drafts = [{"url": r["linkedin"], "kind": "hook", "stage": "hook", "text": HOOKS[r["greet"]],
               "note": "fact used: years in business from the company page"} for r in t if r["greet"] in HOOKS]
    made = _drafts(s, drafts)

    step("5 · You decide on Telegram: Send · Skip · Stop", slow)
    for d, act in zip(made, ("approved", "approved", "skipped")):
        d = s.drafts.load(d["id"]); d["state"] = act; d["decided_by"] = "you"; s.drafts.save(d)
        print(f"   {d['name']}: {C['green'] if act == 'approved' else C['grey']}{act}{C['x']}")
        time.sleep(slow / 3)

    step("6 · Bhejta (send): only approved messages, into empty threads, with human pauses", slow)
    s.gen("send")
    sent = [{"id": d["id"], "url": d["url"], "r": "sent"} for d in s.drafts.all() if d["state"] == "approved"]
    _record(s, sent)

    step("7 · Next day: Tomas replied", slow)
    tomas = next(r for r in s.store.people() if r["greet"] == "Tomas")
    _record(s, [{"inbox": [f"Tomas Kalnas 9:12 AM Tomas: Mostly referrals, honestly. Why do you ask?"]}])
    reply = {"url": tomas["linkedin"], "kind": "reply", "stage": "pain",
             "their_last": "Mostly referrals, honestly. Why do you ask?",
             "text": ("Referrals are the best kind of client! I ask because most logistics owners I talk to say the same, "
                      "and that it makes the pipeline feel a bit random. Is that true for you too, or is it steady?")}
    _drafts(s, [reply])

    step("Numbers", slow)
    st = s.stats()
    print(json.dumps({k: st[k] for k in ("invited_total", "status", "today", "drafts")}, indent=1))
    print(f"\n{C['b']}That's the loop.{C['x']} The real run does the same in your own Chrome, a few people a day.")


def _record(s: Salesman, res: list) -> None:
    p = s.out / "demo_result.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(res), encoding="utf-8")
    s.record(p)


def _drafts(s: Salesman, items: list) -> list:
    p = s.out / "demo_drafts.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return s.add_drafts(p)

"""python -m salesman <command>

  plan                     what today needs (replies to read, changes asked, first messages, sends, follow-ups)
  gen <step> [N]           write a browser script for Claude Code to run: check | invites | read | info | send
  draft <file.json>        hand in messages the agent wrote -> they arrive on Telegram for approval
  drafts [state]           list drafts (pending / approved / revise / sent ...)
  record <file.json>       apply a browser script's result (accepted, replies, sent, invited)
  set <url> <status> [note]  manual change: stop | manual | meeting | not_fit ...
  stats                    numbers (also written to data/summary.json)
  poll                     read Telegram taps and replies (the scheduler runs this every tick, no AI needed)
  tg test | tg setup | tg add <chat_id>    Telegram helpers
  demo                     the whole loop offline with fictional people (no LinkedIn, no Telegram)
"""
from __future__ import annotations

import json
import sys

from .config import load


def main(argv: list[str]) -> None:
    a = argv or ["plan"]
    if a[0] in ("-h", "--help", "help"):
        print(__doc__); return
    if a[0] == "demo":
        from .demo import run
        run(); return
    from .core import Salesman
    cfg = load()
    s = Salesman(cfg)
    cmd = a[0]
    if cmd == "plan":
        p = s.plan()
        if p["paused"]:
            print("*** PAUSED from Telegram: do nothing except the report. ***")
        print(f"Day {p['day']}. Invites today {p['invite_limit'] - p['invites_left']}/{p['invite_limit']}. Queue {p['queue']}.")
        print(f"1. Replies to read + answer (gen read -> draft): {len(p['replies_to_read'])}", p["replies_to_read"])
        print(f"2. Changes asked on Telegram (rewrite -> draft with \"revises\"): {len(p['changes_asked'])}")
        for x in p["changes_asked"]:
            print(f"   {x['id']} {x['name']}: change = {x['change']!r} | old = {x['old']!r}")
        print(f"3. First messages to write (gen info -> draft, kind hook): {len(p['first_messages_to_write'])}",
              p["first_messages_to_write"])
        print(f"4. Waiting for a tap on Telegram: {p['waiting_on_telegram']}")
        print(f"5. Ready to send (gen send): {p['ready_to_send']} approved + {len(p['followups_due'])} follow-ups due",
              p["followups_due"])
        if p["withdraw"]:
            print("Withdraw (invite older than the limit):", p["withdraw"])
        if p["queue"] < 30:
            print("QUEUE LOW: find new people (RUNBOOK: Finding people).")
    elif cmd == "gen":
        s.gen(*a[1:])
    elif cmd == "draft":
        s.add_drafts(a[1])
    elif cmd == "drafts":
        for x in s.drafts.all():
            if len(a) > 1 and x["state"] != a[1]:
                continue
            extra = f"  CHANGE ASKED: {x.get('revise_note')}" if x["state"] == "revise" else ""
            print(f"{x['id']} {x['state']:10} {x['kind']:8} {x.get('stage', ''):8} {x['name']}: {x['text'][:80]!r}{extra}")
    elif cmd == "record":
        print(json.dumps(s.record(a[1]), indent=1, ensure_ascii=False))
    elif cmd == "set":
        s.set_status(*a[1:])
    elif cmd == "stats":
        print(json.dumps(s.stats(), indent=1, ensure_ascii=False))
    elif cmd == "poll":
        s.bot.poll()
    elif cmd == "tg":
        sub = a[1] if len(a) > 1 else "test"
        if sub == "test":
            print(s.bot.send("✅ <b>Test</b>: your AI salesman is connected. Drafts will arrive here."))
        elif sub == "setup":
            for u in s.bot.api("getUpdates", timeout=0):
                m = u.get("message") or {}
                if m.get("chat"):
                    f = m.get("from", {})
                    cid = str(m["chat"]["id"])
                    print(f"{cid:>14}  {'ALLOWED' if cid in cfg.telegram_chats else 'not allowed':12} "
                          f"{f.get('first_name', '')} @{f.get('username', '')}")
            print("Add a chat: put its id in TELEGRAM_CHAT_IDS in .env (comma separated).")
        elif sub == "add":
            print("Edit .env: TELEGRAM_CHAT_IDS=" + ",".join(cfg.telegram_chats + [a[2]]))
    else:
        print(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])

"""The salesman's day: what is due, the browser steps, drafts in, results back. See RUNBOOK.md for the routine.

Conversation flow (PLAYBOOK.md): accepted -> hook -> pain -> deepen -> invite -> meeting   (or not_fit / stop)
Every message is a draft; first messages and replies wait for a Send tap on Telegram (first messages can be set to
auto-approve in salesman.toml, replies never). One fixed follow-up after N days of silence, then the conversation is
closed as no_reply. Daily caps for invites and messages; a newly started account ramps up slowly.
"""
from __future__ import annotations

import datetime as dt
import json
from collections import Counter
from pathlib import Path

from . import browser
from .config import Config
from .drafts import KIND, Drafts, check
from .store import OPEN_CONVERSATION, STAGES, T_FIELDS, WATCH, Store, day, greeting, key


class Salesman:
    def __init__(self, cfg: Config, bot=None, today: dt.date | None = None):
        self.cfg = cfg
        self.store = Store(cfg, today)
        self.drafts = Drafts(cfg.data_dir)
        self.today = self.store.today
        if bot is None:
            from .telegram import Bot
            bot = Bot(cfg, self.store, self.drafts)
        self.bot = bot
        self.out = Path(cfg.data_dir) / "runs"

    # ------------------------------------------------------------------ what is due
    def apply_decisions(self, people: list[dict]) -> list[dict]:
        """Telegram taps that change a person: Stop -> status stop (never again); Skip -> manual (you took over)."""
        by, changed = {key(r["linkedin"]): r for r in people}, False
        for d in self.drafts.all():
            if d["state"] in ("stop", "skipped") and not d.get("applied"):
                r = by.get(key(d["url"]))
                if r and r.get("draft") == d["id"]:
                    r["draft"] = ""
                    r["status"] = "stop" if d["state"] == "stop" else "manual"
                    self.store.note(r, f"{d['state']} on Telegram by {d.get('decided_by', '')}")
                    self.store.log("status", r, r["status"])
                d["applied"] = True
                self.drafts.save(d)
                changed = True
        if changed:
            self.store.save_people(people)
        return people

    def due(self):
        t = self.apply_decisions(self.store.people())
        hooks = [r for r in t if r["status"] == "accepted" and not self.drafts.open_for(r)]
        reads = [r for r in t if r["status"] == "replied" and not self.drafts.open_for(r)]
        fups = []
        for r in t:
            sd, lr = day(r.get("stage_date")), day(r.get("last_reply"))
            if (r["status"] in OPEN_CONVERSATION and sd and not r.get("followup_sent") and not self.drafts.open_for(r)
                    and (self.today - sd).days >= self.cfg.limits.followup_after_days and not (lr and lr >= sd)):
                fups.append(r)
        return t, hooks, reads, fups

    def close_silent(self, t: list[dict]) -> None:
        n = 0
        for r in t:
            fs, lr = day(r.get("followup_sent")), day(r.get("last_reply"))
            if (r["status"] in OPEN_CONVERSATION and fs and (self.today - fs).days >= self.cfg.limits.close_after_days
                    and not (lr and lr >= fs)):
                r["status"] = "no_reply"
                self.store.log("status", r, "no_reply")
                n += 1
        if n:
            self.store.save_people(t)

    def invites_left(self) -> int:
        return self.cfg.invite_limit(self.today) - self.store.actions_today("invite", "sent")

    def plan(self) -> dict:
        t, hooks, reads, fups = self.due()
        self.close_silent(t)
        ds = self.drafts.all()
        p = {
            "paused": self.store.paused,
            "day": (self.today - self.cfg.start_date).days + 1,
            "invite_limit": self.cfg.invite_limit(self.today), "invites_left": self.invites_left(),
            "queue": len(self.store.next_up()),
            "replies_to_read": [r["name"] for r in reads],
            "changes_asked": [{"id": x["id"], "name": x["name"], "change": x.get("revise_note", ""), "old": x["text"]}
                              for x in ds if x["state"] == "revise"],
            "first_messages_to_write": [r["name"] for r in hooks],
            "waiting_on_telegram": sum(1 for x in ds if x["state"] == "pending"),
            "ready_to_send": sum(1 for x in ds if x["state"] == "approved"),
            "followups_due": [r["name"] for r in fups],
            "withdraw": [r["name"] for r in t if r["status"] == "invited" and day(r.get("invite_sent"))
                         and (self.today - day(r["invite_sent"])).days >= self.cfg.limits.withdraw_invites_after_days],
        }
        return p

    # ------------------------------------------------------------------ browser steps
    def gen(self, kind: str, *args) -> Path:
        self.out.mkdir(parents=True, exist_ok=True)
        if kind == "check":
            body, data = browser.CHECK, []
        elif kind == "invites":
            self.store.require_running()
            left = self.invites_left()
            n = min(int(args[0]) if args else left, left)
            q = [r for r in self.store.next_up() if r.get("linkedin")][:max(n, 0)]
            if not q:
                raise SystemExit("Nothing to invite (daily limit reached or the queue is empty).")
            body, data = browser.INVITE, [{"url": r["linkedin"]} for r in q]
            print(f"{len(q)} invites:", ", ".join(r["name"] for r in q))
        elif kind == "read":
            t, hooks, reads, fups = self.due()
            urls = {key(u) for u in args}
            rows = [r for r in t if key(r["linkedin"]) in urls] if urls else reads
            if not rows:
                raise SystemExit("No replies to read.")
            body, data = browser.READ, [browser.target(r) for r in rows]
            print(f"{len(rows)} threads to read:", ", ".join(r["name"] for r in rows))
        elif kind == "info":
            t, hooks, *_ = self.due()
            hooks = hooks[:int(args[0]) if args else self.cfg.limits.first_messages_per_run]
            if not hooks:
                raise SystemExit("No first messages to write.")
            body, data = browser.INFO, [browser.target(r, company=r["company"]) for r in hooks]
            print(f"{len(hooks)} people need a first message:", ", ".join(r["name"] for r in hooks))
        elif kind == "send":
            self.store.require_running()
            t, hooks, reads, fups = self.due()
            self.close_silent(t)
            by = {key(r["linkedin"]): r for r in t}
            for r in fups:                                  # due follow-ups become approved drafts (your fixed text)
                d = self.followup_draft(r)
                if d:
                    r["draft"] = d["id"]
            if fups:
                self.store.save_people(t)
            done = self.store.actions_today(("hook", "reply", "followup"))
            n = min(int(args[0]) if args else self.cfg.limits.sends_per_run, self.cfg.limits.messages_per_day - done)
            if n <= 0:
                raise SystemExit(f"Daily message cap reached ({self.cfg.limits.messages_per_day}). The rest goes tomorrow.")
            ds = sorted((x for x in self.drafts.all() if x["state"] == "approved" and key(x["url"]) in by),
                        key=lambda x: x.get("created", ""))[:n]
            if not ds:
                raise SystemExit("Nothing approved to send.")
            body = browser.SEND
            data = [browser.target(by[key(x["url"])], id=x["id"], kind=x["kind"], text=x["text"]) for x in ds]
            print(f"{len(ds)} to send:", ", ".join(f"{x['name']} ({x['kind']}/{x['stage']})" for x in ds))
        else:
            raise SystemExit(f"Unknown step: {kind} (check | invites | read | info | send)")
        p = self.out / f"run_{kind}.js"
        p.write_text(browser.script(self.cfg, body, data), encoding="utf-8")
        print("Run it with browser_run_code_unsafe, filename =", p)
        return p

    def followup_draft(self, r: dict) -> dict | None:
        tpl = self.cfg.followups.get(r["status"]) or self.cfg.followups.get("default")
        if not tpl:
            print("No follow-up text for", r["name"], r["status"], "(add [followups] to salesman.toml)")
            return None
        d = {"id": self.drafts.new_id(), "url": r["linkedin"], "name": r["name"], "company": r.get("company", ""),
             "kind": "followup", "stage": r["status"],
             "text": tpl.replace("{greet}", greeting(r)).replace("{field}", r.get("field", "")),
             "note": "Your fixed follow-up text (salesman.toml). Goes out by itself.", "state": "approved",
             "created": dt.datetime.now().isoformat(timespec="seconds")}
        self.drafts.save(d)
        return d

    # ------------------------------------------------------------------ drafts in (from the agent)
    def add_drafts(self, path: str | Path) -> list[dict]:
        items = json.loads(Path(path).read_text(encoding="utf-8"))
        items = [items] if isinstance(items, dict) else items
        t = self.apply_decisions(self.store.people())
        by = {key(r["linkedin"]): r for r in t}
        made = []
        for it in items:
            r = by.get(key(it.get("url")))
            kind, stage = it.get("kind", "reply"), it.get("stage")
            text = (it.get("text") or it.get("suggested_reply") or "").strip()
            if not r:
                print("SKIP (not in tracker):", it.get("url")); continue
            if r["status"] == "stop":
                print("SKIP (stop: never message):", r["name"]); continue
            if kind not in ("hook", "reply") or stage not in STAGES:
                print("SKIP (bad kind/stage):", r["name"], kind, stage); continue
            err = check(text, stage, kind, self.cfg.limits.max_message_chars)
            if err:
                print("FIX AND RESEND:", r["name"], "->", err); continue
            for old in self.drafts.all():                  # a newer version replaces older open drafts
                if key(old["url"]) == key(r["linkedin"]) and old["state"] in ("pending", "approved", "revise"):
                    old["state"] = "superseded"
                    self.drafts.save(old)
                    self.bot.restamp(old, "↪️ Replaced by a newer version (below).")
            d = {"id": self.drafts.new_id(), "url": r["linkedin"], "name": r["name"], "company": r.get("company", ""),
                 "kind": kind, "stage": stage, "text": text, "text_en": it.get("text_en", ""),
                 "their_last": it.get("their_last", ""), "their_en": it.get("their_en", ""), "note": it.get("note", ""),
                 "hot": bool(it.get("hot")), "revises": it.get("revises", ""),
                 "created": dt.datetime.now().isoformat(timespec="seconds")}
            if not text:                                    # e.g. "please don't write": no message, just the stage
                d["state"] = "nomsg"; r["status"] = stage; r["draft"] = ""
                self.store.note(r, f"{stage} ({it.get('note', '')})"); self.store.log("status", r, stage)
                self.drafts.save(d); self.bot.post(d, f"ℹ️ No message sent. Marked <b>{stage}</b>.")
                continue
            auto = kind == "hook" and not self.cfg.approve_first_messages
            d["state"] = "approved" if auto else "pending"
            r["draft"] = d["id"]
            if d["hot"]:
                self.store.note(r, f"HOT: {it.get('note', '')}")
            self.drafts.save(d)
            self.bot.post(d, "🤖 Goes out by itself at the next send (first messages auto-approved)." if auto else "")
            self.drafts.save(d)
            self.store.log("draft", r, f"{kind}/{stage}")
            made.append(d)
            print(f"{d['id']} {d['state']:8} {r['name']} {kind}/{stage}{'  HOT' if d['hot'] else ''}")
        self.store.save_people(t)
        return made

    # ------------------------------------------------------------------ results back (from the browser)
    def record(self, path: str | Path) -> dict:
        from .store import Q_FIELDS  # noqa: F401  (kept for readers: the queue's columns)
        res = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(res, str):
            res = json.loads(res)
        t, q = self.apply_decisions(self.store.people()), self.store.next_up()
        byk = {key(r["linkedin"]): r for r in t}
        sent_lines, alerts = [], []
        for x in res:
            if "connections" in x:                          # check: who accepted
                text = _norm(x["connections"])
                for r in t:
                    if r["status"] == "invited" and _norm(r["name"]) in text:
                        r["status"] = "accepted"; self.store.log("accepted", r, "connected"); print("ACCEPTED:", r["name"])
                continue
            if "inbox" in x:                                # check: who replied
                alerts += self._inbox(x["inbox"], t)
                continue
            url, r_ = x.get("url"), x.get("r")
            if x.get("id"):                                 # a draft we tried to send
                d, r = self.drafts.load(x["id"]), byk.get(key(url))
                if not d or not r:
                    print("CHECK: unknown draft result", x); continue
                now = dt.datetime.now().strftime("%d %b %H:%M")
                if r_ in ("sent", "sent_unverified"):
                    d["state"], d["sent_at"] = "sent", now
                    if d["kind"] == "followup":
                        r["followup_sent"] = self.today.isoformat()
                    else:
                        r["status"], r["stage_date"] = d["stage"], self.today.isoformat()
                    r["draft"] = ""
                    self.store.log(d["kind"], r, f"{d['stage']}:{r_}")
                    sent_lines.append(f"✅ {r['name']}: {KIND.get(d['kind'], d['kind']).lower()} ({d['stage']})")
                    self.bot.restamp(d, f"✅ Sent on LinkedIn {now}.")
                elif r_ == "they_replied":                  # they wrote first: never send the old text
                    d["state"] = "superseded"; r["status"], r["last_reply"], r["draft"] = "replied", self.today.isoformat(), ""
                    self.store.log("reply_found", r, "while_sending"); alerts.append(r["name"])
                    self.bot.restamp(d, "⏸ Not sent: they wrote something new. A new suggestion follows.")
                elif r_ in ("already_answered", "thread_not_empty"):
                    d["state"] = "superseded"; r["draft"] = ""
                    if r["status"] == "accepted":
                        r["status"] = "manual"
                    self.store.note(r, "you already wrote by hand"); self.store.log("message", r, r_)
                    self.bot.restamp(d, "⏸ Not sent: you already wrote to them on LinkedIn.")
                else:                                       # browser trouble: one more try next run, then hand over
                    d["tries"] = d.get("tries", 0) + 1
                    if d["tries"] >= 2:
                        d["state"] = "failed"; r["draft"] = ""
                        self.bot.send(f"⚠️ Could not send to <b>{r['name']}</b> ({r_}). Please check LinkedIn by hand.")
                    self.store.log("message", r, r_); print("CHECK:", r["name"], r_)
                self.drafts.save(d)
                continue
            qr = next((z for z in q if key(z["linkedin"]) == key(url)), {"linkedin": url, "name": url})
            if r_ in ("sent", "pending_already", "connected_already"):
                nr = {k: qr.get(k, "") for k in T_FIELDS}
                nr.update(invite_sent=self.today.isoformat(), status="accepted" if r_ == "connected_already" else "invited")
                t.append(nr); byk[key(url)] = nr
                q = [z for z in q if key(z["linkedin"]) != key(url)]
            elif r_ in ("no_invite_dialog", "dialog_wrong_person"):
                q = [z for z in q if key(z["linkedin"]) != key(url)]
            self.store.log("invite", qr, r_)
            if r_ == "LIMIT":
                print("LinkedIn invite LIMIT hit: no more invites today.")
        self.store.save_people(t); self.store.save_queue(q)
        if alerts:
            self.bot.send("📩 <b>New LinkedIn reply</b> from " + ", ".join(alerts) + ". A suggested answer follows soon.")
        if sent_lines:
            self.bot.send("LinkedIn, sent just now:\n" + "\n".join(sent_lines))
        return self.stats()

    def _inbox(self, items: list, t: list[dict]) -> list[str]:
        import re
        seen_f = self.store.state / "seen_replies.json"
        seen = json.loads(seen_f.read_text(encoding="utf-8")) if seen_f.exists() else {}
        watch = {_norm(r["name"]): r for r in t if r["status"] in WATCH}
        alerts = []
        for c in items:
            c = c.get("t", "") if isinstance(c, dict) else c
            for nm, r in watch.items():
                if nm not in _norm(c):
                    continue
                after = _norm(c).split(nm)[-1].strip()
                if re.match(r"^.{0,30}?\byou:", after):     # "<name> Dec 5 You: ..." = our own last message
                    continue
                m = re.search(r"([^\W\d_]+): (.{1,50})", after)
                snip = m.group(2) if m else re.sub(r"[\d:]+", "", after)[-50:]
                if seen.get(key(r["linkedin"])) == snip:     # same message as last time: already handled
                    continue
                seen[key(r["linkedin"])] = snip
                od = self.drafts.open_for(r)                 # anything we were about to send is out of date now
                if od:
                    od["state"] = "superseded"; self.drafts.save(od)
                    self.bot.restamp(od, "↪️ Not sent: they wrote again. A new suggestion follows.")
                r["status"], r["last_reply"], r["draft"] = "replied", self.today.isoformat(), ""
                self.store.log("reply_found", r, "inbox"); print("REPLY:", r["name"], "|", c[:120])
                alerts.append(r["name"])
        seen_f.write_text(json.dumps(seen, indent=1, ensure_ascii=False), encoding="utf-8")
        (self.store.state / "last_check.txt").write_text(dt.datetime.now().isoformat(timespec="seconds"))
        return alerts

    # ------------------------------------------------------------------ manual + numbers
    def set_status(self, url: str, status: str, note: str = "") -> None:
        t = self.store.people()
        for r in t:
            if key(r["linkedin"]) == key(url):
                r["status"] = status
                if note:
                    self.store.note(r, note)
                if status in ("stop", "manual", "meeting"):
                    d = self.drafts.open_for(r)
                    if d:
                        d["state"] = "superseded"; self.drafts.save(d)
                        self.bot.restamp(d, f"↪️ Not needed: status set to {status}.")
                    r["draft"] = ""
                self.store.log("status", r, status)
        self.store.save_people(t)

    def stats(self) -> dict:
        t, q = self.store.people(), self.store.next_up()
        c = Counter(r["status"] for r in t)
        ds = self.drafts.all()
        a = self.store.actions_today
        s = {"date": self.today.isoformat(), "day": (self.today - self.cfg.start_date).days + 1,
             "invited_total": len(t), "status": dict(c), "queue_left": len(q),
             "today": {"invites_sent": a("invite", "sent"), "accepted_found": a("accepted"), "hooks_sent": a("hook"),
                       "replies_sent": a("reply"), "followups_sent": a("followup"), "replies_found": a("reply_found")},
             "drafts": {"waiting_for_approval": sum(1 for x in ds if x["state"] == "pending"),
                        "approved_not_sent": sum(1 for x in ds if x["state"] == "approved")},
             "accept_rate": f"{len(t) - c.get('invited', 0)}/{len(t)}"}
        (Path(self.cfg.data_dir) / "summary.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        return s


def _norm(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(ch)).strip()

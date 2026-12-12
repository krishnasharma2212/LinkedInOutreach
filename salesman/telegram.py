"""Telegram approval bot. Every draft arrives as a card with three buttons:

    ✅ Send   -> approved, goes out at the next run
    ⏭ Skip   -> nothing is sent; the person is left to you (you still hear if they write again)
    🛑 Stop   -> never message this person again

Reply (swipe left) to a card with plain words ("shorter", "mention their new warehouse") and the next run rewrites it.
Chat commands: /status /pending /pause /resume /id /help. The bot is private: only chat IDs in .env can press buttons.
Uses only the Bot API over HTTPS (no extra packages). The token never appears in logs or errors.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import urllib.error
import urllib.request

from .config import Config
from .drafts import KIND, OPEN, Drafts
from .store import Store

esc = lambda s: html.escape(str(s or ""), quote=False)  # noqa: E731


class Bot:
    def __init__(self, cfg: Config, store: Store, drafts: Drafts):
        self.cfg, self.store, self.drafts = cfg, store, drafts
        self.when = (f"at the next run ({'/'.join(cfg.schedule.days)} {cfg.schedule.from_hour}:00-"
                     f"{cfg.schedule.to_hour}:00 {cfg.schedule.timezone})")

    # ---- API
    def api(self, method: str, **params):
        if not self.cfg.telegram_token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN missing (.env)")
        req = urllib.request.Request(f"https://api.telegram.org/bot{self.cfg.telegram_token}/{method}",
                                     data=json.dumps(params).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:      # never include the URL: it contains the token
            raise RuntimeError(f"{method} failed: {e.code} {e.read().decode(errors='replace')[:300]}") from None
        if not res.get("ok"):
            raise RuntimeError(f"{method} failed: {res}")
        return res["result"]

    def send(self, text: str, buttons=None, chats=None, reply_to=None) -> dict:
        """HTML message to every allowed chat. Never raises: an alert must not break a run."""
        out = {}
        for c in chats or self.cfg.telegram_chats:
            p = dict(chat_id=c, text=text[:4000], parse_mode="HTML", disable_web_page_preview=True)
            if buttons:
                p["reply_markup"] = {"inline_keyboard": buttons}
            if reply_to:
                p["reply_parameters"] = {"message_id": reply_to, "allow_sending_without_reply": True}
            try:
                out[c] = self.api("sendMessage", **p)["message_id"]
            except Exception as e:  # noqa: BLE001
                print("Telegram send failed:", e)
        return out

    # ---- cards
    @staticmethod
    def card(d: dict, status: str = "") -> str:
        L = []
        if d.get("hot"):
            L += ["🔥 <b>HOT: answer this one yourself soon</b>", ""]
        who = f"<b>{esc(d['name'])}</b>" + (f" ({esc(d.get('company'))})" if d.get("company") else "")
        L.append(f"💬 {who} replied" if d["kind"] == "reply" else f"👋 {KIND.get(d['kind'], d['kind'])} for {who}")
        if d.get("their_last"):
            L += ["", "<b>They wrote:</b>", f"<blockquote>{esc(d['their_last'])}</blockquote>"]
            if d.get("their_en"):
                L.append(f"<i>In English: {esc(d['their_en'])}</i>")
        if d.get("text"):
            L += ["", f"<b>Will send</b> (stage: {esc(d.get('stage'))}):", f"<blockquote>{esc(d['text'])}</blockquote>"]
            if d.get("text_en"):
                L.append(f"<i>In English: {esc(d['text_en'])}</i>")
        else:
            L += ["", f"<b>No message.</b> Stage: {esc(d.get('stage'))}"]
        if d.get("note"):
            L += ["", f"📝 {esc(d['note'])}"]
        L.append(f"<a href=\"{esc(d['url'])}\">Open profile</a> · id {d['id']}")
        if status:
            L += ["", status]
        elif d["state"] == "pending":
            L += ["", "Tap <b>Send</b>, <b>Skip</b> or <b>Stop</b>. To change it, reply to this message and say how."]
        return "\n".join(L)

    @staticmethod
    def buttons(d: dict):
        return [[{"text": "✅ Send", "callback_data": f"ok:{d['id']}"},
                 {"text": "⏭ Skip", "callback_data": f"skip:{d['id']}"},
                 {"text": "🛑 Stop", "callback_data": f"stop:{d['id']}"}]]

    def post(self, d: dict, status: str = "") -> dict:
        ids = self.send(self.card(d, status), self.buttons(d) if d["state"] == "pending" else None)
        d.setdefault("tg", {}).update(ids)
        return ids

    def restamp(self, d: dict, status: str) -> None:
        """Replace the buttons on every copy of a card with a status line."""
        for chat, mid in (d.get("tg") or {}).items():
            try:
                self.api("editMessageText", chat_id=chat, message_id=mid, text=self.card(d, status)[:4000],
                         parse_mode="HTML", disable_web_page_preview=True)
            except Exception as e:  # noqa: BLE001
                print("edit failed:", e)

    # ---- polling (the scheduler calls this every tick; no AI needed)
    def poll(self) -> int:
        off_f = self.store.state / "tg_offset.txt"
        off = int(off_f.read_text().strip() or 0) if off_f.exists() else 0
        try:
            ups = self.api("getUpdates", offset=off, timeout=0, allowed_updates=["message", "callback_query"])
        except Exception as e:  # noqa: BLE001
            print("POLL_FAILED", e)
            ups = []
        for u in ups:
            try:
                self.handle(u)
            except Exception as e:  # noqa: BLE001
                print("update failed:", e)
            off_f.write_text(str(u["update_id"] + 1))
        n = sum(1 for d in self.drafts.all() if d["state"] == "approved")
        print(f"APPROVED_WAITING={n}")
        return n

    def handle(self, u: dict) -> None:
        cq = u.get("callback_query")
        if cq:
            chat = str(cq["message"]["chat"]["id"])
            act, _, did = (cq.get("data") or "").partition(":")
            d = self.drafts.load(did)
            if chat not in self.cfg.telegram_chats:
                msg = "Not allowed."
            elif not d:
                msg = "This draft is gone."
            elif d["state"] not in OPEN:
                msg = f"Already {d['state']}."
            else:
                by, now = cq["from"].get("first_name", ""), dt.datetime.now().strftime("%d %b %H:%M")
                d["decided_by"], d["decided_at"] = by, now
                if act == "ok":
                    d["state"], msg = "approved", "Approved. It goes out " + self.when
                    status = f"✅ Approved by {esc(by)} {now}. Goes out {self.when}."
                elif act == "skip":
                    d["state"], msg = "skipped", "Skipped. Nothing will be sent."
                    status = f"⏭ Skipped by {esc(by)} {now}. Nothing sent; it's yours to answer by hand."
                else:
                    d["state"], msg = "stop", "Stopped. This person will never get a message again."
                    status = f"🛑 Stopped by {esc(by)} {now}. Never message this person again."
                self.drafts.save(d)
                self.restamp(d, status)
            self.api("answerCallbackQuery", callback_query_id=cq["id"], text=msg[:190])
            return
        m = u.get("message") or {}
        chat, text = str(m.get("chat", {}).get("id", "")), (m.get("text") or "").strip()
        group = m.get("chat", {}).get("type") in ("group", "supergroup")
        if not chat or (group and not text.startswith("/") and not m.get("reply_to_message")):
            return                                       # normal group talk: stay quiet
        if chat not in self.cfg.telegram_chats:
            if not group:
                self.send(f"This bot is private. Your chat ID is <code>{chat}</code>: add it to TELEGRAM_CHAT_IDS "
                          f"in .env to use it.", chats=[chat])
            return
        if text.startswith("/"):
            return self.command(chat, text.split()[0].split("@")[0].lower())
        rt = m.get("reply_to_message")
        if rt and text:
            d = next((x for x in self.drafts.all() if str((x.get("tg") or {}).get(chat)) == str(rt["message_id"])), None)
            if d and d["state"] in OPEN:
                d["state"], d["revise_note"] = "revise", text
                self.drafts.save(d)
                self.restamp(d, f"✏️ Change asked: <i>{esc(text)}</i>\nA new version comes {self.when}.")
                self.send("✏️ Got it. A new version comes " + self.when + ".", chats=[chat], reply_to=m["message_id"])
            elif d:
                self.send(f"That draft is already {d['state']}.", chats=[chat], reply_to=m["message_id"])
            return
        if not group:
            self.send(HELP, chats=[chat])

    def command(self, chat: str, c: str) -> None:
        if c in ("/start", "/help"):
            self.send(HELP, chats=[chat])
        elif c == "/status":
            p = self.store.dir / "summary.json"
            s = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
            ds = self.drafts.all()
            cnt = lambda st: sum(1 for d in ds if d["state"] == st)  # noqa: E731
            t = s.get("today", {})
            self.send(f"<b>Day {s.get('day', '?')} ({s.get('date', '?')})</b>\n"
                      f"Invited: {s.get('invited_total', 0)}, accepted: {s.get('accept_rate', '?')}\n"
                      f"Today: {t.get('invites_sent', 0)} invites, {t.get('hooks_sent', 0)} first messages, "
                      f"{t.get('replies_sent', 0)} replies sent, {t.get('replies_found', 0)} new replies\n"
                      f"Waiting for you: {cnt('pending')} · approved: {cnt('approved')} · to rewrite: {cnt('revise')}\n"
                      + ("⏸ <b>PAUSED</b> (send /resume)" if self.store.paused else "Running"), chats=[chat])
        elif c == "/pending":
            ds = [d for d in self.drafts.all() if d["state"] == "pending"]
            if not ds:
                self.send("Nothing waiting for you.", chats=[chat])
            for d in ds:
                d.setdefault("tg", {}).update(self.send(self.card(d), self.buttons(d), chats=[chat]))
                self.drafts.save(d)
        elif c == "/pause":
            (self.store.state / "paused").write_text(dt.datetime.now().isoformat(timespec="minutes"))
            self.send("⏸ Paused. No LinkedIn checks or messages until you send /resume.", chats=[chat])
        elif c == "/resume":
            (self.store.state / "paused").unlink(missing_ok=True)
            self.send("▶️ Running again from the next run.", chats=[chat])
        elif c == "/id":
            self.send(f"Chat ID: <code>{chat}</code>", chats=[chat])
        else:
            self.send(HELP, chats=[chat])


HELP = ("I'm your AI salesman's approval desk.\n\n"
        "• Every message I want to send on LinkedIn comes here first.\n"
        "• <b>Send</b> = send it. <b>Skip</b> = send nothing (you answer by hand). <b>Stop</b> = never write to them again.\n"
        "• To change a text: reply (swipe left) to the card and say what to change, in any language.\n\n"
        "/status today's numbers · /pending drafts waiting · /pause stop everything · /resume start again")

<p align="center">
  <img src="docs/assets/banner.jpg" alt="AI Salesman for LinkedIn — finds owners, reads about them, writes one human message each, and asks you before it sends" width="100%">
</p>

<h1 align="center">AI Salesman for LinkedIn</h1>

<p align="center">
  <b>Finds company owners. Reads about them. Writes each one a first message a human would write.<br>
  Then asks you on Telegram — nothing is sent until you tap <code>Send</code>.</b>
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-0A84FF?style=flat-square">
  <img alt="Runs in Claude Code" src="https://img.shields.io/badge/brain-Claude%20Code-D97757?style=flat-square">
  <img alt="Human in the loop" src="https://img.shields.io/badge/human-in%20the%20loop-30D158?style=flat-square">
  <img alt="Tests" src="https://img.shields.io/badge/tests-23%20passing-30D158?style=flat-square">
  <img alt="License MIT" src="https://img.shields.io/badge/license-MIT-8E8E93?style=flat-square">
</p>

> [!WARNING]
> **LinkedIn does not allow automated activity** ([User Agreement §8.2](https://www.linkedin.com/legal/user-agreement),
> [help article](https://www.linkedin.com/help/linkedin/answer/90586)). Accounts that automate can be restricted.
> This project keeps a human approval on every message and stays far below LinkedIn's limits, but **you use it at your
> own risk.** Messaging people in the EU means personal data: read [Safety, privacy & GDPR](docs/SAFETY.md) first.

---

## What it does

<p align="center"><img src="docs/assets/how-it-works.png" alt="Find → Read → Write → (you approve) → Send" width="100%"></p>

| | Step | What happens |
|---|---|---|
| 🔎 | **Find** | Invites a few owners a day who match *your* targets (title, field, country, company size) — 15/day while the account warms up, 25/day after. |
| 📄 | **Read** | When someone accepts, it reads their profile and their company page. |
| ✍️ | **Write** | Claude writes **one** short first message: an honest compliment about something real + one simple question. No pitch, no link, no price. Code rejects any draft that breaks those rules. |
| 📲 | **You approve** | The draft lands in your Telegram with **Send · Skip · Stop**. Reply to it with "make it shorter" and you get a new version. |
| 📤 | **Send** | Only approved messages go out — into empty threads, to the right person, with human pauses. |
| 💬 | **Reply** | Every reply is read and answered step by step (*their problem → its size → a short call*), and every answer waits for your tap too. |

## The first message (the part worth stealing)

Most people send a pitch. Pitches are easy to ignore: there's nothing to answer.

```text
Hi Tomas, thanks for connecting! Twelve years of running freight across the Baltics is impressive.
Where do most of your new clients come from these days?
```

**One compliment + one question.** About *them*, not you. They answer, and the conversation tells you what they need.
Selling starts only after they reply. The full formula, the reply stages and examples for freelancers, agencies and job
seekers are in **[PLAYBOOK.md](PLAYBOOK.md)**.

<p align="center"><img src="docs/assets/approval-card.png" alt="A draft arriving on Telegram with Send, Skip and Stop buttons" width="560"></p>

## Try it in 2 minutes (offline, no accounts)

```bash
git clone <this repository>
cd LinkedInOutreach
python -m salesman demo
```

The demo runs the real code (tracker, limits, drafts, rule checks, approvals, results) with fictional people and draws
the Telegram cards in your terminal. Nothing leaves your computer.

<p align="center"><img src="docs/assets/demo.gif" alt="Terminal demo: invites, accepts, a salesy draft rejected, approval cards, sends, a reply" width="100%"></p>

## How it works

<p align="center"><img src="docs/assets/architecture.png" alt="Claude Code (brain) + Python (memory and safety) + your Chrome (hands) + Telegram (your approval)" width="100%"></p>

- **Claude Code is the brain.** It reads profiles and threads and writes the messages, following `PLAYBOOK.md` and
  your `salesman.toml`.
- **Python is the memory and the brakes.** Plain CSV records you can open in Excel, daily caps, a warm-up ramp,
  follow-up timing, and rule checks every message must pass (`salesman/`, zero dependencies).
- **Your own Chrome is the hands.** Small Playwright scripts run through the Playwright MCP *extension*, in the
  browser where you're already logged in. No LinkedIn API, no scraping farm, no password stored anywhere.
- **Telegram is your approval desk.** A private bot (`salesman/telegram.py`, standard library only).
- **A scheduler runs it** inside your targets' working hours: a cheap Telegram poll every 30 minutes, one Claude
  session a day plus short reply checks.

## Setup

Full guide: **[docs/SETUP.md](docs/SETUP.md)** (about 20 minutes). In short:

1. **Python 3.11+** and **[Claude Code](https://docs.claude.com/en/docs/claude-code/overview)**.
2. **Playwright MCP in extension mode** + the *Playwright Extension* in the Chrome profile where you use LinkedIn
   (copy `.mcp.example.json` to `.mcp.json`).
3. **A Telegram bot** from [@BotFather](https://t.me/BotFather) → copy `.env.example` to `.env`, paste the token,
   send `/start` to your bot, `python -m salesman tg setup`, put your chat id in `.env`, `python -m salesman tg test`.
4. **Make it yours:** copy `salesman.example.toml` to `salesman.toml` — what you sell, true proof lines, who to
   target, language, limits, follow-up texts.
5. **People to invite:** `data/queue.csv` (see `examples/queue.example.csv`), or let the agent fill it (RUNBOOK).
6. **Run once by hand:** open Claude Code in this folder and say *"run the salesman (RUNBOOK.md)"*.
7. **Automate:** `scheduler/install_task.ps1` (Windows) or one cron line (macOS/Linux): see SETUP.

## Safety by design

| Guard | Where |
|---|---|
| Every reply needs your **Send** (first messages too, by default) | `salesman/core.py` `add_drafts` |
| Drafts with a price, a link, a `{placeholder}`, too long, or (first message) ≠ one question never reach you | `salesman/drafts.py` |
| 15 invites/day for 14 days, then 25 · 25 messages/day · 25–55 s random pauses | `salesman.toml [limits]` |
| First message only into an **empty** thread · reply only if **their** message is last · recipient name checked | `salesman/browser.py` |
| Invite through the person's own dialog, confirmed on the Sent list (never a stray "Connect" button) | `salesman/browser.py` |
| `/pause` on Telegram stops everything · **Stop** = never message that person again | `salesman/telegram.py` |
| One follow-up, then the conversation closes · invites older than 3 weeks listed for withdrawal | `salesman/core.py` |
| The agent can't edit code, the playbook or your config, and can't read `.env` | `.claude/settings.json` |

## Realistic expectations

This is a careful assistant, not a money printer. Public first-hand reports in 2026 show LinkedIn outreach still wins
clients, but narrowly: the people who succeed sell a **concrete service** to a **narrow buyer**, follow up once, and have
**proof**. Volume without those gets ignored, and LinkedIn is actively fighting automation and "AI slop". So:
keep the target narrow, keep the approval on, read every draft, and measure your own reply rate.

## Commands

```text
python -m salesman plan              what today needs
python -m salesman gen check|read|info|send|invites [N]   write a browser script for Claude Code to run
python -m salesman draft data/runs/drafts_in.json          hand in messages -> Telegram
python -m salesman record data/runs/res_<step>.json        apply browser results
python -m salesman drafts [state] · stats · set <url> <status> · poll · tg test|setup · demo
python -m pytest -q                  23 offline tests
```

## Project layout

```text
salesman/        the package: config, records, drafts + rules, browser scripts, Telegram bot, demo
PLAYBOOK.md      how messages are written (read by the agent before every run)
RUNBOOK.md       the routine the agent follows
agent/           prompts for unattended runs (daily + quick check)
scheduler/       tick.py (cross-platform), install_task.ps1 (Windows), notify.py
docs/            SETUP, SAFETY, images
examples/        a sample queue (fictional people)
tests/           offline tests
```

## FAQ

**Does it send messages without me?** Not by default. Replies always wait for your tap; first messages wait too unless
you set `[approval] first_messages = false`. Fixed follow-ups (your own text from the config) go out by themselves.

**Can it get my account restricted?** Yes, any automation can. See the warning above and [docs/SAFETY.md](docs/SAFETY.md).

**Which languages?** Any. Set `language` in `salesman.toml`; replies follow the language the person writes in, and the
Telegram card shows an English translation when needed.

**Does it need a paid LinkedIn?** No. It sends invites without a note (free accounts get very few notes a month).

**Why Telegram?** It's the fastest "yes/no" on a phone, and a bot costs nothing.

## Roadmap

- Trigger-based targeting (new role, new funding, a fresh post) instead of plain search
- A comment-before-connect warm-up step (always human-approved)
- Reply classification (out of office, wrong person, not now → dated follow-up)
- Reply-rate stats per message style, so the playbook learns what works

## Credits

Banner backdrop and step icons generated with Google Flow (Nano Banana 3); diagrams and cards are hand-built
HTML. All people, companies and messages in the images and the demo are fictional.

## License

[MIT](LICENSE). Built by a freelancer for real client work. If it gets you a client, tell me — that's the best part.

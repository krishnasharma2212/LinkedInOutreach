# Setup (about 20 minutes)

## 1. Tools
- **Python 3.11+** (`python --version`). No packages needed to run; `pip install pytest` for the tests.
- **Claude Code** — the agent that reads profiles and writes the messages:
  https://docs.claude.com/en/docs/claude-code/overview
- **Google Chrome** with the account you use for LinkedIn, logged in.

## 2. The browser bridge (Playwright MCP, extension mode)
The scripts run inside your own Chrome, so LinkedIn sees your normal browser and session.
1. Install the **Playwright Extension** from the Chrome Web Store in the Chrome profile where you use LinkedIn.
   Open it once; it shows a connection token.
2. Copy `.mcp.example.json` to `.mcp.json` and paste that token. If LinkedIn lives in a non-default Chrome profile,
   add `"--profile-dir-name", "Profile 2"` (your profile folder) to `args`.
3. Start Claude Code in this folder and ask it to *"list my browser tabs"*. It should answer from your Chrome.

## 3. Telegram (your approval desk)
1. In Telegram, open **@BotFather** → `/newbot` → pick a name → copy the token.
2. `cp .env.example .env` and put the token in `TELEGRAM_BOT_TOKEN`.
3. Send `/start` to your new bot from your phone, then run `python -m salesman tg setup`: it prints your chat id.
4. Put it in `TELEGRAM_CHAT_IDS` (comma-separate several people, or use a group's id) and run
   `python -m salesman tg test`. You should get a ✅ message.

## 4. Make it yours
`cp salesman.example.toml salesman.toml` and edit:
- `[you]` what you sell in one plain line, **true** proof lines only, `linkedin_name` exactly as LinkedIn shows you.
- `[targets]` titles, fields, countries, company size, who to skip. Narrow beats broad.
- `[messages]` language and tone. `[approval]` keep `first_messages = true` for the first weeks.
- `[followups]` your one follow-up text per stage (`{greet}` = their name, `{field}` = their field).
- `[limits]` `start_date` = your first invite day. Keep the defaults until you know your account.
- `[schedule]` your **targets'** time zone and working hours.

Read `PLAYBOOK.md` and change the examples to your offer. The agent follows it word for word.

## 5. People
Either fill `data/queue.csv` yourself (columns: `name, greet, company, field, title, linkedin, source`; see
`examples/queue.example.csv`), or let the agent search during a run (RUNBOOK → "Finding people").

## 6. First run, by hand
Open Claude Code in this folder:
> run the salesman, follow RUNBOOK.md

Watch it once: plan → check → first messages → your Telegram cards → send approved → invites → report.

## 7. Automate
- **Windows:** `powershell -ExecutionPolicy Bypass -File scheduler\install_task.ps1`, then
  `python scheduler\tick.py --dry-run` to see what the next tick would do.
- **macOS / Linux:** `crontab -e` and add
  `*/30 * * * * cd /path/to/LinkedInOutreach && /usr/bin/python3 scheduler/tick.py >> data/state/cron.log 2>&1`

The tick polls Telegram every time (no AI, free) and, inside your targets' working hours, starts at most one
Claude Code session: the daily run once, then short reply checks when you approved something or ~2 hours passed.
`/pause` on Telegram stops everything until `/resume`.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Browser calls time out | Chrome closed, the extension not connected, or the LinkedIn tab asleep: open Chrome, click the extension once |
| `recipient_not_confirmed` | the person's name on their profile differs from your queue row: fix `name` in `data/tracker.csv` |
| `not_in_sent_list` | LinkedIn didn't keep the invite: check by hand, don't resend blindly |
| `LIMIT` | LinkedIn's own weekly invite limit: stop invites for a few days, lower `[limits]` |
| No Telegram cards | `python -m salesman tg test`; check `TELEGRAM_CHAT_IDS`; groups get a new id when they become supergroups |

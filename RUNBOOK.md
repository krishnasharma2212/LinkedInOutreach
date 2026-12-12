# Runbook — one salesman run (what the agent does)

Claude Code runs this, either when you type "run the salesman" or unattended from the scheduler (`agent/DAILY.md`).
Browser = the Playwright MCP in **extension** mode, connected to your own Chrome where you are logged in to LinkedIn.
Before writing any message, read `PLAYBOOK.md` and `salesman.toml`.

## Routine (in this order)
1. `python -m salesman plan` — what's due. **PAUSED → do nothing, just report.**
2. **Check:** `python -m salesman gen check` → run `data/runs/run_check.js` with `browser_run_code_unsafe(filename=…)`
   → save the returned JSON to `data/runs/res_check.json` → `python -m salesman record data/runs/res_check.json`.
   Marks who accepted, prints `REPLY` lines (and pings Telegram).
3. **Replies:** `gen read` → run → read every thread → write the next message for each (PLAYBOOK §2) → save the list
   to `data/runs/drafts_in.json` → `python -m salesman draft data/runs/drafts_in.json`. A `FIX AND RESEND` line means
   that draft broke a rule: fix it and hand it in again.
4. **Changes asked on Telegram** (plan item 2): rewrite each as asked (an instruction in any language, or a finished
   text to use as is) and hand it in with `"revises": "<old id>"`.
5. **First messages:** `gen info` → run → one hook per person (PLAYBOOK §1), facts only from their profile/company page
   → `draft`.
6. **Send:** `gen send` → run → save → `record`. Repeat until "Nothing approved to send". Results:
   `they_replied` = they wrote first (do step 3 for them next run) · `already_answered` = you wrote by hand (fine).
7. **Invites:** `gen invites` (fills up to today's limit) → run → `record`. `LIMIT` in the result → stop invites today.
8. **Queue low** (< 30): find people (below), max ~5 search pages.
9. `python -m salesman stats`. Report in 5–8 lines: invites, accepted, first messages / replies / follow-ups sent,
   replies found (who + what), drafts waiting on Telegram, queue left.

## Finding people (queue refill)
- LinkedIn people search filtered to your `[targets]` (titles, industries, countries). 2nd-degree connections of people
  who accepted you usually answer more.
- Check the company page (`linkedin.com/company/<slug>/about/`): size and field must match `[targets]`. No company page
  or a one-person business → skip.
- Add rows to `data/queue.csv`: `name, greet, company, field, title, linkedin, source`.
  `greet` = how to greet them if your language needs a special form (e.g. a vocative), else leave empty.

## Gotchas (learned on a live account)
- If the LinkedIn tab is in the background, normal clicks time out: the scripts use DOM clicks (`el.click()`).
- **Never click "Connect" on a profile page** — a page-wide selector can hit a "People also viewed" person. The invite
  script opens that person's own invite dialog and checks the name, then confirms on the Sent list.
- Message box: `focus()` + `insertText` + Shift+Enter, then the script checks the box emptied and the text is in the
  thread; otherwise `send_failed` and the box is cleared (else the next page change hangs on "leave page?").
- The first company link on a profile can be a past job: compare it with the headline.
- Some people only accept invites with their email ("enter their email to connect"): the script reports
  `dialog_wrong_person`, the row is dropped.
- Keep each browser call short (invites in batches of 3, sends in batches of 4); never two browser runs at once.

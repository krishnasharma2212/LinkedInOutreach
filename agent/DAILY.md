# Unattended daily run (started by the scheduler)

Nobody is watching this session; the owner reads Telegram and the report later. Do the routine in `RUNBOOK.md`,
reading `PLAYBOOK.md` and `salesman.toml` before writing any message. Work in this repository's folder.

## Rules for unattended runs
1. **Never ask questions.** If something is unclear (an odd reply, a company you can't size), skip that item and list
   it under "For you" in the report.
2. **Browser first:** the first Playwright call can take a minute while Chrome and the extension connect. If browser
   calls fail twice (extension not connected, Chrome closed, logged out of LinkedIn), stop, write the report with the
   error and notify with `--failed`.
3. **Short browser calls:** invites in batches of 3 (`gen invites 3`), sends in batches of 4. Never start a second
   browser run while one is going.
4. **Replies first.** Draft every reply before invites and search, so the owner gets it on Telegram fast. A hot one
   (`"hot": true`) gets its own one-line Telegram alert.
5. **Never send a message that was not approved.** Only `gen send` sends (approved drafts + fixed follow-ups). Never
   type into a LinkedIn message box yourself.
6. **Search/refill:** max 5 search pages, company size checked before a row enters the queue, ~30 minutes at most.
7. **No changes** to the code, `PLAYBOOK.md`, `salesman.toml` or the scheduler. If a bug blocks a step, describe it in
   the report and carry on with the other steps.
8. Never print, open or save `.env`, passwords or tokens.

## Report (always the last step)
Write `data/reports/<YYYY-MM-DD>.md`: 5–8 short lines (invites sent, accepted, first messages, replies found who + what,
replies sent, follow-ups, drafts waiting on Telegram, queue left), then "For you" (skipped items, errors). Then:
`python scheduler/notify.py "Salesman day N done" "<one line: 12 invites, 2 accepted, 2 first messages, 1 reply>" --done`
(`--failed` instead of `--done` if the browser never connected, so the next tick retries).

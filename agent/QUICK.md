# Unattended quick check (started by the scheduler after the daily run)

Started because something was approved on Telegram or the last inbox check is ~`check_every_hours` old. Nobody is
watching. Keep it under ~15 minutes. Every rule in `agent/DAILY.md` applies. Read `PLAYBOOK.md` before writing.

Do ONLY these `RUNBOOK.md` steps:
1. `python -m salesman plan`. PAUSED → go to 5.
2. Step 2 **check** (accepted + replies).
3. Steps 3–4: **replies** and **changes asked on Telegram** → drafts. Step 5: **first messages** for new accepts.
4. Step 6: **send** approved drafts and due follow-ups until "Nothing approved to send". No invites, no search.
5. Append one line under `## Quick checks` in `data/reports/<YYYY-MM-DD>.md` (time, accepted, replies found, drafts
   made, sent), then `python scheduler/notify.py "Salesman check" "<that line>" --quick`.

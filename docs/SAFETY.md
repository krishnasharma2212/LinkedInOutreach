# Safety, privacy & GDPR

## LinkedIn's rules
LinkedIn's User Agreement does not allow bots or automated methods to send messages, add contacts or scrape the
service, and accounts that automate can be **restricted or banned** (see the [User Agreement](https://www.linkedin.com/legal/user-agreement)
and [Prohibited software and extensions](https://www.linkedin.com/help/linkedin/answer/90586)). This project reduces the
risk — it does not remove it:

- it runs in **your own browser and session**, slowly, inside working hours, far below LinkedIn's limits;
- **you approve** replies (and, by default, first messages) one by one;
- it never mass-likes, mass-comments, auto-endorses, or messages people who didn't accept your invite.

If you can't accept the risk to your account, don't run the automation: the playbook works by hand too.

## Data protection (GDPR and friends)
Messaging business owners in the EU means processing personal data (names, profile URLs, what they wrote).
- **Legal basis:** you need one — usually *legitimate interest* for relevant B2B contact. Write a short legitimate
  interest assessment for yourself, and only contact people your offer is genuinely relevant to.
- **Minimise:** the tracker keeps name, company, field, profile URL, statuses and dates. Don't add more.
- **Respect objections immediately:** anyone who asks you to stop gets **Stop** (never contacted again). Delete their
  row on request.
- **Retention:** delete people you haven't spoken to for 12 months (`data/tracker.csv`, `data/drafts/`).
- **Where data lives:** only on your computer (`data/`, git-ignored) and in your private Telegram chat. Nothing is
  sent anywhere else. If you add a backup, it's on you to secure it.
- This is not legal advice. When in doubt, ask someone who gives it.

## Honesty rules the agent follows
- Never invents clients, numbers, results or projects (only the `proof` lines you wrote).
- Never puts prices in writing; never sends links in a first message.
- Writes as you, in your voice, and you approve what goes out under your name.

## Secrets
- `.env` holds the Telegram token. It is git-ignored, and `.claude/settings.json` denies the agent reading it.
- No LinkedIn password is stored or typed anywhere: the browser is already logged in.
- If a token leaks, revoke it in @BotFather (`/revoke`) and put the new one in `.env`.

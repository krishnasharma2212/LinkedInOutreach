# The playbook

The salesman reads this file before writing a single message. It is also the part worth stealing even if you never run
the code: the first message that people actually answer.

> **The first message sells nothing.** One honest compliment about *them*, one simple question about *them*.
> Selling starts only after they reply: their problem first, then a call.

---

## 1. The first message (the "hook")

```
Hi {name}, thanks for connecting.
{one honest compliment about something real on their profile or company page}.
{one simple question about them}?
```

Rules — the code rejects a draft that breaks the hard ones (marked ✱):

- 2–4 sentences. ✱ Exactly **one** question mark.
- The compliment is about something **real and specific** you found: years in business, a project, a new office, a post
  they wrote. Nothing specific found? Use a plain true observation (their field, how long they've been at it). Never a
  made-up compliment, never "I love your profile".
- The question is easy to answer in one line and about *their* world, not your service.
- ✱ No link. ✱ No price. No list of services. No "we help companies like yours". No calendar link.
- Write in their language if you can. One emoji at most. Their name, not "Dear Sir/Madam".

**Why it works.** A stranger's pitch is easy to ignore: there's nothing to answer. A question about their own business is
easy to answer, and answering it starts a conversation in which *they* tell you what they need. People ignore selling.
People answer questions.

### Examples

| Who you are | ❌ The message everyone sends | ✅ Compliment + question |
|---|---|---|
| Freelance web designer → a logistics company owner | "Hi! We build modern websites starting at €499. Want a quick call?" | "Hi Tomas, thanks for connecting! Twelve years of running freight across the Baltics is impressive. Where do most of your new clients come from these days?" |
| Small marketing agency → an interior studio founder | "We help interior designers get 3x more leads with our proven system." | "Hi Eva, your Riga loft project is beautiful, the light in those photos is something else. Do most of your clients find you through referrals?" |
| Video editor → a coach who posts every week | "I edit videos for coaches. Here's my portfolio: [link]" | "Hi Sara, your Tuesday posts on hiring are genuinely useful, the one about trial weeks got me thinking. Do you record those yourself?" |
| Job seeker → a hiring founder | "I'm looking for a job, please check my CV." | "Hi Marco, congratulations on the new Berlin office! What's the hardest role to fill for you right now?" |

---

## 2. After they reply: hook → pain → deepen → invite

Every reply gets an answer drafted for your approval. Read the **whole** thread and react to what they actually wrote.

| Stage | What our message does | Example |
|---|---|---|
| **pain** | Acknowledge what they said, then ask **one** question about the problem in their field | "Referrals are the best kind of client! Most logistics owners I talk to say the same, and that it makes the pipeline feel a bit random. Is that true for you too?" |
| **deepen** | One question about size or impact: how often, how much, since when | "How many new clients a month would make a real difference for you?" |
| **invite** | Connect your offer to exactly *their* pain, in one sentence, and offer the meeting from `salesman.toml` | "That's exactly what I build: a site that brings in enquiries while referrals stay the bonus. Want to look at it together in a 15-minute call this week?" |
| **meeting** | They agreed: thank them, ask for a time, or say you'll send a link | "Great! Does Thursday 14:00 work, or is another time easier?" |
| **not_fit / stop** | Polite close, no pressure, nothing more after | "Totally understood, thanks for the honest answer. Good luck with the season!" |

Rules for every reply:
- 2–4 sentences, one question, your voice, first person.
- **Never invent** clients, numbers, results or projects. Use only the `proof` lines in `salesman.toml`.
- **No prices** in writing. Use the `price_policy` line.
- They wrote in another language → answer in that language.
- They asked you to stop → no message at all (`text` empty, stage `stop`). That person never hears from you again.
- Mark `hot: true` when they agree to a call, ask the price, describe a concrete project, or ask something technical.
  You get a 🔥 on Telegram and should answer yourself, fast.

## 3. Follow-up

One follow-up only, after `followup_after_days` of silence (your fixed texts in `salesman.toml`). Silence after that =
`no_reply`, closed. Never a third message.

## 4. Who to message

From `salesman.toml [targets]`: decision makers (owners, founders, CEOs) at companies in your size range and fields.
Skip one-person businesses, students, employees without a say, recruiters, and anyone who sells what you sell.
A narrow target and a concrete offer beat volume every time.

## 5. What a draft looks like (what the agent hands to `python -m salesman draft`)

```json
[{"url": "https://www.linkedin.com/in/<their-profile>", "kind": "hook", "stage": "hook",
  "text": "Hi Tomas, thanks for connecting! Twelve years of ...  Where do most of your new clients come from these days?",
  "text_en": "", "note": "fact used: company page says founded 2014", "hot": false},
 {"url": "...", "kind": "reply", "stage": "pain", "their_last": "Mostly referrals. Why?", "their_en": "",
  "text": "...", "note": "...", "hot": false, "revises": ""}]
```
`text_en` / `their_en`: an English translation for you when the conversation is in another language.
`revises`: the id of a draft you asked to change on Telegram.

"""Browser steps as small Playwright scripts that run in YOUR OWN Chrome, logged in as you, through the Playwright MCP
"extension" mode (Claude Code calls `browser_run_code_unsafe(filename=...)`). No LinkedIn API, no scraping farm, no
password anywhere: it does what you would do by hand, slowly, and checks each step.

Safety built in (each learned on a live account):
  * invites go through the person's own invite dialog and the dialog must name THAT person (sidebar "Connect"
    buttons can never be hit); every invite is confirmed on the Sent list before it counts
  * a message opens the person's own thread and checks the recipient's name before typing
  * a first message only goes into an EMPTY thread; a reply only if their message is the last one; a follow-up only
    if ours is the last one — anything else is reported back, never sent
  * after "send" the box must be empty and the text visible in the thread, otherwise `send_failed`
  * DOM clicks (work with the tab in the background), random human pauses between people
"""
from __future__ import annotations

import json

from .config import Config

HEAD = "async (page) => {\nconst W = ms => page.waitForTimeout(ms);\nconst out = [];\n__CFG__\n"
TAIL = "\nreturn JSON.stringify(out);\n}\n"

INVITE = r"""
const T = __DATA__;
const NL = String.fromCharCode(10);
for (const t of T) {
  try {
    await page.goto(t.url); await W(4000 + Math.random()*2500);
    const top = page.locator('main section').first();
    const txt = (await top.innerText().catch(()=>'')).slice(0,700);
    const pname = txt.split(NL)[0].trim();
    if (/Pending/.test(txt)) { out.push({url:t.url, r:'pending_already'}); continue; }
    if (/· 1st/.test(txt)) { out.push({url:t.url, r:'connected_already'}); continue; }
    if (!pname) { out.push({url:t.url, r:'no_name'}); continue; }
    const vanity = decodeURIComponent(new URL(t.url).pathname.split('/in/')[1].replace(/\/$/, ''));
    await page.goto('https://www.linkedin.com/preload/custom-invite/?vanityName=' + encodeURIComponent(vanity));
    const s = page.getByRole('button', { name: 'Send without a note' });
    await s.waitFor({ state: 'attached', timeout: 15000 }).catch(()=>{});
    const dtx = await page.locator('[role=dialog]').first().innerText().catch(()=> '');
    if (/limit/i.test(dtx)) { out.push({url:t.url, r:'LIMIT'}); break; }
    if (!(await s.count())) { out.push({url:t.url, r:'no_invite_dialog', d:dtx.slice(0,150)}); continue; }
    if (!dtx.includes(pname)) { out.push({url:t.url, r:'dialog_wrong_person', d:dtx.slice(0,150)}); continue; }
    await s.first().evaluate(el => el.click()); await W(3500);
    out.push({url:t.url, r:'clicked', name:pname});
  } catch (e) { out.push({url:t.url, r:'error', e:String(e).slice(0,150)}); }
  await W(CFG.gapMin*1000 + Math.random()*(CFG.gapMax-CFG.gapMin)*1000);
}
await page.goto('https://www.linkedin.com/mynetwork/invitation-manager/sent/'); await W(6000);
const sentTxt = await page.locator('main').innerText().catch(()=> '');
for (const o of out) if (o.r === 'clicked') o.r = sentTxt.includes(o.name) ? 'sent' : 'not_in_sent_list';
"""

OPEN = r"""
    await page.goto(t.url); await W(4500 + Math.random()*2000);
    const top = page.locator('main section').first();
    const href = await top.locator('a[href*="/messaging/compose"]').first().getAttribute('href').catch(()=>null);
    if (!href) { out.push({id:t.id, url:t.url, r:'no_message_button'}); continue; }
    const rec = new URL(href, 'https://www.linkedin.com').searchParams.get('recipient');
    await page.goto('https://www.linkedin.com/messaging/compose/?recipient=' + rec); await W(6000);
    const pane = await page.locator('main').innerText();
    if (!pane.toLowerCase().includes(t.last.toLowerCase())) { out.push({id:t.id, url:t.url, r:'recipient_not_confirmed'}); continue; }
    // LinkedIn shows the sender's name only on the first message of a group: carry it forward
    const th = await page.locator('.msg-s-message-list__event').evaluateAll((ev, me) => {
      let s = ''; const msgs = [];
      for (const e of ev) {
        const n = e.querySelector('.msg-s-message-group__name'); if (n) s = n.innerText.trim();
        const b = e.querySelector('.msg-s-event-listitem__body');
        if (b) msgs.push({from: s, me: s.includes(me), text: b.innerText.trim().slice(0, 1500)});
      }
      return msgs;
    }, CFG.me).catch(() => []);
    const theirs = th.filter(m => m.from && !m.me).length, mine = th.filter(m => m.me).length;
    const lastFrom = th.length ? th[th.length - 1].from : '';
    const lastMine = th.length > 0 && th[th.length - 1].me;
"""

TYPE_SEND = r"""
    const box = page.locator('div.msg-form__contenteditable[contenteditable=true]').first();
    await box.focus();
    const parts = t.text.split('\n');
    for (let i=0;i<parts.length;i++){ if(parts[i]) await page.keyboard.insertText(parts[i]); if(i<parts.length-1) await page.keyboard.press('Shift+Enter'); }
    await W(1200);
    const typed = (await box.innerText()).replace(/\s+/g,' ').trim();
    if (!typed.startsWith(t.text.split('\n')[0].trim().slice(0,25))) { out.push({id:t.id, url:t.url, r:'type_mismatch'}); continue; }
    await page.locator('button.msg-form__send-button').first().evaluate(b => b.click()); await W(5000);
    const left = (await page.locator('div.msg-form__contenteditable').first().innerText().catch(()=> '')).trim();
    if (left.length > 20) {
      await page.locator('div.msg-form__contenteditable').first().evaluate(el => { el.innerHTML = '<p><br></p>'; el.dispatchEvent(new Event('input', {bubbles:true})); });
      out.push({id:t.id, url:t.url, r:'send_failed'}); continue;
    }
    const list = await page.locator('.msg-s-message-list').first().innerText().catch(()=> '');
    out.push({id:t.id, url:t.url, r: list.includes(t.text.split('\n').pop().slice(-40)) ? 'sent' : 'sent_unverified'});
"""

SEND = "const T = __DATA__;\nfor (const t of T) {\n  try {\n" + OPEN + r"""
    if (t.kind === 'hook' && (theirs > 0 || mine > 0)) { out.push({id:t.id, url:t.url, r: theirs ? 'they_replied' : 'thread_not_empty'}); continue; }
    if (t.kind === 'reply' && (!lastFrom || lastMine)) { out.push({id:t.id, url:t.url, r: lastFrom ? 'already_answered' : 'thread_unreadable'}); continue; }
    if (t.kind === 'followup' && !lastMine) { out.push({id:t.id, url:t.url, r: lastFrom ? 'they_replied' : 'thread_unreadable'}); continue; }
""" + TYPE_SEND + """  } catch (e) { out.push({id:t.id, url:t.url, r:'error', e:String(e).slice(0,150)}); }
  await W(CFG.gapMin*1000 + Math.random()*(CFG.gapMax-CFG.gapMin)*1000);
}
"""

READ = "const T = __DATA__;\nfor (const t of T) {\n  try {\n" + OPEN + r"""
    const raw = th.length ? '' : (await page.locator('.msg-s-message-list').first().innerText().catch(()=> '')).slice(-4000);
    out.push({url:t.url, name:t.name, messages: th.slice(-14).map(m => ({from: m.me ? 'ME' : m.from, text: m.text})), raw});
  } catch (e) { out.push({url:t.url, r:'error', e:String(e).slice(0,150)}); }
  await W(4000 + Math.random()*3000);
}
"""

INFO = r"""
const T = __DATA__;
for (const t of T) {
  try {
    await page.goto(t.url); await W(4000 + Math.random()*2000);
    for (let i=1;i<=4;i++){ await page.evaluate(y => window.scrollTo(0, y), i*900).catch(()=>{}); await W(1200); }
    const prof = (await page.locator('main').innerText().catch(()=>'')).replace(/\n{2,}/g, '\n').slice(0, 3500);
    // company links in main only (not the sidebar); the first one can be a past job: compare it with the headline
    const links = await page.locator('main a[href*="/company/"]').evaluateAll(as => as.filter(a => !a.closest('aside')).map(a => a.href));
    let company_url = '', company = '';
    const m = links.map(h => h.match(/https:\/\/www\.linkedin\.com\/company\/[^/?]+/)).find(Boolean);
    if (m) {
      company_url = m[0];
      await page.goto(company_url + '/about/'); await W(3500 + Math.random()*1500);
      company = (await page.locator('main').innerText().catch(()=>'')).replace(/\n{2,}/g, '\n').slice(0, 2500);
    }
    out.push({url:t.url, name:t.name, tracker_company:t.company, profile:prof, company_url, company});
  } catch (e) { out.push({url:t.url, r:'error', e:String(e).slice(0,150)}); }
  await W(5000 + Math.random()*4000);
}
"""

CHECK = r"""
await page.goto('https://www.linkedin.com/mynetwork/invite-connect/connections/'); await W(6000);
for (let i=0;i<3;i++){ await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight)).catch(()=>{}); await W(1500); }
out.push({connections: (await page.locator('main').innerText()).slice(0, 12000)});
await page.goto('https://www.linkedin.com/messaging/'); await W(6000);
for (let i=0;i<3;i++){
  await page.evaluate(() => { const c = document.querySelector('.msg-conversations-container__conversations-list'); if (c) c.scrollTop = c.scrollHeight; const p = c && c.parentElement; if (p) p.scrollTop = p.scrollHeight; }).catch(()=>{});
  await W(2000);
}
const conv = await page.locator('.msg-conversations-container__conversations-list li').evaluateAll(li => li.slice(0,40).map(x => x.innerText.replace(/\s+/g,' ').slice(0,200)));
out.push({inbox: conv});
"""


def script(cfg: Config, body: str, data=None) -> str:
    c = {"me": cfg.linkedin_name, "gapMin": cfg.limits.min_gap_seconds, "gapMax": cfg.limits.max_gap_seconds}
    js = HEAD.replace("__CFG__", "const CFG = " + json.dumps(c, ensure_ascii=False) + ";") + body + TAIL
    return js.replace("__DATA__", json.dumps(data if data is not None else [], ensure_ascii=False))


def target(row: dict, **extra) -> dict:
    return {"url": row["linkedin"], "last": row["name"].split()[-1][:6], "name": row["name"], **extra}

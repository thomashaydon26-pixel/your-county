// Contact Us: passes a message on to the owner by email. Nothing is stored here, and no internet address is included.
const KINDS = { bug: 'Bug report', wrong: 'Correction', idea: 'Idea', other: 'Message' };
const PAGES = ['', 'My Street', 'Transit', 'Events', 'Politics', 'Safety', 'Community Support', 'The whole site'];
const line = (s, n) => String(s ?? '').replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, n);
const text = (s, n) => String(s ?? '').replace(/\r/g, '').replace(/[\u0000-\u0009\u000b-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g, ' ').replace(/\n{3,}/g, '\n\n').trim().slice(0, n);
export const ctOpen = env => !!(env.RESEND_KEY && env.MAIL_FROM && /^[^\s@]+@[^\s@]+\.[a-z]{2,}$/i.test(env.CONTACT_TO || '') && /^https:\/\//.test(env.SITE_URL || ''));
// Returns [status, answer]. `count` is how many this place, and everyone, has sent today.
export async function ctSend(env, raw, count) {
  if (!ctOpen(env)) return [503, { error: 'not open' }];
  let b; try { b = JSON.parse(raw); } catch { } if (!b || typeof b !== 'object' || Array.isArray(b)) return [400, { error: 'Something went wrong. Please try again.' }];
  if (b.website2) return [400, { error: 'Something went wrong. Please try again.' }];          // a hidden box that only robots fill in
  const k = Object.hasOwn(KINDS, b.k) ? KINDS[b.k] : 'Message', m = text(b.m, 2000), page = PAGES.includes(b.page) ? b.page : '', dev = line(b.dev, 120), email = line(b.email, 120);
  if (m.length < 5) return [400, { error: 'Write a few words so we know what to look at.' }];
  if (email && !/^[^\s@<>",;:()]+@[^\s@<>",;:()]+\.[a-z]{2,}$/i.test(email)) return [400, { error: 'Check your email address, or leave it empty.' }];
  if (count.me > 5 || count.all > 60) return [429, { error: 'too many today' }];               // the page then offers their own email app instead
  const body = [m, page && 'Page: ' + page, dev && 'Device: ' + dev, email ? 'Reply to: ' + email : 'They did not leave an email.', 'Sent from the Contact Us page on Your County.'].filter(Boolean).join('\n\n');
  try {
    const r = await fetch(env.MAIL_URL || 'https://api.resend.com/emails', { method: 'POST', headers: { authorization: 'Bearer ' + env.RESEND_KEY, 'content-type': 'application/json' }, body: JSON.stringify({ from: env.MAIL_FROM, to: [env.CONTACT_TO], subject: `Your County: ${k}${page ? ', ' + page : ''}`, text: body, ...(email ? { reply_to: email } : {}) }), signal: AbortSignal.timeout(15000) });
    return r.ok ? [200, { ok: 1 }] : [502, { error: 'not sent' }];
  } catch { return [502, { error: 'not sent' }]; }
}

# Your County

A plain-language guide to Prince Edward County, Ontario: My Street, Transit, Events, Politics, Safety and Community Support. The sister site of Your Belleville.

## What updates by itself

| What | When | From |
| --- | --- | --- |
| Weather, alerts, roads, school buses, news | Every 30 minutes | Environment Canada, County notices, Tri-Board, local newsrooms |
| Events | Twice a day | Nine calendars, joined into one list |
| Police reports | Twice a day | Local newsrooms that print OPP releases |
| Bus timetable | Twice a day | Quinte Transit's public timetable |
| Council minutes | At most 3 checks in 24 hours, usually one page each | The County's meeting portal. **Off until `COUNCIL_ON` is `yes`** |

No AI is used, so nothing here costs money to run.

## What is still done by hand

The health check opens a GitHub issue, which emails the owner, when most of these are due.

- **Dukes games, Base31 series, The Royal, The Eddie, one-off classes** (check The Eddie's Fondue Fridays between January 29 and March 5, and after, and The Royal's after April 14)**:** `data/events_hand.json`
- **New recorded votes:** they wait in `council_new.json` on the `data` branch. To show one, copy it into `data/votes_read.json`, add a plain title to `data/votes_words.json`, then run `python3 scripts/make_council.py`
- **Garbage days, holiday hours, council facts, budget, crime score:** the matching file in `data/` or `public/`
- **Road and building projects on My Street:** the list in `scripts/make_work.py`
- **Big Questions:** `public/ask.json`
- **Burning rules in the Burning box:** the words are in `scripts/make_county.py`. Check the permit price each December. Bans update by themselves
- **Community Support:** `public/help.json`. Re-check every number and hour at least every three months, then change `checked`
- **Ice times, beaches, farm stands, big projects and the newcomer guide:** edit `scripts/make_more.py` and run it. The page parts are in `web/more*`
- **Weekly email:** goes out on Thursday once the form's server is on. `LETTER_MAX` in `worker/wrangler.toml` is the most people it takes
- **Events from residents:** approve, fix the spelling of, or refuse them at the top of the dashboard, `/stats` on the form's address. You are emailed when one is waiting
- **Visitor numbers:** on the same dashboard, below the events
- **A wrong police report or event:** correct `police_kept.json` or `events_kept.json` on the `data` branch, not on `main`
- **Design changes from Your Belleville:** `python3 scripts/make_county.py`

## How it stays up

- Each reader runs on its own (`scripts/build.py`). If one fails, its last good copy stays up and the others carry on.
- `scripts/check_site.py` and `tests/site_test.py` check every page before a release. If anything is wrong, the live site does not change.
- `scripts/health.py` looks every six hours.

## Turning it on

1. Make a new, empty, public GitHub project. Upload one clean copy of these files, without the old history.
2. Settings, Pages: set the source to GitHub Actions, then add the web address.
3. Settings, Secrets and variables, Actions, Variables: add `SITE_URL`, such as `https://example.ca`. **Nothing goes online until this is set.**
   In the same place, on the Secrets tab, add `ONTARIO_511_KEY` with the key from your 511on.ca account. It turns on the ferry status and highway conditions. Never put it in a file.
4. When the County has confirmed its permission in writing, add `COUNCIL_ON` with the value `yes`. Remove it to stop.
5. Add an Event (`worker/`), once the web address works:
   1. Make a free Resend account and prove the web address there, so it can send the confirmation emails.
   2. Fill in `SITE_URL`, `MAIL_FROM`, `REPO` and `WORKER_URL` in `worker/wrangler.toml`, then run `npx wrangler deploy` in `worker/`.
   3. Type the secrets straight into Cloudflare, never into a file or a chat: `RESEND_KEY`, `REVIEW_KEY` (a password of 10 or more characters) and `GH_TOKEN` (lets an approval update the site right away).
   4. Add the form's address as the GitHub variable `WORKER_URL`. **The button stays hidden, and no visits are counted, until this is done.**

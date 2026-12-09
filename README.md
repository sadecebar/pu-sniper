# PU Sniper

Watches the *Pets Universe* (Roblox) Global Market through [petsuniverse.org](https://petsuniverse.org) and posts a picture to a Discord webhook every time a **BIG unique** pet (BIG or Rainbow BIG, the site's Uniques + BIG filter; no exclusives) is listed.

It pings only when the listing is worth a look, and says why:

- 🆕 it's the first listing of that pet / ⭐ the only one on the market right now
- 🔥 it's much cheaper than usual: at least 20% under the next cheapest offer

Other new listings (📢) are posted without a ping.

It also posts (without a ping) every time someone **hatches** one of those pets, from the site's live hatch feed. The webhook picture is made by `tools/make_avatar.py` from the site's art.

It runs on GitHub Actions: one job loops for ~5h40m, then starts the next one (a 15-minute schedule is a backup).

## Setup

Repository **secrets** (Settings → Secrets and variables → Actions):

| Secret | |
|---|---|
| `WEBHOOK_URL` | Discord webhook to post to |
| `PING_USER_IDS` | Discord user ids to ping, comma separated |

Optional repository **variables**: `MIN_DROP_PCT` (20), `MIN_VALUE` (0), `POLL_SECONDS` (90), `IGNORE_PETS` (pets to skip, comma separated; default `Party Frog,Party Penguin`).

Run the workflow by hand with **test** ticked to post one sample alert.

## Limits

The site only shows the 10 cheapest offers per pet and reads the market from the game **every 15 minutes**. A pet that is listed and sold between two reads never shows up there, so the sniper can't see it. That limit is on the site's side.

What the sniper does to be as quick as the site allows: it sleeps until shortly before the next read is due, then looks every 5 seconds (`FAST_POLL_SECONDS`) until the new data appears, checks the most valuable pets first, and posts the text and ping right away, with the picture added to the same message a few seconds later.

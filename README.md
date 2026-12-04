# PU Sniper

Watches the *Pets Universe* (Roblox) Global Market through [petsuniverse.org](https://petsuniverse.org) and posts a picture to a Discord webhook when a **BIG** pet (BIG or Rainbow BIG) is:

- 🔥 listed much cheaper than the next cheapest offer (default: 20% or more), or
- 🆕 listed for the first time / ⭐ the only listing on the market.

It runs on GitHub Actions: one job loops for ~5h40m, then starts the next one (a 15-minute schedule is a backup).

## Setup

Repository **secrets** (Settings → Secrets and variables → Actions):

| Secret | |
|---|---|
| `WEBHOOK_URL` | Discord webhook to post to |
| `PING_USER_IDS` | Discord user ids to ping, comma separated |

Optional repository **variables**: `MIN_DROP_PCT` (20), `MIN_VALUE` (0), `POLL_SECONDS` (90).

Run the workflow by hand with **test** ticked to post one sample alert.

## Limits

The site only shows the 10 cheapest offers per pet and reads the market from the game every so often, so alerts come a few minutes after the listing.

"""PU Sniper: watches the Pets Universe Global Market (through petsuniverse.org) for unique and
BIG pets and posts a picture to a Discord webhook when one is listed much cheaper than the next
cheapest offer, or when it is the first / only listing.

    python sniper.py           run forever
    python sniper.py --test    post one sample alert (with a real pet) and stop
    python sniper.py --once    one check, then stop
    python sniper.py --test-hatch   post one sample hatch and stop

Settings come from environment variables (on GitHub: repository secrets), or a local .env file.
"""
import asyncio
import json
import logging
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import aiohttp

import card

HERE = Path(__file__).resolve().parent


def _load_env():
    f = HERE / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
WEBHOOK = os.environ.get("WEBHOOK_URL", "").strip()
PINGS = [p.strip() for p in os.environ.get("PING_USER_IDS", "").split(",") if p.strip().isdigit()]
MIN_DROP = float(os.environ.get("MIN_DROP_PCT") or 20)
MIN_VALUE = float(os.environ.get("MIN_VALUE") or 0)
# Pets never posted (BIG and Rainbow BIG of these). Override with IGNORE_PETS="Name A,Name B".
IGNORE = {n.strip().lower() for n in (os.environ.get("IGNORE_PETS") or "Party Frog,Party Penguin").split(",") if n.strip()}
POLL_S = max(30, int(os.environ.get("POLL_SECONDS") or 90))
# The site only re-reads the Global Market every 15 minutes (its "market_at" moves in 900 s steps). So the loop
# sleeps until just before the next read is due, then looks every FAST_S seconds until the new data shows up.
SITE_EVERY = 900
FAST_S = max(2, int(os.environ.get("FAST_POLL_SECONDS") or 5))
RUN_FOR = int(os.environ.get("RUN_FOR_SECONDS") or 0)  # 0 = forever; on GitHub Actions a job stops after ~5h45m
DATA = Path(os.environ.get("DATA_DIR") or Path(os.environ.get("LOCALAPPDATA", HERE)) / "PuSniper")
DATA.mkdir(parents=True, exist_ok=True)
STATE_F = DATA / "state.json"

BASE = "https://petsuniverse.org"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout),
                              logging.FileHandler(DATA / "sniper.log", encoding="utf-8")])
log = logging.getLogger("sniper")

_session = None
_last_req = [0.0]


# ------------------------------------------------------------------ site
async def session():
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30))
    return _session


async def api(query, referer="/values"):
    """GET /api/public.php?<query>, at most one request per second, retries on 429/5xx."""
    s = await session()
    for attempt in range(4):
        wait = 1.0 - (time.monotonic() - _last_req[0])
        if wait > 0:
            await asyncio.sleep(wait)
        _last_req[0] = time.monotonic()
        try:
            async with s.get(f"{BASE}/api/public.php?{query}", headers={
                    "User-Agent": UA, "Referer": BASE + referer, "Accept": "application/json"}) as r:
                if r.status == 429 or r.status >= 500:
                    await asyncio.sleep(5 * (attempt + 1))
                    continue
                r.raise_for_status()
                return json.loads(await r.text())
        except (aiohttp.ClientError, asyncio.TimeoutError, json.JSONDecodeError) as e:
            if attempt == 3:
                raise RuntimeError(f"site failed: {str(e)[:120] or type(e).__name__}")
            await asyncio.sleep(3 * (attempt + 1))
    raise RuntimeError("site is busy")


async def headshot(uid):
    if not uid:
        return None
    try:
        s = await session()
        async with s.get("https://thumbnails.roblox.com/v1/users/avatar-headshot?size=150x150&format=Png"
                         f"&isCircular=false&userIds={int(uid)}", headers={"User-Agent": UA}) as r:
            d = await r.json()
        return ((d.get("data") or [{}])[0]).get("imageUrl")
    except Exception:
        return None


# ------------------------------------------------------------------ picture
_pw = None
_browser = None


async def render(html_doc):
    """HTML -> PNG of the .card element, drawn on the site's origin so pet pictures load."""
    global _pw, _browser
    from playwright.async_api import async_playwright
    for attempt in range(2):
        try:
            if _pw is None:
                _pw = await async_playwright().start()
            if _browser is None or not _browser.is_connected():
                try:
                    _browser = await _pw.chromium.launch(channel="chrome")
                except Exception:
                    _browser = await _pw.chromium.launch()
            ctx = await _browser.new_context(viewport={"width": 1040, "height": 900}, device_scale_factor=2,
                                             user_agent=UA, bypass_csp=True)
            try:
                pg = await ctx.new_page()
                try:
                    await pg.goto(f"{BASE}/api/public.php?r=meta", wait_until="domcontentloaded", timeout=30000)
                except Exception as e:
                    log.warning("site origin failed (pet picture may be missing): %s", str(e)[:100])
                await pg.set_content(html_doc, wait_until="networkidle", timeout=25000)
                try:
                    await pg.wait_for_function("document.fonts.status === 'loaded'", timeout=10000)
                except Exception:
                    pass
                return await pg.locator(".card").screenshot(omit_background=True, timeout=15000)
            finally:
                await ctx.close()
        except Exception as e:
            log.warning("picture failed (try %d): %s", attempt + 1, str(e)[:150])
            try:
                if _browser:
                    await _browser.close()
            except Exception:
                pass
            _browser = None
    return None


# ------------------------------------------------------------------ webhook
async def post(text, png=None, ping=False):
    if not WEBHOOK:
        log.error("WEBHOOK_URL is missing in .env")
        return False
    payload = {"content": text, "allowed_mentions": {"users": PINGS if ping else []},
               "username": "PU Sniper"}
    s = await session()
    for attempt in range(3):
        form = aiohttp.FormData()
        if png:
            payload["attachments"] = [{"id": 0, "filename": "alert.png"}]
            form.add_field("files[0]", png, filename="alert.png", content_type="image/png")
        form.add_field("payload_json", json.dumps(payload), content_type="application/json")
        async with s.post(WEBHOOK + "?wait=true", data=form) as r:
            if r.status == 429:
                d = await r.json()
                await asyncio.sleep(float(d.get("retry_after", 2)) + 0.5)
                continue
            if r.status >= 300:
                log.error("webhook answered %s: %s", r.status, (await r.text())[:200])
                return False
            try:
                return (await r.json()).get("id") or True  # the message id, so a picture can be added to it later
            except Exception:
                return True
    return False


async def attach(msg_id, text, png, ping=False):
    """Add the picture to a message that is already posted (the text and ping go out first, the picture follows)."""
    payload = {"content": text, "allowed_mentions": {"users": PINGS if ping else []},
               "attachments": [{"id": 0, "filename": "alert.png"}]}
    s = await session()
    for attempt in range(3):
        form = aiohttp.FormData()
        form.add_field("files[0]", png, filename="alert.png", content_type="image/png")
        form.add_field("payload_json", json.dumps(payload), content_type="application/json")
        async with s.patch(f"{WEBHOOK}/messages/{msg_id}", data=form) as r:
            if r.status == 429:
                d = await r.json()
                await asyncio.sleep(float(d.get("retry_after", 2)) + 0.5)
                continue
            if r.status >= 300:
                log.error("adding the picture answered %s: %s", r.status, (await r.text())[:200])
                return False
            return True
    return False


# ------------------------------------------------------------------ logic
def watched(item):
    """Only BIG uniques (BIG and Rainbow BIG), like the site's Uniques + BIG filter. No exclusives."""
    k = str(item.get("k", ""))
    if not k.startswith("P:") or "|" not in k or "BIG" not in k.split("|", 1)[1].split("+"):
        return False
    if item.get("cat") != "Unique":
        return False
    if k[2:].split("|", 1)[0].strip().lower() in IGNORE:
        return False
    rap = item.get("rap")
    return not (MIN_VALUE and rap is not None and rap < MIN_VALUE)


def chips(item):
    k = str(item.get("k", ""))
    out = []
    if "|" in k:
        for v in k.split("|", 1)[1].split("+"):  # mutations, with the site's icon
            out.append((card.MUTS.get(v) or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", v), v.lower(), v if v in card.MUTS else None))
    tier = item.get("tier")
    if tier and tier != "Normal" and not any(t == tier for t, _ in out):
        out.append((tier, tier.lower()))
    out.append((item.get("cat") or "Pet", ""))
    return out


def ago(ts):
    m = max(0, int((time.time() - ts) // 60)) if ts else None
    if m is None:
        return None
    return "just now" if m < 1 else f"{m} min ago" if m < 60 else f"{m // 60} h {m % 60} min ago"


def left(ts):
    if not ts:
        return None
    s = max(0, int(ts - time.time()))
    d, h = s // 86400, (s % 86400) // 3600
    return f"{d}d {h}h" if d else f"{h}h {(s % 3600) // 60}m"


def okey(o):
    return f"{o.get('u')}:{o.get('t')}:{o.get('s')}"


PING_KINDS = {"first", "only", "cheap"}


def reason(kind, name, price, nxt, drop):
    """Why this post was made, in plain words (also printed on the picture)."""
    return {
        "first": f"{name} just got listed and it's the only one on the market",
        "only": f"Only {name} listed on the market right now",
        "cheap": f"{drop:.0f}% cheaper than usual: {price} vs {card.short(nxt)} for the next cheapest" if nxt else "",
        "new": ("New listing" if not nxt else
                f"New listing, {drop:.0f}% under the next cheapest ({card.short(nxt)})" if drop > 0 else
                f"New listing, the cheapest one on the market is {card.short(nxt)}"),
        "test": "Test alert",
    }[kind]


async def alert(kind, item, offer, nxt, listings):
    drop = (1 - offer["p"] / nxt) * 100 if nxt else None
    price = card.short(offer.get("p"))
    why = reason(kind, item.get("name"), price, nxt, drop)
    icon = card.KINDS.get(kind, card.KINDS["test"])[0].split()[0]
    seller = f" by {offer['n']}" if offer.get("n") else ""
    ping = kind in PING_KINDS
    pings = " ".join(f"<@{p}>" for p in PINGS) + "\n" if ping and PINGS else ""
    text = f"{pings}{icon} **{item.get('name')}** for **{price}** each{seller}\n-# {why}"
    # Seconds matter: the text and the ping go out first, drawing the picture takes a few seconds more.
    msg = await post(text, None, ping=ping)
    log.info("alert %s %s %s -> %s", kind, item.get("name"), price, "sent" if msg else "FAILED")
    c = {"kind": kind, "why": why, "name": item.get("name"), "tier": item.get("tier"), "chips": chips(item), "icon": item.get("icon"),
         "price": offer.get("p"), "next": nxt, "drop": drop, "value": item.get("rap"),
         "amount": offer.get("a"), "listings": listings, "ends": left(offer.get("e")),
         "listed": ago(offer.get("t")), "seller": f"@{offer['n']}" if offer.get("n") else None,
         "seller_avatar": await headshot(offer.get("u")), "sales": item.get("sales"),
         "when": datetime.now().strftime("%H:%M")}
    png = await render(card.build(c))
    if png and msg and msg is not True:
        if not await attach(msg, text, png, ping=ping):
            await post("", png)  # could not add it to the first message: send the picture on its own
    elif png:
        await post("", png)


def load_state():
    try:
        return json.loads(STATE_F.read_text(encoding="utf-8"))
    except Exception:
        return {"market_at": 0, "items": {}}


def save_state(st):
    tmp = STATE_F.with_suffix(".tmp")
    tmp.write_text(json.dumps(st), encoding="utf-8")
    tmp.replace(STATE_F)


async def check(st, d):
    """Market: post new listings of watched pets (d is the site's value list)."""
    mat = d.get("market_at") or 0
    if not mat or mat == st.get("market_at"):
        return  # the site hasn't read the market again yet
    first_run = not st.get("market_at")
    prev_at = st.get("market_at") or 0
    items = [i for i in d.get("items") or [] if watched(i)]
    todo = [it for it in items if (it.get("mk") or {}).get("n")]  # every BIG pet that is on the market
    todo.sort(key=lambda it: -(it.get("rap") or 0))  # most valuable first: the site is asked once a second
    for it in items:
        st["items"].setdefault(it["k"], {"seen": [], "was_empty": True})
    st["market_at"] = mat
    log.info("market update: %d BIG pets watched, %d on the market%s", len(items), len(todo),
             " (first run: only remembering what's listed)" if first_run else "")
    for it in todo:
        try:
            m = (await api("r=item&k=" + quote(it["k"]))).get("market") or {}
        except RuntimeError as e:
            log.warning("%s: %s", it.get("name"), e)
            continue
        offers = sorted(m.get("offers") or [], key=lambda o: o.get("p") or 0)
        n = int(m.get("n") or len(offers))
        rec = st["items"][it["k"]]
        seen = set(rec.get("seen") or [])
        new = [] if first_run else [o for o in offers if okey(o) not in seen and (o.get("t") or 0) > prev_at - 60]
        for o in new:  # every new listing is posted; only the good ones ping
            others = [x.get("p") for x in offers if x is not o and x.get("p")]
            if not others and n <= 1:
                kind, nxt = ("first" if rec.get("was_empty", True) else "only"), None
            else:
                nxt = min(others) if others else None
                cheap = nxt and o.get("p") and o["p"] <= nxt * (1 - MIN_DROP / 100)
                kind = "cheap" if cheap else "new"
            await alert(kind, it, o, nxt, n)
        rec["seen"] = [okey(o) for o in offers][-30:]
    for it in items:  # remember which pets had nothing listed (for "first" vs "only")
        st["items"][it["k"]]["was_empty"] = not (it.get("mk") or {}).get("n")
    save_state(st)


def one_in(pct):
    """Hatch chance is a percent: 0.0025 -> '1 in 40K'."""
    return f"1 in {card.short(round(100 / pct))}" if pct and 0 < pct < 100 else None


async def check_hatches(st, d):
    """Hatches: post (no ping) every hatch of a watched pet from the site's live hatch feed."""
    pets = {i["k"][2:]: i for i in d.get("items") or [] if watched(i)}  # 'Gravy Gobbler|BIG' -> value item
    feed = (await api("r=hatches&limit=60&kind=pets&q=", "/hatches")).get("list") or []
    first_run = "hatch_seen" not in st
    seen = set(st.get("hatch_seen") or [])
    for h in sorted(feed, key=lambda h: h.get("at") or 0):
        hid = h.get("id") or f"{h.get('uid')}:{h.get('at')}:{h.get('pet')}"
        if hid in seen:
            continue
        seen.add(hid)
        st.setdefault("hatch_seen", []).append(hid)
        it = pets.get(h.get("pet"))
        if first_run or not it:
            continue
        await hatch_alert(h, it)
    st["hatch_seen"] = (st.get("hatch_seen") or [])[-500:]
    if first_run:
        log.info("hatches: first run, remembering %d hatches already in the feed", len(seen))
    save_state(st)


async def hatch_alert(h, it):
    c = {"name": h.get("pretty") or it.get("name"), "tier": it.get("tier"), "chips": chips(it), "icon": h.get("icon") or it.get("icon"),
         "value": it.get("rap"), "exists": it.get("ex"), "odds": one_in(h.get("chance")),
         "serial": h.get("serial"), "egg": h.get("source"), "player": h.get("display") or h.get("name"),
         "username": h.get("name"), "avatar": await headshot(h.get("uid")),
         "when": datetime.fromtimestamp(h["at"]).strftime("%H:%M") if h.get("at") else ""}
    png = await render(card.build_hatch(c))
    who = h.get("name") or "Someone"
    odds = f" ({c['odds']})" if c["odds"] else ""
    serial = f" #{h['serial']}" if h.get("serial") else ""
    text = f"🥚 **{who}** hatched **{c['name']}{serial}** from {h.get('source') or 'an egg'}{odds}"
    ok = await post(text, png, ping=False)
    log.info("hatch %s by %s -> %s", c["name"], who, "sent" if ok else "FAILED")


async def test():
    """One sample alert: the most valuable watched pet that is on the market right now."""
    d = await api("r=values")
    items = [i for i in d.get("items") or [] if watched(i) and (i.get("mk") or {}).get("n")]
    it = max(items, key=lambda i: i.get("rap") or 0)
    m = (await api("r=item&k=" + quote(it["k"]))).get("market") or {}
    offers = sorted(m.get("offers") or [], key=lambda o: o.get("p") or 0)
    nxt = offers[1]["p"] if len(offers) > 1 else None
    await alert("test", it, offers[0], nxt, int(m.get("n") or len(offers)))


async def test_hatch():
    """One sample hatch post using a real BIG unique and a made-up hatch."""
    d = await api("r=values")
    it = max((i for i in d.get("items") or [] if watched(i)), key=lambda i: i.get("rap") or 0)
    await hatch_alert({"id": "test", "at": time.time(), "name": "TestPlayer", "pretty": it.get("name"),
                       "serial": 101, "source": "Test Egg", "chance": 0.0001, "icon": it.get("icon")}, it)


def next_wait(st, now=None):
    """Seconds to sleep before the next look at the site. The site re-reads the market every SITE_EVERY seconds
    (its market_at), so wake up shortly before that, then look every FAST_S seconds until the new data shows up."""
    at = st.get("market_at") or 0
    if not at:
        return POLL_S
    into = (now or time.time()) - at           # seconds since the site's last read
    due = SITE_EVERY - 20                       # start looking 20 s before the next read is due
    if into < due:
        return max(1.0, min(POLL_S, due - into))
    if into <= SITE_EVERY + 240:                # due, or a little late: look often
        return FAST_S
    return POLL_S                               # the site skipped a read: back to the normal rhythm


async def main():
    args = set(sys.argv[1:])
    try:
        if "--test" in args:
            await test()
            return
        if "--test-hatch" in args:
            await test_hatch()
            return
        st = load_state()
        log.info("PU Sniper started: min drop %.0f%%, min value %s, every %ss, %d pings",
                 MIN_DROP, card.short(MIN_VALUE), POLL_S, len(PINGS))
        start = time.time()
        last_hatch = 0.0
        while not RUN_FOR or time.time() - start < RUN_FOR:
            try:
                d = await api("r=values")
                jobs = [check]
                if time.time() - last_hatch >= POLL_S - 1:  # the hatch feed keeps its own, slower rhythm
                    jobs.append(check_hatches)
                    last_hatch = time.time()
                for job in jobs:
                    try:
                        await job(st, d)
                    except Exception as e:
                        log.warning("%s failed: %s", job.__name__, str(e)[:200])
            except Exception as e:
                log.warning("value list failed: %s", str(e)[:200])
            if "--once" in args:
                return
            await asyncio.sleep(next_wait(st))
    finally:
        if _session:
            await _session.close()
        if _browser:
            await _browser.close()
        if _pw:
            await _pw.stop()


if __name__ == "__main__":
    asyncio.run(main())

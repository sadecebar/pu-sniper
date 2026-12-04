"""PU Sniper: watches the Pets Universe Global Market (through petsuniverse.org) for unique and
BIG pets and posts a picture to a Discord webhook when one is listed much cheaper than the next
cheapest offer, or when it is the first / only listing.

    python sniper.py           run forever
    python sniper.py --test    post one sample alert (with a real pet) and stop
    python sniper.py --once    one check, then stop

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
POLL_S = max(30, int(os.environ.get("POLL_SECONDS") or 90))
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
async def post(text, png=None):
    if not WEBHOOK:
        log.error("WEBHOOK_URL is missing in .env")
        return False
    payload = {"content": text, "allowed_mentions": {"users": PINGS},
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
            return True
    return False


# ------------------------------------------------------------------ logic
def watched(item):
    """Unique pets and every BIG pet (BIG pets can also be exclusives)."""
    k = str(item.get("k", ""))
    if not k.startswith("P:"):
        return False
    if not (item.get("cat") == "Unique" or "BIG" in k.split("|", 1)[-1].split("+")):
        return False
    rap = item.get("rap")
    return not (MIN_VALUE and rap is not None and rap < MIN_VALUE)


def chips(item):
    k = str(item.get("k", ""))
    out = []
    if "|" in k:
        for v in k.split("|", 1)[1].split("+"):
            out.append((re.sub(r"(?<=[a-z])(?=[A-Z])", " ", v), v.lower()))  # TrickOrTreat -> Trick Or Treat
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


async def alert(kind, item, offer, nxt, listings):
    drop = (1 - offer["p"] / nxt) * 100 if nxt else None
    c = {"kind": kind, "name": item.get("name"), "chips": chips(item), "icon": item.get("icon"),
         "price": offer.get("p"), "next": nxt, "drop": drop, "value": item.get("rap"),
         "amount": offer.get("a"), "listings": listings, "ends": left(offer.get("e")),
         "listed": ago(offer.get("t")), "seller": f"@{offer['n']}" if offer.get("n") else None,
         "seller_avatar": await headshot(offer.get("u")), "sales": item.get("sales"),
         "when": datetime.now().strftime("%H:%M")}
    png = await render(card.build(c))
    price = card.short(offer.get("p"))
    what = {"cheap": f"**{price}** each, {drop:.0f}% under the next cheapest ({card.short(nxt)})" if nxt else "",
            "first": f"first listing, **{price}** each",
            "only": f"only listing on the market, **{price}** each",
            "test": f"test alert, **{price}** each"}[kind]
    seller = f" by {offer['n']}" if offer.get("n") else ""
    pings = " ".join(f"<@{p}>" for p in PINGS)
    text = f"{pings} **{item.get('name')}**: {what}{seller}".strip()
    ok = await post(text, png)
    log.info("alert %s %s %s -> %s", kind, item.get("name"), price, "sent" if ok else "FAILED")


def load_state():
    try:
        return json.loads(STATE_F.read_text(encoding="utf-8"))
    except Exception:
        return {"market_at": 0, "items": {}}


def save_state(st):
    tmp = STATE_F.with_suffix(".tmp")
    tmp.write_text(json.dumps(st), encoding="utf-8")
    tmp.replace(STATE_F)


async def check(st):
    d = await api("r=values")
    mat = d.get("market_at") or 0
    if not mat or mat == st.get("market_at"):
        return  # the site hasn't read the market again yet
    first_run = not st.get("market_at")
    prev_at = st.get("market_at") or 0
    items = [i for i in d.get("items") or [] if watched(i)]
    todo = []
    for it in items:
        mk = it.get("mk") or {}
        n, lo = int(mk.get("n") or 0), mk.get("lo")
        old = st["items"].get(it["k"]) or {"n": 0, "lo": None, "seen": []}
        if not first_run and n and (old["n"] == 0 or (old["lo"] is not None and lo is not None and lo < old["lo"])):
            todo.append(it)  # a new listing appeared, or the cheapest price went down
        old.update(n=n, lo=lo)
        st["items"][it["k"]] = old
    st["market_at"] = mat
    if first_run:
        log.info("first run: remembering %d pets, alerts start from the next market update", len(items))
        save_state(st)
        return
    log.info("market update: %d pets watched, %d to look at", len(items), len(todo))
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
        new = [o for o in offers if okey(o) not in seen and (o.get("t") or 0) > prev_at - 60]
        if new:
            o = new[0]  # the cheapest new listing
            others = [x.get("p") for x in offers if x is not o and x.get("p")]
            if not others:
                await alert("first" if rec.get("was_empty", True) else "only", it, o, None, n)
            else:
                nxt = min(others)
                if o.get("p") and o["p"] <= nxt * (1 - MIN_DROP / 100):
                    await alert("cheap", it, o, nxt, n)
        rec["seen"] = [okey(o) for o in offers][-30:]
    for it in items:  # remember which pets had nothing listed (for "first" vs "only")
        st["items"][it["k"]]["was_empty"] = not (it.get("mk") or {}).get("n")
    save_state(st)


async def test():
    """One sample alert: the most valuable watched pet that is on the market right now."""
    d = await api("r=values")
    items = [i for i in d.get("items") or [] if watched(i) and (i.get("mk") or {}).get("n")]
    it = max(items, key=lambda i: i.get("rap") or 0)
    m = (await api("r=item&k=" + quote(it["k"]))).get("market") or {}
    offers = sorted(m.get("offers") or [], key=lambda o: o.get("p") or 0)
    nxt = offers[1]["p"] if len(offers) > 1 else None
    await alert("test", it, offers[0], nxt, int(m.get("n") or len(offers)))


async def main():
    args = set(sys.argv[1:])
    try:
        if "--test" in args:
            await test()
            return
        st = load_state()
        log.info("PU Sniper started: min drop %.0f%%, min value %s, every %ss, %d pings",
                 MIN_DROP, card.short(MIN_VALUE), POLL_S, len(PINGS))
        start = time.time()
        while not RUN_FOR or time.time() - start < RUN_FOR:
            try:
                await check(st)
            except Exception as e:
                log.warning("check failed: %s", str(e)[:200])
            if "--once" in args:
                return
            await asyncio.sleep(POLL_S)
    finally:
        if _session:
            await _session.close()
        if _browser:
            await _browser.close()
        if _pw:
            await _pw.stop()


if __name__ == "__main__":
    asyncio.run(main())

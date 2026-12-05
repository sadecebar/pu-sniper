"""The alert picture: pet on the left, the deal on the right."""
import html

KINDS = {  # kind -> (tag, accent, glow)
    "cheap": ("🔥 CHEAP LISTING", "#fb923c", "rgba(249,115,22,.5)"),
    "first": ("🆕 FIRST LISTING", "#4ade80", "rgba(34,197,94,.45)"),
    "only": ("⭐ ONLY LISTING", "#facc15", "rgba(250,204,21,.45)"),
    "new": ("📢 NEW LISTING", "#60a5fa", "rgba(59,130,246,.42)"),
    "test": ("🧪 TEST ALERT", "#94a3b8", "rgba(148,163,184,.4)"),
}


def short(v):
    """2181 -> '2,181'; 163.3 -> '163'; 23294.6 -> '23.29K'; 133386693 -> '133.4M'."""
    if v is None:
        return None
    v = float(v)
    for div, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if v >= div * (10 if suf == "K" else 1):
            x = v / div
            t = f"{x:.2f}" if x < 10 else f"{x:.1f}" if x < 100 else f"{x:.0f}"
            return (t.rstrip("0").rstrip(".") if "." in t else t) + suf
    return f"{v:,.2f}".rstrip("0").rstrip(".") if v < 10 and v != int(v) else f"{v:,.0f}"


def ui(name, cls="ic"):
    """An icon from the site (petsuniverse.org/assets/game/ui): 'gm' = Global Market globe, 'eggs' = egg."""
    return f'<img class="{cls}" src="/assets/game/ui/{name}.webp">'


def pet_img(icon):
    """Pet picture loaded the way the site does it (the page is drawn on the site's origin)."""
    if not icon:
        return '<div class="nopet">🥚</div>'
    return (f'<img class="pet" src="/assets/game/s/{icon}.webp" '
            f'onerror="if(!this.dataset.t){{this.dataset.t=1;this.src=\'/img.php?a={icon}\'}}else{{this.remove()}}">')


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=block');
*{box-sizing:border-box;margin:0;padding:0}
body{background:transparent;font-family:'Outfit','Noto Sans','DejaVu Sans',sans-serif;color:#f4f4f7}
.card{width:1000px;border-radius:30px;padding:26px 28px 20px;position:relative;overflow:hidden;
  background:radial-gradient(90% 80% at 20% 30%,var(--glow) 0%,rgba(0,0,0,0) 60%),
             linear-gradient(180deg,#17151f 0%,#0d0c12 100%);
  border:1.5px solid color-mix(in srgb,var(--accent) 45%,transparent)}
.card:before{content:"";position:absolute;inset:0;pointer-events:none;
  background-image:radial-gradient(rgba(255,255,255,.55) 1px,transparent 1.5px);background-size:46px 46px;opacity:.10}
.top{display:flex;justify-content:space-between;align-items:center;position:relative}
.tag{display:flex;align-items:center;gap:10px;font-size:15px;font-weight:800;letter-spacing:.16em;color:var(--accent);padding:8px 16px;border-radius:99px;
  background:color-mix(in srgb,var(--accent) 14%,transparent);border:1px solid color-mix(in srgb,var(--accent) 40%,transparent)}
.tag .ic{width:34px;height:34px;object-fit:contain;margin:-8px 0 -8px -6px}
.badge{position:absolute;left:6px;top:0;width:96px;height:96px;object-fit:contain;filter:drop-shadow(0 6px 10px rgba(0,0,0,.5));z-index:2}
.who .r{display:flex;align-items:center;gap:12px}
.who .r .ic{width:52px;height:52px;object-fit:contain}
.was .src{display:flex;align-items:center;justify-content:flex-end;gap:10px}
.was .src .ic{width:56px;height:56px;object-fit:contain}
.when{font-size:15px;color:#a1a1b5;font-weight:600}
.body{display:flex;gap:26px;align-items:center;margin-top:8px;position:relative}
.left{width:390px;flex:none}
.right{flex:1;min-width:0}
.hero{height:280px;display:flex;align-items:center;justify-content:center;position:relative}
.halo{position:absolute;width:280px;height:280px;border-radius:50%;background:radial-gradient(circle,var(--glow) 0%,rgba(0,0,0,0) 68%)}
.ring{position:absolute;width:240px;height:240px;border-radius:50%;border:2px dashed color-mix(in srgb,var(--accent) 35%,transparent)}
.pet{position:relative;width:250px;max-height:250px;object-fit:contain;filter:drop-shadow(0 18px 26px rgba(0,0,0,.6))}
.nopet{position:relative;font-size:140px}
.spark{position:absolute;color:var(--accent);opacity:.9}
h1{font-size:38px;font-weight:800;text-align:center;line-height:1.05;position:relative}
.sub{display:flex;justify-content:center;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
.chip{font-size:15px;font-weight:700;padding:5px 13px;border-radius:99px;background:#ffffff12;color:#e2e2ec}
.chip.big{background:#f43f5e;color:#fff}.chip.rainbow{background:linear-gradient(90deg,#f87171,#facc15,#4ade80,#60a5fa,#c084fc);color:#111}
.muts{position:absolute;top:18px;right:calc(50% - 158px);display:flex;flex-direction:column;gap:6px;z-index:2}
.muts img{width:64px;height:64px;object-fit:contain;filter:drop-shadow(0 4px 8px rgba(0,0,0,.65))}
.chip.golden{background:#facc15;color:#111}.chip.diamond{background:#67e8f9;color:#111}
.deal{border-radius:22px;padding:18px 22px;background:color-mix(in srgb,var(--accent) 13%,transparent);
  border:1.5px solid color-mix(in srgb,var(--accent) 45%,transparent);display:flex;align-items:center;gap:18px}
.deal .k{font-size:14px;color:#c9c9d6;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.deal .price{font-size:54px;font-weight:800;color:var(--accent);line-height:1.05;white-space:nowrap}
.deal .was{margin-left:auto;text-align:right}
.deal .was s{font-size:26px;font-weight:700;color:#a1a1b5}
.deal .was .old{display:flex;align-items:center;justify-content:flex-end;gap:8px;margin-top:4px;font-size:26px;font-weight:700;color:#a1a1b5}
.deal .was .old s{text-decoration:line-through;text-decoration-thickness:3px;text-decoration-color:#a1a1b5cc}
.deal .pct{display:inline-block;margin-top:6px;font-size:24px;font-weight:800;color:#111;background:var(--accent);
  border-radius:12px;padding:3px 12px}
.deal .pct.up{background:#ffffff1c;color:#d7d7e3}
.why{position:relative;margin-top:14px;padding:10px 16px;border-radius:14px;font-size:19px;font-weight:700;
  color:var(--accent);background:color-mix(in srgb,var(--accent) 10%,transparent)}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:10px}
.tile{background:#ffffff0b;border:1px solid #ffffff12;border-radius:18px;padding:12px 15px}
.tile .k{font-size:12.5px;color:#9a9ab0;font-weight:600;letter-spacing:.06em;text-transform:uppercase}
.tile .v{font-size:24px;font-weight:800;margin-top:3px;white-space:nowrap}
.who{display:flex;align-items:center;gap:14px;margin-top:10px;padding:12px 16px;border-radius:18px;
  background:#ffffff0b;border:1px solid #ffffff12}
.av{width:50px;height:50px;border-radius:50%;background:#2a2838;object-fit:cover;flex:none}
.who .n{font-size:21px;font-weight:800}
.who .u{font-size:14px;color:#9a9ab0}
.who .r{margin-left:auto;text-align:right}
.who .r .k{font-size:12px;color:#9a9ab0;letter-spacing:.06em;text-transform:uppercase;font-weight:600}
.who .r .v{font-size:18px;font-weight:800}
.foot{display:flex;justify-content:space-between;margin-top:14px;font-size:13px;color:#7c7c92;position:relative}
"""


# Mutations, same names and icons as the site (/assets/game/ui/mut_<key>.webp).
MUTS = {"UpsideDown": "Upside Down", "Taco": "Taco", "Wet": "Wet", "UFO": "UFO", "Hacker": "Hacker",
        "Rainbow": "Rainbow", "Evil": "Evil", "Shadow": "Shadow", "TrickOrTreat": "Trick or Treat", "BIG": "BIG"}


# Golden and Diamond pets get a gold or diamond card.
TIER_THEME = {"Golden": ("#fbbf24", "rgba(245,158,11,.55)"), "Diamond": ("#67e8f9", "rgba(34,211,238,.5)")}
TIER_CSS = """
.card.tier-golden{border:2px solid rgba(251,191,36,.8);background:
  linear-gradient(115deg,rgba(0,0,0,0) 22%,rgba(255,226,140,.10) 38%,rgba(0,0,0,0) 52%,rgba(255,226,140,.06) 64%,rgba(0,0,0,0) 74%),
  radial-gradient(120% 70% at 50% 0%,rgba(251,191,36,.45) 0%,rgba(0,0,0,0) 60%),
  linear-gradient(160deg,#2c2008 0%,#130e05 55%,#1f1607 100%)}
.card.tier-diamond{border:2px solid rgba(103,232,249,.8);background:
  linear-gradient(115deg,rgba(0,0,0,0) 22%,rgba(210,250,255,.10) 38%,rgba(0,0,0,0) 52%,rgba(210,250,255,.06) 64%,rgba(0,0,0,0) 74%),
  radial-gradient(120% 70% at 50% 0%,rgba(103,232,249,.42) 0%,rgba(0,0,0,0) 60%),
  linear-gradient(160deg,#08242e 0%,#061016 55%,#0a1f29 100%)}
"""


def tier_of(pet=None, name=None):
    """'Golden Turkey Titan|Taco' -> 'Golden'. Without the key, read it off the shown name."""
    base = str(pet).split("|")[0] if pet else str(name or "")
    if not pet:
        while True:
            m = next((n for n in MUTS.values() if base.startswith(n + " ")), None)
            if not m:
                break
            base = base[len(m) + 1:]
    return next((t for t in TIER_THEME if base.startswith(t + " ")), None)


# How the site draws mutated pets: colour layers masked to the pet's shape, Upside Down flipped.
FX = {"Rainbow": "fx-rainbow", "Evil": "fx-evil", "Shadow": "fx-shadow", "TrickOrTreat": "fx-candy"}
FX_ALPHA = {"fx-shadow": {88364367261026: ".45", 112106132131377: ".45", 119502896335623: ".45",
                          79630354046970: ".45", 125813682575038: ".45"},
            "fx-rainbow": {78471204659276: ".85"}}  # per-picture strength, same as the site
FX_CSS = """
.pw{position:relative;display:inline-flex;line-height:0}
.pw.flip{rotate:180deg}
.fx{position:absolute;inset:0;mix-blend-mode:multiply;pointer-events:none;opacity:var(--a);
  -webkit-mask-size:contain;mask-size:contain;-webkit-mask-repeat:no-repeat;mask-repeat:no-repeat;
  -webkit-mask-position:center;mask-position:center}
.fx-rainbow{--a:.65;background:repeating-linear-gradient(125deg,red 0,#ff8000,#ff0,#80ff00,#0f0,#00ff80,#0ff,#0080ff,#00f,#7f00ff,#f0f,#ff0080,red 85%)}
.fx-candy{--a:.5;background:repeating-linear-gradient(125deg,#ffe161 0,#ffd661,#ffb661,#ff8c61,#ff6161,#ff6180,#ff618c,#ff6180,#ff6161,#ff8c61,#ffb661,#ffd661,#ffe161 85%)}
.fx-shadow{--a:.78;background:#100a1a}
.fx-evil{--a:.22;background:red}
"""
_FX_JS = ("<script>(()=>{const w=document.currentScript.parentNode,i=w.querySelector('img');if(!i)return;"
          "const s=()=>w.querySelectorAll('.fx').forEach(f=>{f.style.webkitMaskImage=f.style.maskImage="
          "'url(\"'+(i.currentSrc||i.src)+'\")'});i.addEventListener('load',s);if(i.complete&&i.naturalWidth)s()})()</script>")


def mutate(pet_html, keys, icon=None):
    """Draw the pet the way the site does for its mutations (Rainbow, Shadow, Evil, Trick or Treat
    colours; Upside Down flipped). Other mutations only get their icon."""
    keys = list(keys or [])
    fx = [FX[k] for k in keys if k in FX]
    if not fx and "UpsideDown" not in keys:
        return pet_html
    try:
        icon = int(icon)
    except (TypeError, ValueError):
        icon = None
    layers = "".join(f'<span class="fx {f}"' + (f' style="--a:{FX_ALPHA[f][icon]}"' if icon in FX_ALPHA.get(f, {}) else "")
                     + '></span>' for f in fx)
    return f'<span class="pw{" flip" if "UpsideDown" in keys else ""}">{pet_html}{layers}{_FX_JS}</span>'


# The mutation icons raining down the card background, faint (BIG left out: it's the pet's size).
MUT_BG_CSS = """
.mbg{position:absolute;inset:0;pointer-events:none;overflow:hidden;
  -webkit-mask-image:linear-gradient(#000 0%,rgba(0,0,0,.25) 100%);mask-image:linear-gradient(#000 0%,rgba(0,0,0,.25) 100%)}
.drop{position:absolute;width:var(--s);height:var(--s);rotate:var(--r);opacity:var(--o)}
.drop img{width:100%;height:100%;object-fit:contain}
.drop:before{content:"";position:absolute;left:50%;bottom:78%;width:2px;height:calc(var(--s) * 1.5);translate:-50% 0;
  border-radius:2px;background:linear-gradient(rgba(255,255,255,0),rgba(255,255,255,.55))}
.card>*:not(.mbg){position:relative}
"""


def mut_bg(keys):
    import random
    keys = [k for k in keys or [] if k in MUTS and k != "BIG"]
    if not keys:
        return ""
    rnd = random.Random("+".join(keys))  # same pattern every time for the same mutations
    cols, rows, drops = 9, 5, []
    for row in range(rows):
        for col in range(cols):
            if rnd.random() < .3:
                continue
            k = keys[(row * cols + col) % len(keys)]
            left = (col + rnd.uniform(.05, .85)) / cols * 100
            top = (row + rnd.uniform(-.2, .6)) / rows * 100
            size = rnd.randint(30, 54)
            drops.append(f'<span class="drop" style="left:{left:.1f}%;top:{top:.1f}%;--s:{size}px;'
                         f'--r:{rnd.uniform(4, 18):.0f}deg;--o:{rnd.uniform(.13, .24):.2f}">'
                         f'<img src="/assets/game/ui/mut_{k}.webp"></span>')
    return f'<div class="mbg">{"".join(drops)}</div>'


def chip_html(chips):
    return "".join(f'<span class="chip {html.escape(cls)}">{html.escape(str(t))}</span>' for t, cls, *_ in chips or [])


def mut_badges(chips):
    """The site's mutation icons, stacked on the pet like in game."""
    keys = [m[0] for _, _, *m in chips or [] if m and m[0] in MUTS]
    if not keys:
        return ""
    return '<div class="muts">' + "".join(f'<img src="/assets/game/ui/mut_{m}.webp" title="{MUTS[m]}">' for m in keys) + "</div>"


def build(c):
    """c: kind, name, chips[(text, cls)], icon, price, next, drop, value, amount, listings, ends,
    listed, seller, seller_avatar, sales, when."""
    tag, accent, glow = KINDS.get(c.get("kind"), KINDS["test"])
    tier = c.get("tier") if c.get("tier") in TIER_THEME else None
    tcls = f" tier-{tier.lower()}" if tier else ""
    e = lambda x: html.escape(str(x)) if x not in (None, "") else ""
    chips = chip_html(c.get("chips"))
    if c.get("next") and (c.get("drop") or 0) > 0:
        was = (f'<div class="was"><div class="k">Next cheapest</div><div class="old"><span>🎫</span><s>{e(short(c["next"]))}</s></div>'
               f'<span class="pct">-{c["drop"]:.0f}%</span></div>')
    elif c.get("next"):
        was = (f'<div class="was"><div class="k">Cheapest other</div><s style="text-decoration:none">🎫 {e(short(c["next"]))}</s><br>'
               f'<span class="pct up">+{-c["drop"]:.0f}%</span></div>')
    else:
        was = '<div class="was"><div class="k">Other listings</div><s style="text-decoration:none">none</s></div>'
    tiles = [("🎫 Site value", short(c.get("value")) or "?"), ("📦 Amount", f"x{c.get('amount') or 1}"),
             ("🏷️ Listings now", c.get("listings") or 1), ("⏳ Ends in", c.get("ends") or "?"),
             ("📈 Sold (14 days)", c.get("sales") if c.get("sales") is not None else "?"),
             ("🕒 Listed", c.get("listed") or "?")]
    grid = "".join(f'<div class="tile"><div class="k">{e(k)}</div><div class="v">{e(v)}</div></div>' for k, v in tiles)
    av = f'<img class="av" src="{e(c["seller_avatar"])}">' if c.get("seller_avatar") else '<div class="av"></div>'
    sparks = "".join(f'<div class="spark" style="left:{x}px;top:{y}px;font-size:{s}px">✦</div>'
                     for x, y, s in ((40, 30, 30), (330, 40, 22), (350, 210, 16), (30, 220, 18)))
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}{FX_CSS}{MUT_BG_CSS}{TIER_CSS}</style></head>
<body><div class="card{tcls}" style="--accent:{accent};--glow:{glow}">{mut_bg([m[0] for _, _, *m in c.get('chips') or [] if m and m[0]])}
  <div class="top"><div class="tag">{ui('gm')}{e(tag.split(' ', 1)[1])}</div><div class="when">{e(c.get('when'))}</div></div>
  <div class="body">
    <div class="left"><div class="hero">{ui('gm', 'badge')}<div class="halo"></div><div class="ring"></div>{sparks}{mutate(pet_img(c.get('icon')), [m[0] for _, _, *m in c.get('chips') or [] if m and m[0]], c.get('icon'))}{mut_badges(c.get('chips'))}</div>
      <h1>{e(c.get('name'))}</h1><div class="sub">{chips}</div></div>
    <div class="right">
      <div class="deal"><div><div class="k">Price each</div><div class="price">🎫 {e(short(c.get('price')))}</div></div>{was}</div>
      <div class="grid">{grid}</div>
      <div class="who">{av}<div><div class="n">{e(c.get('seller') or 'Unknown seller')}</div><div class="u">Seller</div></div>
        <div class="r"><div><div class="k">Buy it on the</div><div class="v">Global Market</div></div>{ui('gm')}</div></div>
    </div>
  </div>
  {f'<div class="why">{e(c["why"])}</div>' if c.get("why") else ""}
  <div class="foot"><span>Pets Universe Global Market</span><span>PU Sniper</span></div>
</div></body></html>"""


def build_hatch(c):
    """Hatch picture: c has name, chips, icon, value, exists, odds, serial, egg, player, username, avatar, when."""
    accent, glow = "#c084fc", "rgba(168,85,247,.5)"
    tier = c.get("tier") if c.get("tier") in TIER_THEME else None
    if tier:
        accent, glow = TIER_THEME[tier]
    tcls = f" tier-{tier.lower()}" if tier else ""
    e = lambda x: html.escape(str(x)) if x not in (None, "") else ""
    tiles = [("🌍 Exists", short(c.get("exists")) if c.get("exists") is not None else "?"),
             ("🎲 Chance", c.get("odds") or "?"),
             ("🔢 Serial", f"#{c['serial']}" if c.get("serial") else "-")]
    grid = "".join(f'<div class="tile"><div class="k">{e(k)}</div><div class="v">{e(v)}</div></div>' for k, v in tiles)
    av = f'<img class="av" src="{e(c["avatar"])}">' if c.get("avatar") else '<div class="av"></div>'
    chips = chip_html(c.get("chips"))
    sparks = "".join(f'<div class="spark" style="left:{x}px;top:{y}px;font-size:{s}px">✦</div>'
                     for x, y, s in ((40, 30, 30), (330, 40, 22), (350, 210, 16), (30, 220, 18)))
    user = f"@{e(c['username'])}" if c.get("username") else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}{FX_CSS}{MUT_BG_CSS}{TIER_CSS}</style></head>
<body><div class="card{tcls}" style="--accent:{accent};--glow:{glow}">{mut_bg([m[0] for _, _, *m in c.get('chips') or [] if m and m[0]])}
  <div class="top"><div class="tag">{ui('eggs')}NEW HATCH</div><div class="when">{e(c.get('when'))}</div></div>
  <div class="body">
    <div class="left"><div class="hero">{ui('eggs', 'badge')}<div class="halo"></div><div class="ring"></div>{sparks}{mutate(pet_img(c.get('icon')), [m[0] for _, _, *m in c.get('chips') or [] if m and m[0]], c.get('icon'))}{mut_badges(c.get('chips'))}</div>
      <h1>{e(c.get('name'))}</h1><div class="sub">{chips}</div></div>
    <div class="right">
      <div class="deal"><div><div class="k">Site value</div><div class="price">🎫 {e(short(c.get('value')) or '?')}</div></div>
        <div class="was"><div class="k">Hatched from</div><div class="src">{ui('eggs')}<s style="text-decoration:none">{e(c.get('egg') or '?')}</s></div></div></div>
      <div class="grid">{grid}</div>
      <div class="who">{av}<div><div class="n">{e(c.get('player') or c.get('username') or '?')}</div><div class="u">{user}</div></div>
        <div class="r"><div class="k">Hatched at</div><div class="v">{e(c.get('when'))}</div></div></div>
    </div>
  </div>
  <div class="why">{e(c.get('player') or 'Someone')} hatched a {e(c.get('name'))}</div>
  <div class="foot"><span>Pets Universe hatches</span><span>PU Sniper</span></div>
</div></body></html>"""

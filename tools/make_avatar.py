"""Draws assets/avatar.png (the webhook's picture) from petsuniverse.org art: a BIG pet in a scope."""
import asyncio
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "avatar.png"
PET = 138680568805323  # Rainbow BIG Bee Trophy

HTML = f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{margin:0;box-sizing:border-box}} body{{background:transparent}}
.av{{width:512px;height:512px;position:relative;border-radius:50%;overflow:hidden;
  background:radial-gradient(circle at 50% 45%,#ffd23f 0%,#f08a24 30%,#7a1f6e 66%,#22091f 100%)}}
.rays{{position:absolute;inset:-40%;background:repeating-conic-gradient(from 0deg,#ffffff14 0 10deg,transparent 10deg 20deg)}}
.pet{{position:absolute;left:50%;top:50%;width:330px;height:330px;object-fit:contain;translate:-50% -50%;
  filter:drop-shadow(0 16px 20px #0008)}}
.ring{{position:absolute;inset:34px;border-radius:50%;border:14px solid #fff;box-shadow:0 0 0 6px #22091f,inset 0 0 0 6px #22091f}}
.h,.v{{position:absolute;background:#fff;box-shadow:0 0 0 5px #22091f}}
.h{{height:12px;top:250px;width:92px}} .h.l{{left:22px}} .h.r{{right:22px}}
.v{{width:12px;left:250px;height:92px}} .v.t{{top:22px}} .v.b{{bottom:22px}}
.tk{{position:absolute;right:58px;bottom:58px;width:132px;height:132px;border-radius:50%;background:#ffd23f;
  border:10px solid #22091f;display:grid;place-items:center}}
.tk img{{width:92px;height:92px;object-fit:contain}}
</style></head><body><div class="av"><div class="rays"></div>
<img class="pet" src="/assets/game/hd/{PET}.webp" onerror="var n=+(this.dataset.t||0);this.dataset.t=n+1;if(n==0)this.src='/assets/game/s/{PET}.webp';else if(n==1)this.src='/img.php?a={PET}';else this.remove()">
<div class="ring"></div><div class="h l"></div><div class="h r"></div><div class="v t"></div><div class="v b"></div>
<div class="tk"><img src="/assets/game/ut/ticket_sm.webp"></div></div></body></html>"""


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        try:
            b = await pw.chromium.launch(channel="chrome")
        except Exception:
            b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 512, "height": 512}, bypass_csp=True)
        pg = await ctx.new_page()
        await pg.goto("https://petsuniverse.org/api/public.php?r=meta", wait_until="domcontentloaded")
        await pg.set_content(HTML, wait_until="networkidle")
        OUT.parent.mkdir(exist_ok=True)
        await pg.locator(".av").screenshot(path=str(OUT), omit_background=True)
        await b.close()
    print("saved", OUT)


asyncio.run(main())

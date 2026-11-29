"""Exact Instagram follower counts read from the logged-in profile page, when the mobile API won't answer.

The profile header shows "92K followers", but the number's element carries the exact count in its title
attribute ("92,392"). This is the brand collab scan skill's dom_profiles() method (InstagramAnalytics repo,
core/ig_web.py), ported here: one headless browser, the same session cookies as the mobile client.
"""
from __future__ import annotations

import asyncio
import re
import urllib.parse

from playwright.async_api import async_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36")
HEADER_JS = r"""() => {
  const header = document.querySelector('header');
  if (!header) return {followers: null};
  for (const el of header.querySelectorAll('*')) {
    const t = (el.innerText || '').trim().toLowerCase();
    if (/^[\d.,km]+\s+followers?$/.test(t)) {
      const s = el.querySelector('span[title]');
      return {followers: s ? s.getAttribute('title') : null};
    }
  }
  return {followers: null};
}"""


async def _read(handles: list[str], sessionid: str, ds_user_id: str, pause_ms: int) -> dict[str, dict]:
    out: dict[str, dict] = {}
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(user_agent=UA, locale="en-US")
        await ctx.add_cookies([{"name": "sessionid", "value": urllib.parse.unquote(sessionid), "domain": ".instagram.com", "path": "/"},
                               {"name": "ds_user_id", "value": ds_user_id, "domain": ".instagram.com", "path": "/"}])
        page = await ctx.new_page()
        for h in handles:
            rec = {"followers": None, "followers_precision": "unresolved"}
            try:
                resp = await page.goto(f"https://www.instagram.com/{h}/", wait_until="domcontentloaded", timeout=30_000)
                if resp and resp.status == 404:
                    rec["followers_precision"] = "unresolved (profile not found)"
                else:
                    try:
                        await page.wait_for_selector("header span[title]", timeout=9_000)
                    except Exception:  # noqa: BLE001  (the read below says whether it rendered)
                        pass
                    n = re.sub(r"\D", "", (await page.evaluate(HEADER_JS)).get("followers") or "")
                    if n:
                        rec = {"followers": int(n), "followers_precision": "exact"}
            except Exception as e:  # noqa: BLE001
                rec["followers_precision"] = f"unresolved ({type(e).__name__})"
            out[h] = rec
            await page.wait_for_timeout(pause_ms)
        await browser.close()
    return out


def exact_followers(handles: list[str], sessionid: str, ds_user_id: str, pause_ms: int = 2500) -> dict[str, dict]:
    """{handle: {followers, followers_precision}}; 'exact' only when the page showed the full number."""
    return asyncio.run(_read(handles, sessionid, ds_user_id, pause_ms)) if handles else {}

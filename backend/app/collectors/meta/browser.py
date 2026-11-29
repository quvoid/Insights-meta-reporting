"""Meta Ad Library through a real headless browser: the fallback when the GraphQL replay is rate-limited.

Facebook rate-limits replayed GraphQL calls (error 1675004) far sooner than a browser that loads the
Library page and scrolls. Here the page itself makes the requests; every response is scanned for ad
nodes (the same node shape the GraphQL client gets, so parse.normalize works unchanged).
Logic from the InstagramAnalytics repo's core/meta_ad_library.py, which ran cleanly on 2026-11-16.
"""
from __future__ import annotations

import asyncio
import json
import re
from collections import Counter
from urllib.parse import quote

from playwright.async_api import async_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36")
BASE = "https://www.facebook.com/ads/library/"


def _walk(obj, out: dict, counts: list):
    if isinstance(obj, dict):
        if "ad_archive_id" in obj and isinstance(obj.get("snapshot"), dict):
            out[str(obj["ad_archive_id"])] = obj
        if isinstance(obj.get("search_results_connection"), dict):
            c = obj["search_results_connection"].get("count")
            if isinstance(c, int):
                counts.append(c)
        for v in obj.values():
            _walk(v, out, counts)
    elif isinstance(obj, list):
        for v in obj:
            _walk(v, out, counts)


def scan_text(text: str, out: dict, counts: list) -> None:
    """Ad nodes from a GraphQL body (one JSON object per line) or the page's server-rendered JSON."""
    if "ad_archive_id" not in text:
        return
    if text.lstrip().startswith(("{", "for (;;);")):
        for line in text.split("\n"):
            line = line.strip().removeprefix("for (;;);")
            if line.startswith("{"):
                try:
                    _walk(json.loads(line), out, counts)
                except json.JSONDecodeError:
                    pass
        return
    for m in re.finditer(r'<script type="application/json"[^>]*>(.*?)</script>', text, re.S):
        try:
            _walk(json.loads(m.group(1)), out, counts)
        except json.JSONDecodeError:
            pass


async def _open(url: str, scrolls: int, enough: int | None = None) -> tuple[dict, int | None]:
    nodes: dict = {}
    counts: list = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(user_agent=UA, locale="en-US", viewport={"width": 1400, "height": 1000},
                                        extra_http_headers={"Accept-Language": "en-US,en;q=0.9"})
        page = await ctx.new_page()
        pending: set = set()

        async def on_resp(resp):
            try:
                if "graphql" in resp.url or "text/html" in resp.headers.get("content-type", ""):
                    scan_text(await resp.text(), nodes, counts)
            except Exception:  # noqa: BLE001  (a response we can't read just adds nothing)
                pass

        page.on("response", lambda r: pending.add(asyncio.ensure_future(on_resp(r))))
        await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        await asyncio.sleep(5)
        stale, last = 0, -1
        for _ in range(scrolls):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(2.5)
            n = len(nodes)
            if (enough and n >= enough) or (counts and n >= counts[0]):
                break
            stale = stale + 1 if n == last else 0
            if stale >= 4:
                break
            last = n
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        await browser.close()
    return nodes, (counts[0] if counts else None)


async def page_ads(page_id: str, country: str, max_ads: int) -> list[dict]:
    """Every ad node (active and inactive) on one advertiser page, up to max_ads."""
    url = f"{BASE}?active_status=all&ad_type=all&country={country}&view_all_page_id={page_id}&search_type=page&media_type=all"
    nodes, _ = await _open(url, scrolls=max(10, max_ads // 10), enough=max_ads)
    return [n for n in nodes.values() if str(n.get("page_id")) == str(page_id)][:max_ads]


async def find_pages(query: str, country: str) -> list[dict]:
    """Keyword search; advertiser pages ordered by how many of the results they ran."""
    url = f"{BASE}?active_status=all&ad_type=all&country={country}&q={quote(query)}&search_type=keyword_unordered&media_type=all"
    nodes, _ = await _open(url, scrolls=3)
    c: Counter = Counter()
    names: dict = {}
    for n in nodes.values():
        bc = (n.get("snapshot") or {}).get("branded_content") or {}
        pid = bc.get("page_id") or n.get("page_id")   # a partnership ad belongs to the brand, not the creator
        if pid:
            c[str(pid)] += 1
            names[str(pid)] = bc.get("page_name") or n.get("page_name") or ""
    return [{"page_id": pid, "page_name": names[pid], "ads": cnt} for pid, cnt in c.most_common()]

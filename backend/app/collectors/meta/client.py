"""Meta Ad Library GraphQL client (copied from AdTrack's adlib_scrape and made standalone).

Flow: one headless page load gives logged-out cookies and the lsd/fb_dtsg tokens; then the
AdLibrarySearchPaginationQuery is replayed over httpx. The persisted-query doc_id rotates with
Facebook deploys, so `ensure_config()` re-discovers it when it is missing, old, or rejected.

Facebook rate-limits the Library per browser profile (error code 1675004). Each grab_session() is
a fresh anonymous context, and callers must keep the pauses between pages.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from playwright.async_api import async_playwright

CONFIG_PATH = Path(__file__).resolve().parents[3] / "data" / "adlib_graphql.json"
GRAPHQL_URL = "https://www.facebook.com/api/graphql/"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
MAX_CONFIG_AGE = timedelta(days=7)


class SessionExpired(RuntimeError):
    pass


class RateLimited(RuntimeError):
    pass


class QueryRejected(RuntimeError):
    """The doc_id no longer works; discovery must run again."""


@dataclass
class Session:
    cookies: dict = field(default_factory=dict)
    fb_dtsg: str = ""
    lsd: str = ""


def _find(html: str, *patterns: str) -> str:
    for pat in patterns:
        m = re.search(pat, html)
        if m:
            return m.group(1)
    return ""


async def grab_session(country: str = "IN") -> Session:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(user_agent=UA, locale="en-US")
        page = await ctx.new_page()
        await page.goto(f"https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country={country}",
                        wait_until="domcontentloaded", timeout=45_000)
        await page.wait_for_timeout(2500)
        html = await page.content()
        cookies = {c["name"]: c["value"] for c in await ctx.cookies()}
        await browser.close()
    return Session(cookies=cookies,
                   fb_dtsg=_find(html, r'"DTSGInitialData",\[\],\{"token":"([^"]+)"', r'name="fb_dtsg" value="([^"]+)"'),
                   lsd=_find(html, r'"LSD",\[\],\{"token":"([^"]+)"', r'"lsd":"([^"]+)"'))


async def discover(term: str = "jewellery", country: str = "IN") -> dict:
    """Drive the Library UI once and capture the search query's doc_id and variable shape."""
    cands: list[dict] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(user_agent=UA, locale="en-US")
        page = await ctx.new_page()

        def on_request(req):
            if req.method != "POST" or "/api/graphql/" not in req.url:
                return
            form = urllib.parse.parse_qs(req.post_data or "")
            variables = (form.get("variables") or [""])[0]
            fname = (form.get("fb_api_req_friendly_name") or [""])[0]
            if variables and ("queryString" in variables or "AdLibrary" in fname):
                cands.append({"doc_id": (form.get("doc_id") or [""])[0], "friendly_name": fname, "variables": variables})

        page.on("request", on_request)
        q = urllib.parse.quote(term)
        await page.goto("https://www.facebook.com/ads/library/?active_status=all&ad_type=all"
                        f"&country={country}&q={q}&search_type=keyword_unordered&media_type=all",
                        wait_until="domcontentloaded", timeout=45_000)
        await page.wait_for_timeout(4000)
        for _ in range(3):
            await page.mouse.wheel(0, 3000)
            await page.wait_for_timeout(1500)
        await browser.close()
    search = [c for c in cands if "Pagination" in c["friendly_name"]] or cands
    if not search:
        raise RuntimeError("Could not capture the Ad Library search query; the page may have changed")
    best = max(search, key=lambda c: len(c["variables"]))
    cfg = {"doc_id": best["doc_id"], "friendly_name": best["friendly_name"],
           "variables_sample": json.loads(best["variables"]), "captured_at": datetime.now(timezone.utc).isoformat()}
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2))
    return cfg


def load_config() -> dict | None:
    if not CONFIG_PATH.exists():
        return None
    return json.loads(CONFIG_PATH.read_text())


async def ensure_config(force: bool = False) -> dict:
    cfg = load_config()
    if cfg and not force:
        at = datetime.fromisoformat(cfg["captured_at"].replace("Z", "+00:00"))
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - at < MAX_CONFIG_AGE:
            return cfg
    try:
        return await discover()
    except Exception:
        if cfg and not force:
            return cfg          # keep using the old one; a rejection will force a retry later
        raise


def _variables(cfg: dict, *, country: str, query: str, page_id: str, cursor: str, first: int) -> dict:
    v = dict(cfg["variables_sample"])
    v.update({"activeStatus": "all", "adType": "ALL", "countries": [country], "queryString": query,
              "viewAllPageID": page_id or "0", "cursor": cursor or None, "first": first, "mediaType": "all",
              "searchType": "page" if page_id else "keyword_unordered", "collationToken": None})
    return v


async def fetch_page(client: httpx.AsyncClient, cfg: dict, sess: Session, *, country: str, query: str = "",
                     page_id: str = "", cursor: str = "", first: int = 30) -> dict:
    referer = f"https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country={country}"
    body = {"av": "0", "__a": "1", "fb_dtsg": sess.fb_dtsg, "lsd": sess.lsd,
            "fb_api_req_friendly_name": cfg.get("friendly_name", "AdLibrarySearchPaginationQuery"),
            "doc_id": cfg["doc_id"],
            "variables": json.dumps(_variables(cfg, country=country, query=query, page_id=page_id,
                                               cursor=cursor, first=first))}
    headers = {"user-agent": UA, "origin": "https://www.facebook.com", "referer": referer,
               "content-type": "application/x-www-form-urlencoded", "x-fb-lsd": sess.lsd, "accept": "*/*",
               "sec-fetch-site": "same-origin"}
    r = await client.post(GRAPHQL_URL, data=body, headers=headers, cookies=sess.cookies, timeout=45)
    if r.status_code in (400, 401, 403, 429):
        raise SessionExpired(f"HTTP {r.status_code}")
    text = r.text.removeprefix("for (;;);")
    try:
        data = json.loads(text.splitlines()[0] if "\n" in text else text)
    except json.JSONDecodeError as e:
        raise QueryRejected("Ad Library returned a non-JSON response") from e
    errs = data.get("errors") or []
    if any(str(e.get("code")) == "1675004" for e in errs):
        raise RateLimited("Facebook rate limit (1675004)")
    if errs and not data.get("data"):
        raise QueryRejected(errs[0].get("message", "query rejected"))
    return data

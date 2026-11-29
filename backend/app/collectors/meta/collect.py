"""Meta collector job: resolve the brand's Facebook page, walk its ads, store one observation per ad."""
from __future__ import annotations

import asyncio
import difflib
import random
import time
from collections import Counter

import httpx

from ...config import settings
from .. import RetryLater, save_observations
from . import parse
from .client import QueryRejected, RateLimited, SessionExpired, ensure_config, fetch_page, grab_session


def _relevance(name: str, query: str) -> float:
    n, q = name.strip().lower(), query.strip().lower()
    if not n or not q:
        return 0.0
    if n == q:
        return 3.0
    if n.startswith(q) or q.startswith(n):
        return 2.0 + difflib.SequenceMatcher(None, n, q).ratio()
    if q in n:
        return 1.0 + difflib.SequenceMatcher(None, n, q).ratio()
    return difflib.SequenceMatcher(None, n, q).ratio()


class Walker:
    """Holds one anonymous session and config; refreshes both when Facebook rejects them."""

    def __init__(self, country: str):
        self.country, self.cfg, self.sess, self.http = country, None, None, None

    async def __aenter__(self):
        self.cfg = await ensure_config()
        self.sess = await grab_session(self.country)
        self.http = httpx.AsyncClient()
        return self

    async def __aexit__(self, *a):
        await self.http.aclose()

    async def page(self, **kw) -> dict:
        for attempt in range(3):
            try:
                return await fetch_page(self.http, self.cfg, self.sess, country=self.country, **kw)
            except SessionExpired:
                self.sess = await grab_session(self.country)
            except QueryRejected:
                if attempt:
                    raise
                self.cfg = await ensure_config(force=True)
        raise SessionExpired("Facebook kept rejecting the session")


async def find_page(w: Walker, name: str, hint: str | None) -> dict | None:
    """Keyword search, grouped by advertiser page, ranked by how well the page name matches."""
    pages: Counter = Counter()
    names: dict[str, Counter] = {}
    cursor = ""
    for _ in range(2):
        resp = await w.page(query=name, cursor=cursor, first=30)
        ads = list(parse.iter_ads(resp))
        for ad in ads:
            pid = str(ad.get("page_id") or "")
            if pid:
                pages[pid] += 1
                names.setdefault(pid, Counter()).update(parse.name_candidates(ad))
        cursor, has_next = parse.page_info(resp)
        if not ads or not has_next:
            break
        await asyncio.sleep(random.uniform(1.5, 3.0))
    if not pages:
        return None

    def score(pid):
        pname = names[pid].most_common(1)[0][0]
        s = max(_relevance(pname, name), _relevance(pname, hint or ""))
        return (s, pages[pid])

    best = max(pages, key=score)
    if score(best)[0] < 1.0:          # nothing that really looks like this brand
        return None
    return {"page_id": best, "page_name": names[best].most_common(1)[0][0]}


async def _collect(c, brand: dict, country: str) -> dict:
    async with Walker(country) as w:
        page_id, page_name = brand.get("fb_page_id"), brand.get("fb_page_name")
        if not page_id:
            found = await find_page(w, brand["name"], brand.get("facebook_page"))
            if not found:
                return {"page": None, "ads": 0, "note": "No Facebook advertiser page matched this brand name"}
            page_id, page_name = found["page_id"], found["page_name"]
            c.execute("UPDATE brands SET fb_page_id = %s, fb_page_name = %s WHERE id = %s", (page_id, page_name, brand["id"]))

        seen, cursor, stored = set(), "", 0
        while len(seen) < settings.meta_max_ads:
            resp = await w.page(page_id=page_id, cursor=cursor, first=30)
            ads = list(parse.iter_ads(resp))
            for ad in ads:
                if str(ad.get("page_id")) != str(page_id):
                    continue
                rec = parse.normalize(ad)
                if rec["ad_archive_id"] in seen:
                    continue
                seen.add(rec["ad_archive_id"])
                iwi = ad.get("impressions_with_index") or {}
                rec["impressions_index"] = iwi.get("impressions_index")
                rec["impressions_text"] = iwi.get("impressions_text")
                rec["language"] = None
                stored += save_observations(c, brand["id"], "meta", [(rec["ad_archive_id"], rec)])
            cursor, has_next = parse.page_info(resp)
            if not ads or not has_next or not cursor:
                break
            await asyncio.sleep(random.uniform(1.5, 4.0))
    return {"page": page_name, "page_id": page_id, "ads": stored}


async def _collect_browser(c, brand: dict, country: str) -> dict:
    """The same collection through a real headless browser (Facebook blocks replayed queries much sooner)."""
    from . import browser
    page_id, page_name = brand.get("fb_page_id"), brand.get("fb_page_name")
    if not page_id:
        found = await browser.find_pages(brand["name"], country)
        hint = brand.get("facebook_page") or ""
        ranked = sorted(found, key=lambda p: (max(_relevance(p["page_name"], brand["name"]), _relevance(p["page_name"], hint)), p["ads"]),
                        reverse=True)
        best = ranked[0] if ranked else None
        if not best or max(_relevance(best["page_name"], brand["name"]), _relevance(best["page_name"], hint)) < 1.0:
            return {"page": None, "ads": 0, "note": "No Facebook advertiser page matched this brand name", "via": "browser"}
        page_id, page_name = best["page_id"], best["page_name"]
        c.execute("UPDATE brands SET fb_page_id = %s, fb_page_name = %s WHERE id = %s", (page_id, page_name, brand["id"]))
    stored = 0
    for ad in await browser.page_ads(page_id, country, settings.meta_max_ads):
        rec = parse.normalize(ad)
        iwi = ad.get("impressions_with_index") or {}
        rec |= {"impressions_index": iwi.get("impressions_index"), "impressions_text": iwi.get("impressions_text"), "language": None}
        stored += save_observations(c, brand["id"], "meta", [(rec["ad_archive_id"], rec)])
    return {"page": page_name, "page_id": page_id, "ads": stored, "via": "browser"}


def collect_meta(c, job) -> dict:
    brand = c.execute("SELECT * FROM brands WHERE id = %s", (job["brand_id"],)).fetchone()
    ws = c.execute("SELECT countries FROM workspaces WHERE id = %s", (job["workspace_id"],)).fetchone()
    country = (ws["countries"] or ["IN"])[0]
    try:
        return asyncio.run(_collect(c, brand, country))
    except RateLimited as e:
        # Replayed queries are blocked; a browser loading the Library page usually still gets through.
        brand = c.execute("SELECT * FROM brands WHERE id = %s", (job["brand_id"],)).fetchone()
        res, last = None, None
        for attempt in range(2):          # a headless browser occasionally crashes mid-load; one retry
            try:
                res = asyncio.run(_collect_browser(c, brand, country))
                break
            except Exception as be:  # noqa: BLE001
                last = be
                time.sleep(20)
        if res is None:
            raise RetryLater(3 * 3600, f"{e}; browser fallback failed too ({type(last).__name__}: {str(last)[:120]})") from last
        if res.get("ads") or res.get("note"):
            return res | {"note_rate_limit": str(e)}
        raise RetryLater(3 * 3600, f"{e}; the browser saw no ads either") from e

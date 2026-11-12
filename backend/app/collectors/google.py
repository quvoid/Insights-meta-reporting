"""Google Ads Transparency collector (request shape and parser copied from AdTrack's google pipeline).

Lists every creative served for the brand's website domain (searching by domain catches ads run
under agency accounts), then, for video creatives, reads the YouTube video behind the embed:
lifetime views, title and the script it is written in. Views are mostly paid and show relative
weight only; nothing here is spend.
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlparse

import logging

import httpx

from . import RetryLater, save_observations

log = logging.getLogger(__name__)
BASE = "https://adstransparency.google.com"
HEADERS = {"content-type": "application/x-www-form-urlencoded",
           "user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
           "origin": BASE, "referer": f"{BASE}/"}
FORMAT = {1: "image", 2: "text", 3: "video"}
IMG_SRC = re.compile(r'src="([^"]+)"')
YT_ID = re.compile(r'(?:youtube\.com/(?:embed/|watch\?v=)|ytimg\.com/vi/|video_?id["\':= ]+)["\']?([\w-]{11})')
MAX_CREATIVES = 3000
MAX_VIDEOS = 200

# Unicode blocks -> language label. Devanagari covers Hindi and Marathi; we say "Hindi/Marathi".
SCRIPTS = [((0x0B80, 0x0BFF), "Tamil"), ((0x0C00, 0x0C7F), "Telugu"), ((0x0C80, 0x0CFF), "Kannada"),
           ((0x0D00, 0x0D7F), "Malayalam"), ((0x0900, 0x097F), "Hindi/Marathi"), ((0x0980, 0x09FF), "Bengali"),
           ((0x0A80, 0x0AFF), "Gujarati"), ((0x0A00, 0x0A7F), "Punjabi")]


def script_language(text: str | None) -> str | None:
    """Language by script. Latin-only text returns None (could be English or transliterated)."""
    if not text:
        return None
    counts: dict[str, int] = {}
    for ch in text:
        o = ord(ch)
        for (lo, hi), name in SCRIPTS:
            if lo <= o <= hi:
                counts[name] = counts.get(name, 0) + 1
    return max(counts, key=counts.get) if counts else None


def _date(node):
    return datetime.fromtimestamp(int(node["1"]), tz=timezone.utc).date().isoformat() if node and "1" in node else None


def parse_creative(rec: dict) -> dict:
    preview = rec.get("3", {})
    adv, cr = rec["1"], rec["2"]
    return {"creative_id": cr, "format": FORMAT.get(rec.get("4"), "unknown"), "advertiser_id": adv,
            "advertiser_name": rec.get("12", ""), "first_shown": _date(rec.get("6")), "last_shown": _date(rec.get("7")),
            "preview_url": f"{BASE}/advertiser/{adv}/creative/{cr}",
            "media_urls": IMG_SRC.findall(preview.get("3", {}).get("2") or ""), "embed_url": preview.get("1", {}).get("4")}


def list_creatives(domain: str) -> list[dict]:
    payload = {"2": 100, "3": {"12": {"1": domain, "2": True}}, "7": {"1": 1, "2": 0, "3": 2840}}
    out: dict[str, dict] = {}
    with httpx.Client(headers=HEADERS, timeout=30) as c:
        while len(out) < MAX_CREATIVES:
            r = c.post(f"{BASE}/anji/_/rpc/SearchService/SearchCreatives?authuser=",
                       content="f.req=" + urllib.parse.quote(json.dumps(payload, separators=(",", ":"))))
            if r.status_code == 429 or r.status_code >= 500:
                raise RetryLater(1800, f"Google Ads Transparency throttled the listing (HTTP {r.status_code})")
            r.raise_for_status()
            d = r.json()
            for rec in d.get("1", []):
                x = parse_creative(rec)
                out[x["creative_id"]] = x
            if not d.get("2") or not d.get("1"):
                break
            payload["4"] = d["2"]
            time.sleep(1.5)
    return list(out.values())


def _decode(s: str) -> str:
    s = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)
    return html.unescape(re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s))


def _yt_ids(client: httpx.Client, embed: str) -> list[str]:
    try:
        return sorted(set(YT_ID.findall(_decode(client.get(embed).text))))
    except httpx.HTTPError as e:
        log.info("embed fetch failed (%s): %s", type(e).__name__, embed[:80])
        return []


def _yt_meta(client: httpx.Client, vid: str) -> dict:
    try:
        s = client.get(f"https://www.youtube.com/watch?v={vid}").text
    except httpx.HTTPError as e:
        log.info("YouTube page fetch failed for %s: %s", vid, type(e).__name__)
        return {"id": vid}

    def g(p):
        m = re.search(p, s)
        return json.loads('"' + m.group(1) + '"') if m else None
    title = html.unescape(g(r'"title":\{"runs":\[\{"text":"(.*?)"\}') or g(r'<meta name="title" content="(.*?)"') or "")
    desc = g(r'"shortDescription":"(.*?)","') or ""
    return {"id": vid, "title": title, "views": int(g(r'"viewCount":"(\d+)"') or 0) or None,
            "length_s": int(g(r'"lengthSeconds":"(\d+)"') or 0) or None, "published": g(r'"publishDate":"(.*?)"'),
            "channel": g(r'"ownerChannelName":"(.*?)"'), "language": script_language(title + " " + desc)}


def collect_google(c, job) -> dict:
    brand = c.execute("SELECT * FROM brands WHERE id = %s", (job["brand_id"],)).fetchone()
    if not brand["website"]:
        return {"creatives": 0, "note": "No website, so there is no domain to search"}
    domain = urlparse(brand["website"]).netloc.removeprefix("www.")
    rows = list_creatives(domain)

    ua = {"user-agent": HEADERS["user-agent"], "accept-language": "en-IN,en"}
    with httpx.Client(headers=ua, timeout=25, follow_redirects=True) as h, ThreadPoolExecutor(8) as ex:
        vids = [r for r in rows if r["format"] == "video" and r["embed_url"]][:MAX_VIDEOS]
        for r, ids in zip(vids, ex.map(lambda r: _yt_ids(h, r["embed_url"]), vids)):
            r["youtube_ids"] = ids
        all_ids = sorted({i for r in vids for i in r.get("youtube_ids", [])})
        meta = dict(zip(all_ids, ex.map(lambda v: _yt_meta(h, v), all_ids)))
    for r in rows:
        r["youtube"] = [meta[i] for i in r.get("youtube_ids", []) if i in meta]
        r["language"] = next((y["language"] for y in r["youtube"] if y.get("language")), None)
    save_observations(c, brand["id"], "google", [(r["creative_id"], r) for r in rows])
    return {"domain": domain, "creatives": len(rows), "videos": len(all_ids),
            "advertisers": len({r["advertiser_name"] for r in rows})}

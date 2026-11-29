"""YouTube channel collector: the brand's own videos and Shorts, each against the channel's typical views.

Channel: brands.youtube (URL or @handle), else the channel found on the homepage, else the channel behind
most of the brand's Google video ads. Listing uses yt-dlp's flat playlist (no downloads).

"Far above usual" = at least FAR times the median views of the same tab (videos or Shorts), with 10+ items
to judge from. It is a reach signal: YouTube publishes no spend, so a video far above the channel's usual
was very likely promoted, but that stays an inference. There is no absolute cap, so a big channel's
weak video is never called boosted (the bug in the older script, which capped the bar at 100K views).
"""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
from collections import Counter
from datetime import date, datetime, timezone

import httpx

from ..config import settings
from . import RetryLater, save_observations
from .google import script_language

FAR = 3.0
MIN_ITEMS = 10


def channel_url(v: str | None) -> str | None:
    v = (v or "").strip().rstrip("/")
    if not v:
        return None
    if v.startswith("@"):
        return f"https://www.youtube.com/{v}"
    if "youtube.com" in v or "youtu.be" in v:
        v = v if v.startswith("http") else "https://" + v
        for tail in ("/videos", "/shorts", "/featured", "/streams"):
            v = v.removesuffix(tail)
        return v
    return f"https://www.youtube.com/@{v}"


UA = {"user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
      "accept-language": "en-IN,en"}


def _int(text: str | None) -> int | None:
    digits = re.sub(r"\D", "", text or "")
    return int(digits) if digits else None


def about(url: str) -> dict:
    """Total channel views, number of videos and the join date, from the channel's About page (as YouTube shows them)."""
    try:
        s = httpx.get(f"{url}/about", headers=UA, follow_redirects=True, timeout=30).text
    except httpx.HTTPError:
        return {}
    pick = lambda rx: (m.group(1) if (m := re.search(rx, s)) else None)  # noqa: E731
    joined = pick(r'"joinedDateText":\{"content":"Joined ([^"]+)"')
    try:
        joined = datetime.strptime(joined, "%d %b %Y").date().isoformat() if joined else None
    except ValueError:
        pass
    return {"total_views": _int(pick(r'"viewCountText":\{"simpleText":"([^"]+)"\}') or pick(r'"viewCountText":"([^"]+)"')),
            "videos_on_channel": _int(pick(r'"videoCountText":"([^"]+)"') or pick(r'"videoCountText":\{"content":"([^"]+)"')),
            "subscribers_shown": pick(r'"subscriberCountText":"([^"]+)"'), "joined": joined}


def list_tab(url: str, tab: str, limit: int, info: dict | None = None) -> list[dict]:
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "--flat-playlist", "-J", "--no-warnings", "--playlist-end", str(limit),
                        f"{url}/{tab}"], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        err = (r.stderr or "").strip().splitlines()[-1:] or [""]
        if "429" in err[0] or "rate" in err[0].lower():
            raise RetryLater(1800, f"YouTube throttled the {tab} listing")
        if "does not have a" in err[0] or "This channel has no" in err[0]:
            return []
        raise RuntimeError(f"yt-dlp could not list {tab}: {err[0][:160]}")
    d = json.loads(r.stdout or "{}")
    if info is not None:
        info.update({k: d.get(k) for k in ("channel", "channel_id", "channel_follower_count") if d.get(k) is not None})
    return [e for e in d.get("entries") or [] if e and e.get("id")]


def judge(items: list[dict]) -> None:
    views = [x["views"] for x in items if x.get("views")]
    typical = statistics.median(views) if len(views) >= MIN_ITEMS else None
    for x in items:
        x["typical"] = round(typical) if typical else None
        x["times_typical"] = round(x["views"] / typical, 1) if typical and x.get("views") else None
        x["far_above_usual"] = bool(x["times_typical"] and x["times_typical"] >= FAR)


def find_channel(c, brand) -> str | None:
    if brand.get("youtube"):
        return channel_url(brand["youtube"])
    d = brand.get("detected") or {}
    if d.get("youtube"):
        return channel_url(d["youtube"])
    rows = c.execute("SELECT data->'youtube' AS y FROM observations WHERE brand_id = %s AND source = 'google' "
                     "AND jsonb_array_length(COALESCE(data->'youtube', '[]'::jsonb)) > 0", (brand["id"],)).fetchall()
    seen = Counter(v.get("channel_url") for r in rows for v in r["y"] or [] if v.get("channel_url"))
    return channel_url(seen.most_common(1)[0][0]) if seen else None


def collect_youtube(c, job) -> dict:
    brand = c.execute("SELECT * FROM brands WHERE id = %s", (job["brand_id"],)).fetchone()
    url = find_channel(c, brand)
    if not url:
        return {"videos": 0, "note": "No YouTube channel: add it to the brand, or it is found from the website or Google video ads"}
    out, info = [], {}
    for tab in ("videos", "shorts"):
        items = []
        for e in list_tab(url, tab, settings.yt_max_videos, info):
            ts = e.get("timestamp") or e.get("release_timestamp")
            items.append({"id": e["id"], "title": e.get("title") or "", "tab": tab, "views": e.get("view_count"),
                          "secs": e.get("duration"), "url": f"https://www.youtube.com/{'shorts/' if tab == 'shorts' else 'watch?v='}{e['id']}",
                          "date": datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat() if ts else None,
                          "title_language": script_language(e.get("title") or ""), "channel_url": url})
        judge(items)
        out += items
    save_observations(c, brand["id"], "youtube", [(x["id"], x) for x in out])
    stats = {"url": url, "name": info.get("channel"), "subscribers": info.get("channel_follower_count"), **about(url),
             "read_on": date.today().isoformat()}
    c.execute("UPDATE brands SET detected = detected || %s WHERE id = %s",
              (json.dumps({"yt_channel": stats} | ({} if brand.get("youtube") else {"youtube": url})), brand["id"]))
    return {"channel": url, "subscribers": stats["subscribers"], "total_views": stats.get("total_views"),
            "videos": sum(x["tab"] == "videos" for x in out), "shorts": sum(x["tab"] == "shorts" for x in out),
            "far_above_usual": sum(x["far_above_usual"] for x in out)}

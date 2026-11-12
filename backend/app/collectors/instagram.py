"""Instagram creator collector (logic from the dashboard's lookup workers: brand_feed.py, creator.py).

1. Brand feed: collab posts on the brand's own grid in the window (posted by a creator, or the
   brand's post with a co-author / paid-partnership tag).
2. Each creator: followers, ER = (median likes + median comments) / followers over the last 12
   non-pinned posts, and an organic baseline (last 10 non-collab posts: median views, like rate).
3. Each collab post is classed Boosted (views >= 3x baseline and like rate <= 0.5x baseline),
   Viral organic (views >= 3x, like rate holding) or Organic. This is an inference. "Confirmed"
   comes later, in the brief, when the creator also appears in this brand's Meta partnership ads.

Needs a logged-in Instagram session (mobile API). Configure ONE of:
  RB_IG_SESSIONID + RB_IG_DS_USER_ID     the session cookie values, kept only in the env file
  RB_IG_LEGACY_DIR                       a partnership_ads_Insta checkout; its saved session is loaded
Without either, the job is skipped as "not connected".
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import random
import statistics
import sys
import time
import urllib.parse
import uuid

import httpx

from ..config import settings
from . import NotConnected, RetryLater, save_observations

med = lambda v: statistics.median(v) if v else None  # noqa: E731


class MobileClient:
    UA = "Instagram 361.0.0.46.88 Android (34/14; 480dpi; 1080x2340; samsung; SM-S918B; dm3q; qcom; en_IN; 674675155)"

    def __init__(self, sessionid: str, ds_user_id: str):
        token = "Bearer IGT:2:" + base64.b64encode(json.dumps(
            {"ds_user_id": ds_user_id, "sessionid": urllib.parse.unquote(sessionid)}).encode()).decode()
        self.http = httpx.Client(timeout=25, headers={
            "User-Agent": self.UA, "x-ig-app-id": "567067343352427", "Authorization": token,
            "X-IG-Device-ID": str(uuid.uuid4()), "X-IG-Android-ID": "android-" + uuid.uuid4().hex[:16],
            "X-IG-Capabilities": "3brTv10=", "X-IG-Connection-Type": "WIFI", "X-IG-App-Locale": "en_IN",
            "X-IG-Device-Locale": "en_IN", "Accept-Language": "en-IN"})

    def get(self, path, **params):
        r = self.http.get(f"https://i.instagram.com/api/v1/{path.lstrip('/')}", params=params or None)
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, None

    def user_by_name(self, u):
        return self.get(f"users/{u}/usernameinfo/")

    def user_feed(self, pk, count=12, max_id=None):
        return self.get(f"feed/user/{pk}/", count=count, **({"max_id": max_id} if max_id else {}))


def client():
    if settings.ig_sessionid and settings.ig_ds_user_id:
        return MobileClient(settings.ig_sessionid, settings.ig_ds_user_id)
    if settings.ig_legacy_dir:
        d = os.path.expanduser(settings.ig_legacy_dir)
        here = os.getcwd()
        try:
            os.chdir(d)                     # that project reads its .env from the working directory
            sys.path.insert(0, d)
            from core.session import load_cookies  # type: ignore  (stdlib-only)
            ck = load_cookies()
        finally:
            os.chdir(here)
        if ck.get("sessionid") and ck.get("ds_user_id"):
            return MobileClient(ck["sessionid"], ck["ds_user_id"])
    raise NotConnected("Instagram needs a logged-in session on this server (see app/collectors/instagram.py)")


def throttled(s, j):
    return s in (429, 403) or (j or {}).get("message") in ("feedback_required", "Please wait a few minutes before you try again.")


def brand_collabs(m, handle: str, since: str) -> tuple[dict, list[dict]]:
    s, j = m.user_by_name(handle)
    if throttled(s, j):
        raise RetryLater(1800, "Instagram is throttling this session")
    if s != 200 or not j or "user" not in j:
        return {"error": f"profile lookup failed (HTTP {s})"}, []
    u = j["user"]
    prof = {"pk": str(u["pk"]), "name": u.get("full_name"), "followers": u.get("follower_count")}
    posts, max_id, pages, older = [], None, 0, 0
    while pages < 40:
        time.sleep(2 + random.random() * 1.5)
        s, f = m.user_feed(prof["pk"], count=33, max_id=max_id)
        if throttled(s, f):
            break
        if s != 200:
            break
        pages += 1
        for it in (f or {}).get("items") or []:
            d = dt.datetime.fromtimestamp(it.get("taken_at") or 0, dt.timezone.utc).strftime("%Y-%m-%d")
            if d < since:
                older += 0 if it.get("timeline_pinned_user_ids") else 1
                continue
            owner = ((it.get("user") or {}).get("username") or "").lower()
            co = [(c.get("username") or "").lower() for c in it.get("coauthor_producers") or []]
            sp = [((t.get("sponsor") or {}).get("username") or "").lower() for t in it.get("sponsor_tags") or []]
            creator = owner if owner and owner != handle else next((x for x in co + sp if x and x != handle), None)
            if not creator:
                continue
            code = it.get("code") or ""
            posts.append({"post_id": str(it.get("pk") or code), "creator": creator, "date": d, "code": code,
                          "url": f"https://www.instagram.com/{'reel' if it.get('product_type') == 'clips' else 'p'}/{code}/" if code else None,
                          "paid_toggle": bool(it.get("is_paid_partnership")),
                          "views": it.get("play_count") or it.get("ig_play_count") or it.get("view_count"),
                          "likes": it.get("like_count"), "comments": it.get("comment_count"),
                          "caption": ((it.get("caption") or {}).get("text") or "")[:300]})
        if older >= 6 or not (f or {}).get("more_available") or not (f or {}).get("next_max_id"):
            break
        max_id = f["next_max_id"]
    return prof, posts


def creator_profile(m, h: str) -> dict:
    s, j = m.user_by_name(h)
    if throttled(s, j):
        return {"status": "throttled"}
    if s != 200 or not j or "user" not in j:
        return {"status": f"http_{s}"}
    u = j["user"]
    rec = {"status": "ok", "handle": h, "name": u.get("full_name") or "", "followers": u.get("follower_count"),
           "verified": bool(u.get("is_verified")), "private": bool(u.get("is_private")), "category": u.get("category") or "",
           "pic": (u.get("hd_profile_pic_url_info") or {}).get("url") or u.get("profile_pic_url")}
    if rec["private"]:
        return rec
    time.sleep(1.5 + random.random())
    s, f = m.user_feed(str(u["pk"]), count=12)
    items = ((f or {}).get("items") or []) if s == 200 else []
    posts = [{"likes": it.get("like_count") or 0, "comments": it.get("comment_count") or 0,
              "views": it.get("play_count") or it.get("ig_play_count") or 0, "taken_at": it.get("taken_at"),
              "pinned": bool(it.get("timeline_pinned_user_ids")), "code": it.get("code") or "",
              "collab": bool(it.get("is_paid_partnership") or it.get("sponsor_tags") or it.get("coauthor_producers"))}
             for it in items]
    recent = [p for p in posts if not p["pinned"]] or posts
    fol = rec["followers"] or 0
    if recent and fol:
        ml, mc = med([p["likes"] for p in recent]), med([p["comments"] for p in recent])
        rec.update(er_pct=round((ml + mc) / fol * 100, 2), median_likes=int(ml), median_comments=int(mc))
    base = [p for p in recent if not p["collab"]][:10]
    bv = [p["views"] for p in base if p["views"]]
    rates = [p["likes"] / p["views"] for p in base if p["views"]]
    rec.update(baseline_posts=len(base), baseline_median_views=int(med(bv)) if bv else None,
               baseline_like_rate=round(med(rates), 4) if rates else None,
               er_posts=[{"code": p["code"], "likes": p["likes"], "comments": p["comments"]} for p in recent])
    return rec


def boost_class(post: dict, prof: dict) -> str:
    v, l = post.get("views") or 0, post.get("likes") or 0
    bv, br = prof.get("baseline_median_views"), prof.get("baseline_like_rate")
    if not v or not bv or br is None:
        return "Unknown"
    if v >= 3 * bv and (l / v) <= 0.5 * br:
        return "Likely boosted"
    if v >= 3 * bv:
        return "Viral organic"
    return "Organic"


def tier(f: int | None) -> str | None:
    if not f:
        return None
    return "Mega" if f >= 1_000_000 else "Macro" if f >= 100_000 else "Mid" if f >= 50_000 else "Micro" if f >= 10_000 else "Nano"


def collect_instagram(c, job) -> dict:
    brand = c.execute("SELECT * FROM brands WHERE id = %s", (job["brand_id"],)).fetchone()
    if not brand["instagram"]:
        return {"posts": 0, "note": "No Instagram handle for this brand"}
    m = client()
    since = (dt.date.today() - dt.timedelta(days=settings.ig_days)).isoformat()
    prof, posts = brand_collabs(m, brand["instagram"].lower(), since)
    if "error" in prof:
        return {"posts": 0, "note": prof["error"]}
    creators: dict[str, dict] = {}
    for h in list(dict.fromkeys(p["creator"] for p in posts))[: settings.ig_max_creators]:
        for attempt in range(2):
            r = creator_profile(m, h)
            if r["status"] != "throttled":
                break
            time.sleep(120 * (attempt + 1))
        creators[h] = r
        time.sleep(3 + random.random())
    for p in posts:
        cp = creators.get(p["creator"]) or {}
        p["creator_profile"] = cp
        p["tier"] = tier(cp.get("followers"))
        p["boost"] = boost_class(p, cp)
    save_observations(c, brand["id"], "instagram", [(p["post_id"], p) for p in posts])
    c.execute("UPDATE brands SET detected = detected || %s WHERE id = %s",
              (json.dumps({"ig_followers": prof.get("followers")}), brand["id"]))
    return {"posts": len(posts), "creators": len(creators), "followers": prof.get("followers")}

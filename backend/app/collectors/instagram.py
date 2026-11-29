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
import logging
import datetime as dt
import json
import os
import random
import re
import statistics
import sys
import time
import urllib.parse
import uuid

import httpx

from ..config import settings
from . import NotConnected, RetryLater, ig_browser, save_observations

log = logging.getLogger(__name__)

REUSE_DAYS = 14
COLLAB_TYPES = ("Paid partnership label", "Collab / co-author")
med = lambda v: statistics.median(v) if v else None  # noqa: E731


class MobileClient:
    UA = "Instagram 361.0.0.46.88 Android (34/14; 480dpi; 1080x2340; samsung; SM-S918B; dm3q; qcom; en_IN; 674675155)"

    def __init__(self, sessionid: str, ds_user_id: str):
        self.sessionid, self.ds_user_id = sessionid, ds_user_id   # also used to read exact counts off profile pages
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


def _post(it: dict, creator: str, d: str) -> dict:
    code = it.get("code") or ""
    hidden = bool(it.get("like_and_view_counts_disabled"))
    return {"post_id": str(it.get("pk") or code), "creator": creator, "date": d, "code": code,
            "url": f"https://www.instagram.com/{'reel' if it.get('product_type') == 'clips' else 'p'}/{code}/" if code else None,
            "paid_toggle": bool(it.get("is_paid_partnership")),
            "views": it.get("play_count") or it.get("ig_play_count") or it.get("view_count"),
            "likes": None if hidden else it.get("like_count"), "likes_hidden": hidden, "comments": it.get("comment_count"),
            "caption": ((it.get("caption") or {}).get("text") or "")[:300],
            "video_url": ((it.get("video_versions") or [{}])[0]).get("url"), "secs": it.get("video_duration")}


def brand_root(handle: str) -> str:
    """The brand's name inside its handle ("thangamayiljewellery" -> "thangamayil"), for sister-page and caption checks."""
    r = re.sub(r"(goldanddiamonds|jewellery|jewellers|jewels|official|india|app|in)+$", "", handle.split(".")[0].split("_")[0].lower())
    return r if len(r) >= 5 else handle.lower()


def same_brand(h: str, handle: str) -> bool:
    """The brand's own branch or sister page (shares its name), which is not a creator."""
    return h != handle and brand_root(handle) in h.lower().replace("_", "").replace(".", "")


def brand_tagged(m, pk: str, handle: str, since: str, known: set[str]) -> list[dict]:
    """Posts by other accounts that tag the brand (its Tagged tab), newest first, back to `since`.

    Typed as in the brand collab scan skill: Paid partnership label / Collab / co-author / Caption mentions brand /
    Tag only (no mention). Only the first two are collabs; the rest (mostly customers and fans) are kept and listed.
    Posts already found on the brand's own feed are not counted twice."""
    out, max_id, older = [], None, 0
    kw = re.compile(re.escape(brand_root(handle)), re.I)
    for _ in range(15):
        time.sleep(2 + random.random() * 1.5)
        try:
            s, f = m.get(f"usertags/{pk}/feed/", count=24, **({"max_id": max_id} if max_id else {}))
        except httpx.HTTPError:            # keep what the earlier pages gave
            break
        if throttled(s, f) or s != 200:
            break
        for it in (f or {}).get("items") or []:
            d = dt.datetime.fromtimestamp(it.get("taken_at") or 0, dt.timezone.utc).strftime("%Y-%m-%d")
            if d < since:
                older += 1
                continue
            owner = ((it.get("user") or {}).get("username") or "").lower()
            if not owner or owner == handle or (it.get("code") or "") in known:
                continue
            cap = ((it.get("caption") or {}).get("text") or "")
            co = [(c.get("username") or "").lower() for c in it.get("coauthor_producers") or []]
            typ = ("Paid partnership label" if it.get("is_paid_partnership") else "Collab / co-author" if handle in co
                   else "Caption mentions brand" if ("@" + handle in cap.lower() or kw.search(cap)) else "Tag only (no mention)")
            out.append(_post(it, owner, d) | {"found_on": "tagged tab", "tag_type": typ})
        if older >= 6 or not (f or {}).get("more_available") or not (f or {}).get("next_max_id"):
            break
        max_id = f["next_max_id"]
    return out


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
            posts.append(_post(it, creator, d) | {"found_on": "brand feed",
                                                   "tag_type": "Paid partnership label" if it.get("is_paid_partnership") else "Collab / co-author"})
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
    rec = {"status": "ok", "handle": h, "name": u.get("full_name") or "", "followers": u.get("follower_count"), "followers_precision": "exact",
           "verified": bool(u.get("is_verified")), "private": bool(u.get("is_private")), "category": u.get("category") or "",
           "pic": (u.get("hd_profile_pic_url_info") or {}).get("url") or u.get("profile_pic_url")}
    if rec["private"]:
        return rec
    time.sleep(1.5 + random.random())
    s, f = m.user_feed(str(u["pk"]), count=24)
    items = ((f or {}).get("items") or []) if s == 200 else []
    posts = [{"likes": it.get("like_count") or 0, "comments": it.get("comment_count") or 0,
              "hidden": bool(it.get("like_and_view_counts_disabled")),
              "views": it.get("play_count") or it.get("ig_play_count") or 0, "taken_at": it.get("taken_at"),
              "pinned": bool(it.get("timeline_pinned_user_ids")), "code": it.get("code") or "",
              "collab": bool(it.get("is_paid_partnership") or it.get("sponsor_tags") or it.get("coauthor_producers"))}
             for it in items]
    recent = [p for p in posts if not p["pinned"]][:12] or posts[:12]
    fol = rec["followers"] or 0
    if recent and fol:
        ml, mc = med([p["likes"] for p in recent]), med([p["comments"] for p in recent])
        rec.update(er_pct=round((ml + mc) / fol * 100, 2), median_likes=int(ml), median_comments=int(mc))
    # The creator's normal, as in the boost benchmark skill: their last 10 reels (posts with views), pinned skipped.
    base = sorted([p for p in posts if not p["pinned"] and p["views"]], key=lambda p: -(p["taken_at"] or 0))[:10]
    bv = [p["views"] for p in base]
    rates = [p["likes"] / p["views"] for p in base if not p["hidden"]]
    cpm = [1000 * p["comments"] / p["views"] for p in base]
    rec.update(baseline_posts=len(base), baseline_median_views=int(med(bv)) if bv else None,
               baseline_like_rate=round(med(rates), 4) if rates else None,
               baseline_comments_per_1000=round(med(cpm), 3) if cpm else None,
               er_posts=[{"code": p["code"], "likes": p["likes"], "comments": p["comments"]} for p in recent])
    return rec


def boost_class(post: dict, prof: dict) -> str:
    """The boost benchmark skill's verdict for one collab post against the creator's last 10 reels.

    Likely boosted: views >= 3x their normal and like rate <= 0.6x normal.
    Possibly boosted: views >= 2x and like rate <= 0.75x, or 1M+ views at under 0.6% likes.
    Organic outperformance: views >= 2x with the usual like rate held (>= 0.9x).
    Hidden likes: judged on comments per 1,000 views instead (never on a placeholder like count).
    An inference from public numbers: Instagram publishes no spend."""
    v = post.get("views") or 0
    bv = prof.get("baseline_median_views")
    if not v or not bv:
        return "Unknown"
    x = v / bv
    hidden = post.get("likes_hidden") or post.get("likes") is None
    if hidden:
        rate, normal = 1000 * (post.get("comments") or 0) / v, prof.get("baseline_comments_per_1000")
    else:
        rate, normal = (post.get("likes") or 0) / v, prof.get("baseline_like_rate")
    r = rate / normal if normal else None
    if r is None:
        return "Unknown"
    if x >= 3 and r <= 0.6:
        return "Likely boosted"
    if (x >= 2 and r <= 0.75) or (not hidden and v >= 1_000_000 and rate < 0.006):
        return "Possibly boosted"
    if x >= 2 and r >= 0.9:
        return "Organic outperformance"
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
    handle = brand["instagram"].lower()
    prof, posts = brand_collabs(m, handle, since)
    if "error" in prof:
        return {"posts": 0, "note": prof["error"]}
    if settings.ig_tagged:
        posts += brand_tagged(m, prof["pk"], handle, since, {p.get("code") for p in posts})
    for p in posts:   # the brand's own branch / sister pages are flagged, never counted as creators
        p["account_type"] = "Same brand (branch / sister page)" if same_brand(p["creator"], handle) else "Creator"
    # A collab, as in the brand collab scan skill: a paid partnership label or a co-author credit. Caption mentions and
    # tag-only posts (mostly customers and fans) are kept and listed, but not analysed as creator collabs.
    collab = lambda p: p["account_type"] == "Creator" and p.get("tag_type", "Collab / co-author") in COLLAB_TYPES  # noqa: E731
    # Biggest creators first (by their best post's views), so a cap or a block never drops the ones that matter.
    best: dict[str, int] = {}
    for p in posts:
        if collab(p):
            best[p["creator"]] = max(best.get(p["creator"], 0), p.get("views") or 0)
    order = sorted(best, key=lambda h: -best[h])
    # Profiles read in the last REUSE_DAYS (any brand in this workspace) are reused instead of fetched again.
    known = {r["h"]: r["cp"] for r in c.execute(
        """SELECT DISTINCT ON (o.data->>'creator') o.data->>'creator' AS h, o.data->'creator_profile' AS cp
           FROM observations o JOIN brands b ON b.id = o.brand_id
           WHERE b.workspace_id = %s AND o.source = 'instagram' AND o.data->'creator_profile'->>'status' = 'ok'
             AND o.seen_at > now() - make_interval(days => %s)
           ORDER BY o.data->>'creator', o.seen_at DESC""", (brand["workspace_id"], REUSE_DAYS)).fetchall()}
    creators: dict[str, dict] = {h: known[h] for h in order if h in known}

    def store():
        for p in posts:
            cp = creators.get(p["creator"]) or {"status": "not_looked_up" if collab(p) else "not_a_collab"}
            p["creator_profile"] = cp
            p["tier"] = tier(cp.get("followers"))
            p["boost"] = boost_class(p, cp)
        save_observations(c, brand["id"], "instagram", [(p["post_id"], p) for p in posts])

    store()   # the posts appear at once; profiles fill in as they are read
    fetched = 0
    for h in [h for h in order if h not in creators][: settings.ig_max_creators]:
        for attempt in range(2):
            try:
                r = creator_profile(m, h)
            except httpx.HTTPError as e:   # one slow or dropped request skips this creator, not the whole run
                r = {"status": f"network_error ({type(e).__name__})"}
            if r["status"] != "throttled":
                break
            time.sleep(120 * (attempt + 1))
        creators[h] = r
        fetched += 1
        if fetched % 10 == 0:
            store()
        time.sleep(3 + random.random())
    # Profiles the mobile API wouldn't give (throttled, errors): read the exact count off the profile page instead.
    stuck = [h for h, r in creators.items() if not r.get("followers") and r.get("status") not in ("http_404",)]
    if prof.get("followers") is None:
        stuck.append(handle)
    if stuck:
        try:
            got = ig_browser.exact_followers(stuck[:80], m.sessionid, m.ds_user_id)
        except Exception as e:  # noqa: BLE001  (a browser failure must not lose the posts)
            got = {}
            log.warning("profile-page follower read failed: %s", e)
        for h, v in got.items():
            if not v.get("followers"):
                continue
            if h == handle:
                prof["followers"] = v["followers"]
            else:
                creators[h] = (creators.get(h) or {}) | {"followers": v["followers"], "followers_precision": "exact",
                                                          "followers_from": "profile page"}
    store()
    c.execute("UPDATE brands SET detected = detected || %s WHERE id = %s",
              (json.dumps({"ig_followers": prof.get("followers")}), brand["id"]))
    left = len(order) - len(creators)
    return {"posts": len(posts), "feed_collabs": sum(p["found_on"] == "brand feed" for p in posts),
            "tagged": sum(p["found_on"] == "tagged tab" for p in posts),
            "tag_only": sum(p.get("tag_type") == "Tag only (no mention)" for p in posts),
            "caption_mentions": sum(p.get("tag_type") == "Caption mentions brand" for p in posts),
            "sister_pages": len({p["creator"] for p in posts if p["account_type"] != "Creator"}),
            "creators": len(order), "profiles_read": fetched, "profiles_reused": sum(1 for h in order if h in known),
            "followers_from_profile_page": sum(1 for r in creators.values() if r.get("followers_from") == "profile page"),
            "not_looked_up": left, "followers": prof.get("followers")}

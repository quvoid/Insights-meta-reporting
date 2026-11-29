"""The research tables the dashboard reads, built from a workspace's observations.

The Insights, Transcripts, Creators and brand pages were written against hand-built research files
(regional-data/<brand>.json: {table: {cols, rows}} indexed by column NAME). This module produces the same
tables, with the same column names and value formats, from what the collectors stored, so every page
works for any brand added on the website. Nothing is invented: a column with no source stays empty
("None" in the old files reads as blank in the dashboard).

Tables: meta, creator_ads, meta_creators, yt, search, display, maps, g_overview, g_mix, g_agencies,
g_lang, g_month, posts, creators, ig_overview(+_cols), ya, ya_bench(+_cols), notes.
"""
from __future__ import annotations

import re
import statistics
import urllib.parse
from collections import Counter, defaultdict
from datetime import date, timedelta

from .collectors.google import script_language

LIVE_DAYS = 7
FESTIVALS = [("Diwali / Dhanteras", r"diwali|deepavali|dhanteras"), ("Akshaya Tritiya", r"akshaya|tritiya"),
             ("Pongal / Sankranti", r"pongal|sankranti"), ("Ugadi", r"ugadi"), ("Onam", r"\bonam\b"),
             ("Navratri / Dussehra", r"navrat|dussehra|dasara"), ("Ganesh Chaturthi", r"ganesh|vinayaka"),
             ("Raksha Bandhan", r"rakhi|raksha"), ("Wedding", r"wedding|bridal|\bbride"), ("Valentine's Day", r"valentine"),
             ("Christmas / New Year", r"christmas|new year"), ("Eid", r"\beid\b|ramzan|ramadan"), ("Holi", r"\bholi\b")]
THEMES = [("Discount / Sale", r"\d+\s?%|\boff\b|discount|\bsale\b|save|deal|offer"), ("Free gift", r"\bfree\b|gift|complimentary"),
          ("New launch", r"\bnew\b|launch|introducing|just dropped|arrival"), ("Festive", r"festive|festival|diwali|celebrat"),
          ("Store / local", r"store|showroom|visit|near you|outlet"), ("Price / value", r"price|₹|\brs\.?\b|affordable|lowest|budget"),
          ("Quality / trust", r"certified|hallmark|quality|trusted|genuine|authentic|guarantee"),
          ("Bestseller / social proof", r"bestsell|best.?selling|loved by|reviews?|rated|customers"),
          ("Limited time", r"limited|hurry|today only|last chance|ends"), ("Bank / payment offer", r"hdfc|icici|sbi|axis|\bemi\b|cashback|bank"),
          ("Wedding / bridal", r"wedding|bridal|bride"), ("Gifting", r"\bgift(s|ing)?\b|for her|for him")]
FORMAT = {"VIDEO": "Video", "IMAGE": "Image", "DCO": "Dynamic Catalog (DCO)", "DPA": "Dynamic Product Ad (DPA)",
          "CAROUSEL": "Multi-Image", "MULTI_IMAGES": "Multi-Image", "TEXT": "Text"}
G_TYPE = {"search": "Search / text ad", "shopping": "Shopping (product listing)", "maps": "Google Maps / Local store ad",
          "image": "Display / image ad", "video": "YouTube video", "video_nolink": "Video (no YouTube link)", "unknown": "Not analysed (list only)"}


def _t(cols: list[str], rows: list[list]) -> dict:
    return {"cols": cols, "rows": rows}


def _match(pairs, text: str) -> list[str]:
    return [n for n, rx in pairs if re.search(rx, text or "", re.I)]


def _pct(a, b) -> int:
    return round(100 * a / b) if b else 0


def _lang_of(text: str | None) -> str:
    if not text or not text.strip():
        return ""
    return script_language(text) or "English"


def landing_kind(url: str | None) -> str:
    u = (url or "").lower()
    if not u:
        return ""
    if "facebook.com" in u or "m.me" in u or "messenger" in u:
        return "Facebook / Messenger"
    if "wa.me" in u or "whatsapp" in u:
        return "WhatsApp"
    if re.search(r"store|locat|branch|showroom|maps|near", u):
        return "Store locator"
    if re.search(r"product|/p/|/products/|item|sku|\.html", u):
        return "Product Page (PDP)"
    if re.search(r"collection|categor|/c/|shop|/category/", u):
        return "Category / Collection Page"
    path = urllib.parse.urlparse(u if u.startswith("http") else "https://" + u).path
    return "Homepage" if path in ("", "/") else "Landing Page"


def offer_pct(text: str) -> int | None:
    v = [int(m) for m in re.findall(r"(\d{1,2})\s?%\s?(?:off|discount|flat|instant|on|cashback)?", text or "", re.I) if 0 < int(m) <= 90]
    return max(v) if v else None


def _days(a: str | None, b: str | None) -> int | None:
    try:
        return (date.fromisoformat(b[:10]) - date.fromisoformat(a[:10])).days if a and b else None
    except ValueError:
        return None


def _live(last: str | None, today: date) -> bool:
    try:
        return bool(last) and (today - date.fromisoformat(last[:10])).days <= LIVE_DAYS
    except ValueError:
        return False


def _hook(body: str) -> str:
    first = re.split(r"(?<=[.!?।])\s|\n", (body or "").strip())[0]
    return first[:200]


# ── Meta ───────────────────────────────────────────────────────────────────
META_COLS = ["Status", "Started", "Ended", "Days Running", "Format", "Creator Partnership", "Creator Page", "Page Name", "Platforms",
             "Ads Using This Creative", "Caption Language", "Spoken Language (video)", "Hook (first line)", "Headline", "Caption / Body",
             "Link Description", "Card Titles", "CTA Button", "Landing URL", "Landing Page Type", "UTM Campaign", "Offer %", "Promo Code",
             "Festival", "Themes", "Hashtags", "Video Transcript (English)", "Video Transcript (original)", "Text on Image (English)",
             "What the Creative Shows", "Ad Library Link"]
CREATOR_AD_COLS = ["Creator Page", "Status", "Started", "Days Running", "Format", "Spoken Language", "Caption Language",
                   "Video Transcript (English)", "Video Transcript (original)", "Caption", "Text on Image (English)", "Offer Shown",
                   "What the Creative Shows", "CTA", "Landing URL", "Creator Page URL", "Ad Library Link"]


def meta_tables(ads: list[dict], tx: dict[str, dict]) -> dict:
    # One transcript / image read per creative group: share it with every ad in the group.
    by_group: dict[str, dict] = {}
    for a in ads:
        g = a.get("collation_id") or a["ad_archive_id"]
        for k in ("meta", "img"):
            r = tx.get(f"{k}:{a['ad_archive_id']}")
            if r and r.get("status") == "ok":
                by_group.setdefault(f"{k}:{g}", r)
    rows, crow, cre = [], [], defaultdict(list)
    for a in sorted(ads, key=lambda a: a.get("start_date") or "", reverse=True):
        g = a.get("collation_id") or a["ad_archive_id"]
        v, im = by_group.get(f"meta:{g}") or {}, by_group.get(f"img:{g}") or {}
        body = a.get("body") or ""
        cards = a.get("cards") or []
        text = " ".join([body, a.get("title") or "", " ".join((c.get("title") or "") + " " + (c.get("body") or "") for c in cards),
                         v.get("english") or "", im.get("text") or ""])
        link = a.get("link_url") or next((c.get("link_url") for c in cards if c.get("link_url")), None)
        utm = urllib.parse.parse_qs(urllib.parse.urlparse(link or "").query).get("utm_campaign", [""])[0]
        fmt = FORMAT.get((a.get("display_format") or "").upper(), (a.get("display_format") or "").title() or (a.get("media") or {}).get("media_type", "").title())
        promo = re.search(r"\b(?:code|coupon)\s*[:\-]?\s*([A-Z0-9]{4,15})\b", text)
        row = {"Status": "Active" if a.get("is_active") else "Inactive", "Started": a.get("start_date"), "Ended": a.get("end_date"),
               "Days Running": a.get("days_running"), "Format": fmt, "Creator Partnership": "Yes" if a.get("creator_name") else "No",
               "Creator Page": a.get("creator_name"), "Page Name": a.get("page_name"),
               "Platforms": ", ".join(p.title() for p in a.get("platforms") or []), "Ads Using This Creative": a.get("collation_count") or 1,
               "Caption Language": _lang_of(body), "Spoken Language (video)": v.get("language") or None,
               "Hook (first line)": _hook(body) or None, "Headline": a.get("title"), "Caption / Body": body or None, "Link Description": None,
               "Card Titles": " | ".join(c.get("title") for c in cards if c.get("title")) or None, "CTA Button": a.get("cta_text"),
               "Landing URL": link, "Landing Page Type": landing_kind(link) or None, "UTM Campaign": utm or None,
               "Offer %": offer_pct(text), "Promo Code": promo.group(1) if promo else None,
               "Festival": ", ".join(_match([(n, r) for n, r in FESTIVALS], text)) or None,
               "Themes": ", ".join(_match(THEMES, text)) or None, "Hashtags": " ".join(sorted(set(re.findall(r"#\w+", body)))) or None,
               "Video Transcript (English)": v.get("english") or None, "Video Transcript (original)": v.get("original") or None,
               "Text on Image (English)": im.get("text") or None, "What the Creative Shows": im.get("shows") or None,
               "Ad Library Link": a.get("snapshot_url")}
        rows.append([row[c] for c in META_COLS])
        if a.get("creator_name"):
            crow.append([a["creator_name"], row["Status"], row["Started"], row["Days Running"], fmt, row["Spoken Language (video)"],
                         row["Caption Language"], row["Video Transcript (English)"], row["Video Transcript (original)"], body or None,
                         row["Text on Image (English)"], f"{row['Offer %']}%" if row["Offer %"] else None, row["What the Creative Shows"],
                         row["CTA Button"], link, a.get("creator_profile_url"), a.get("snapshot_url")])
            cre[a["creator_name"]].append(a)
    meta_creators = [{"page": k, "ads": len(v), "active": sum(1 for a in v if a.get("is_active")),
                      "first": min((a.get("start_date") or "" for a in v), default=None),
                      "longest": max((a.get("days_running") or 0 for a in v), default=0)} for k, v in cre.items()]
    return {"meta": _t(META_COLS, rows), "creator_ads": _t(CREATOR_AD_COLS, crow),
            "meta_creators": sorted(meta_creators, key=lambda x: -x["ads"])}


# ── Google ─────────────────────────────────────────────────────────────────
YT_COLS = ["Brand", "YouTube title", "Spoken language", "Views", "Length (sec)", "Ad creatives using it", "Published on YouTube",
           "First shown", "Last shown", "Live (≤7 days)", "Themes", "Transcript (English)", "Transcript (original)",
           "On-screen text (video OCR)", "YouTube URL"]
SEARCH_COLS = ["Ad text", "Creatives", "Type", "Headline", "Description", "Themes", "Landing page", "First shown", "Last shown",
               "Live creatives", "Max days", "Paid by"]
DISPLAY_COLS = ["Ad text", "Creatives", "Themes", "Landing page", "First shown", "Last shown", "Text quality", "Image", "Transparency link"]
MAPS_COLS = ["Store / location", "Ads", "First shown", "Last shown", "Ad text"]


def _spoken(t: dict | None) -> str:
    if not t:
        return "— not transcribed yet —"
    return {"ok": t.get("language") or "Unclear", "no_speech": "— no speech —"}.get(t.get("status"), "— not downloaded —")


def g_type(r: dict) -> str:
    if r["format"] == "text":
        return r.get("kind") or "unknown"
    if r["format"] == "video":
        if "youtube_ids" not in r:     # beyond the per-build lookup cap: not checked, so not "no link"
            return "unknown"
        return "video" if r.get("youtube") else "video_nolink"
    return {"image": "image"}.get(r["format"], "unknown")


def stray_accounts(creatives: list[dict]) -> set[str]:
    """Advertiser accounts with a handful of ads that only link to the brand's site (affiliates, publishers,
    one-off individuals). Searching Ads Transparency by domain finds them too; they are not the brand's media.
    Kept: any account with 5+ ads or 1%+ of the brand's ads (agencies running the brand's ads clear this easily)."""
    n = Counter(r.get("advertiser_name") or "" for r in creatives)
    total = len(creatives) or 1
    return {a for a, k in n.items() if k < 5 and k / total < 0.01}


def google_tables(name: str, domain: str, creatives: list[dict], tx: dict[str, dict], today: date) -> dict:
    stray = stray_accounts(creatives)
    left_out = sum(1 for r in creatives if (r.get("advertiser_name") or "") in stray)
    creatives = [r for r in creatives if (r.get("advertiser_name") or "") not in stray]
    for r in creatives:
        pic = tx.get(f"gimg:{r['creative_id']}")
        if r["format"] == "text" and not r.get("kind") and pic and (pic.get("headline") or pic.get("description")):
            r.update(kind="search", headline=pic.get("headline") or "", description=pic.get("description") or "", read_from="image")
        r["_type"] = g_type(r)
        r["_live"] = _live(r.get("last_shown"), today)
    # YouTube videos behind the video ads: one row per video.
    vids: dict[str, dict] = {}
    for r in creatives:
        for y in r.get("youtube") or []:
            v = vids.setdefault(y["id"], {"y": y, "n": 0, "first": None, "last": None})
            v["n"] += 1
            v["first"] = min(filter(None, [v["first"], r.get("first_shown")]), default=None)
            v["last"] = max(filter(None, [v["last"], r.get("last_shown")]), default=None)
    yt = []
    for vid, v in sorted(vids.items(), key=lambda kv: -(kv[1]["y"].get("views") or 0)):
        y, t = v["y"], tx.get(f"yt:{vid}")
        en = (t or {}).get("english") or ""
        yt.append([name, y.get("title"), _spoken(t), y.get("views"), y.get("length_s"), v["n"], y.get("published"), v["first"], v["last"],
                   "Yes" if _live(v["last"], today) else "No", ", ".join(_match(THEMES, f"{y.get('title')} {en}")) or None,
                   en or None, (t or {}).get("original") or None, None, f"https://www.youtube.com/watch?v={vid}"])
    # Search / shopping: identical copy runs as many creatives; one row per distinct ad text.
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in creatives:
        if r["_type"] in ("search", "shopping") and (r.get("headline") or r.get("description")):
            groups[(r["_type"], r.get("headline") or "", r.get("description") or "")].append(r)
    search = []
    for (kind, head, desc), rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        firsts, lasts = [r["first_shown"] for r in rs if r.get("first_shown")], [r["last_shown"] for r in rs if r.get("last_shown")]
        land = Counter(r.get("landing") for r in rs if r.get("landing")).most_common(1)
        payer = Counter(r.get("advertiser_name") for r in rs).most_common(1)
        search.append([" · ".join(filter(None, [head, desc])), len(rs), G_TYPE[kind], head or None, desc or None,
                       ", ".join(_match(THEMES, f"{head} {desc}")) or None, land[0][0] if land else None, min(firsts, default=None),
                       max(lasts, default=None), sum(r["_live"] for r in rs),
                       max((_days(r.get("first_shown"), r.get("last_shown")) or 0 for r in rs), default=0), payer[0][0] if payer else None])
    display = [[None, 1, None, None, r.get("first_shown"), r.get("last_shown"), "Image only (no text read)",
                (r.get("media_urls") or [None])[0], r.get("preview_url")]
               for r in sorted((r for r in creatives if r["_type"] == "image"), key=lambda r: r.get("last_shown") or "", reverse=True)]
    mp: dict[str, list[dict]] = defaultdict(list)
    for r in creatives:
        if r["_type"] == "maps":
            mp[r.get("headline") or "(no name)"].append(r)
    maps = [[k, len(v), min((r.get("first_shown") for r in v if r.get("first_shown")), default=None),
             max((r.get("last_shown") for r in v if r.get("last_shown")), default=None), v[0].get("description")] for k, v in mp.items()]

    types = Counter(r["_type"] for r in creatives)
    mix_cols = [G_TYPE[k] for k in ("search", "shopping", "image", "maps", "video", "video_nolink", "unknown")]
    mix_row = [types.get(k, 0) for k in ("search", "shopping", "image", "maps", "video", "video_nolink", "unknown")]
    payers = Counter(r.get("advertiser_name") or "" for r in creatives)
    agencies = []
    for p, n in payers.most_common():
        rs = [r for r in creatives if (r.get("advertiser_name") or "") == p]
        agencies.append([name, p, n, sum(r["_live"] for r in rs), min((r["first_shown"] for r in rs if r.get("first_shown")), default=None),
                         max((r["last_shown"] for r in rs if r.get("last_shown")), default=None), _pct(n, len(creatives))])
    yl = Counter(_spoken(tx.get(f"yt:{vid}")) for vid in vids)
    months = Counter((r.get("first_shown") or "")[:7] for r in creatives if r.get("first_shown"))
    mcols = sorted(months)[-23:]
    readable = [r for r in creatives if r.get("headline") or r.get("description")]
    theme_n = Counter(t for r in readable for t in _match(THEMES, f"{r.get('headline')} {r.get('description')}"))
    top = max(vids.values(), key=lambda v: v["y"].get("views") or 0, default=None)
    spans = [d for r in creatives if (d := _days(r.get("first_shown"), r.get("last_shown"))) is not None]
    main = payers.most_common(1)[0][0] if payers else None
    own = bool(main) and any(w in (main or "").lower() for w in name.lower().split() if len(w) > 3)
    live = sum(r["_live"] for r in creatives)
    overview = {"Brand": name, "Sites": domain, "Total ads": len(creatives), "Live now (≤7d)": live, "Live %": _pct(live, len(creatives)),
                "First ad seen": min((r["first_shown"] for r in creatives if r.get("first_shown")), default=None),
                "Latest ad seen": max((r["last_shown"] for r in creatives if r.get("last_shown")), default=None),
                **dict(zip(mix_cols, mix_row)), "Unique YouTube videos": len(vids),
                "Total YouTube views": sum(v["y"].get("views") or 0 for v in vids.values()),
                "Videos with speech": sum(1 for vid in vids if (tx.get(f"yt:{vid}") or {}).get("status") == "ok"),
                "Spoken languages": ", ".join(k for k, _ in yl.most_common() if not k.startswith("—")) or None,
                "Advertiser accounts": len(payers), "Main payer": main, "In-house or agency": ("In-house" if own else "Agency") if main else None,
                "Top 5 themes (% of ads)": ", ".join(f"{k} {_pct(n, len(readable))}%" for k, n in theme_n.most_common(5)) or None,
                "Top YouTube video": top["y"].get("title") if top else None,
                "Median days running": round(statistics.median(spans)) if spans else None,
                "Left out (other accounts linking to the site)": f"{left_out} ads from {len(stray)} accounts" if stray else "None"}
    return {"yt": _t(YT_COLS, yt), "search": _t(SEARCH_COLS, search), "display": _t(DISPLAY_COLS, display), "maps": _t(MAPS_COLS, maps),
            "g_overview": _t(list(overview), [list(overview.values())]),
            "g_mix": _t(["Brand", *mix_cols, "Total"], [[name, *mix_row, len(creatives)]]),
            "g_agencies": _t(["Brand", "Paid by", "Ads", "Live", "First", "Last", "Share of brand's ads %"], agencies),
            "g_lang": _t(["Brand", *sorted(yl)], [[name, *(yl[k] for k in sorted(yl))]]),
            "g_month": _t(["Brand", *mcols], [[name, *(months[m] for m in mcols)]]),
            "g_themes": _t(["Brand", *(k for k, _ in theme_n.most_common())], [[name, *(n for _, n in theme_n.most_common())]])}


# ── Instagram creators ─────────────────────────────────────────────────────
POST_COLS = ["Brand", "Post Date", "Creator", "Followers", "Format", "Boost Verdict", "Why (boost reasoning)", "Views", "Likes", "Comments",
             "Like-to-View %", "ER %", "Creator Normal Views", "Creator Normal Like-to-View %", "Views vs Normal (x)", "Like Rate vs Normal (x)",
             "Creator Normal ER %", "Creator Hit Rate %", "Lang", "Length (s)", "Caption", "English Translation",
             "Transcript (original language)", "Other Co-authors", "Post Link", "Found On", "How They Collaborated", "Likes Hidden"]
VERDICT = {"Likely boosted": "Likely boosted", "Possibly boosted": "Possibly boosted", "Organic outperformance": "Organic outperformance",
           "Viral organic": "Organic outperformance", "Organic": "Organic", "Unknown": "Not enough data"}   # "Viral organic": older collections
OTHER_COLS = ["Post Date", "Account", "Found On", "How They Collaborated", "Account Type", "Views", "Likes", "Comments", "Caption", "Post Link"]
IG_TIER = lambda f: None if not f else "Mega" if f >= 1e6 else "Macro" if f >= 5e5 else "Mid" if f >= 1e5 else "Micro" if f >= 1e4 else "Nano"  # noqa: E731


def ig_tables(name: str, posts: list[dict], tx: dict[str, dict]) -> dict:
    rows, by, other = [], defaultdict(list), []
    for p in sorted(posts, key=lambda p: p.get("date") or "", reverse=True):
        # Collabs = a paid partnership label or a co-author credit. Caption mentions, tag-only posts (mostly customers and
        # fans) and the brand's own sister pages are listed, not analysed as creators.
        if p.get("tag_type", "Collab / co-author") not in ("Paid partnership label", "Collab / co-author") or p.get("account_type", "Creator") != "Creator":
            other.append([p.get("date"), "@" + p["creator"], (p.get("found_on") or "brand feed").capitalize(), p.get("tag_type"),
                          p.get("account_type", "Creator"), p.get("views"), "Hidden" if p.get("likes_hidden") else p.get("likes"),
                          p.get("comments"), p.get("caption"), p.get("url")])
            continue
        cp, t = p.get("creator_profile") or {}, tx.get(f"ig:{p['post_id']}") or {}
        v, l, cm, fol = p.get("views") or 0, p.get("likes"), p.get("comments") or 0, cp.get("followers")
        bv, br = cp.get("baseline_median_views"), cp.get("baseline_like_rate")
        ltv = round(100 * l / v, 2) if v and l is not None else None
        lift = round(v / bv, 2) if v and bv else None
        lr = round((l / v) / br, 2) if v and l is not None and br else None
        verdict = VERDICT.get(p.get("boost") or "Unknown", "Not enough data")
        if p.get("likes_hidden") and bv and cp.get("baseline_comments_per_1000"):
            cpm = round(1000 * cm / v, 2) if v else 0
            lr = round(cpm / cp["baseline_comments_per_1000"], 2) if cp["baseline_comments_per_1000"] else None
        why = (f"Likes hidden, so judged on comments: views {v:,} vs their usual {bv:,} ({lift}x); comments per 1,000 views {lr}x their usual"
               if p.get("likes_hidden") and lift and lr is not None else
               f"Views {v:,} vs their usual {bv:,} ({lift}x); like rate {lr}x their usual" if lift and lr is not None else
               "Creator's profile not read yet (it fills in on the next collection)" if cp.get("status") in (None, "not_looked_up") else
               "Private or throttled profile" if cp.get("status") != "ok" or cp.get("private") else
               "Not enough of the creator's own recent posts to compare")
        rows.append([name, p.get("date"), "@" + p["creator"], fol, "Reel" if "/reel/" in (p.get("url") or "") else "Post", verdict, why,
                     v or None, l, cm, ltv, round(100 * ((l or 0) + cm) / fol, 2) if fol else None, bv,
                     round(100 * br, 2) if br is not None else None, lift, lr, cp.get("er_pct"), None,
                     t.get("language") if t.get("status") == "ok" else ("-" if t else None), p.get("secs"), p.get("caption"),
                     t.get("english") or None, t.get("original") or None, None, p.get("url"),
                     (p.get("found_on") or "brand feed").capitalize(), p.get("tag_type"), "Yes" if p.get("likes_hidden") else "No"])
        by["@" + p["creator"]].append((p, cp, verdict, lift))
    langs = defaultdict(set)
    for r in rows:
        langs[r[2]].add(r[18] or "-")       # Lang: the spoken language once transcribed, "-" until then
    creators = []
    for h, items in by.items():
        cp = items[0][1]
        vs = [p.get("views") or 0 for p, *_ in items]
        lk, cm = sum(p.get("likes") or 0 for p, *_ in items), sum(p.get("comments") or 0 for p, *_ in items)
        fol = cp.get("followers")
        creators.append({"creator": h, "followers": fol, "posts": len(items), "views": sum(vs), "top_views": max(vs, default=0),
                         "likes": lk, "comments": cm, "er": round(100 * (lk + cm) / len(items) / fol, 2) if fol else None,
                         "ltv": round(100 * lk / sum(vs), 2) if sum(vs) else None, "normal_views": cp.get("baseline_median_views"),
                         "lift": round(statistics.median([x for *_, x in items if x]), 2) if any(x for *_, x in items) else None,
                         "normal_er": cp.get("er_pct"), "hit": None, "verdicts": dict(Counter(v for _, _, v, _ in items)),
                         "first": min((p.get("date") or "" for p, *_ in items), default=None),
                         "last": max((p.get("date") or "" for p, *_ in items), default=None), "handles": [name],
                         "langs": sorted(langs[h]),
                         "tier": IG_TIER(fol), "category": cp.get("category") or None, "pic": cp.get("pic")})
    vc = Counter(r[5] for r in rows)
    ov_cols = ["Brand", "Posts Scanned", "Creator Collab Posts", "Unique Creators", "Likely Boosted", "Possibly Boosted",
               "Organic Outperformance", "Organic", "Not Enough Data", "Scan Status"]
    ov = [[name, len(rows) + len(other), len(rows), len(by), vc["Likely boosted"], vc["Possibly boosted"], vc["Organic outperformance"],
           vc["Organic"], vc["Not enough data"], "Complete" if rows else "No collab posts found"]]
    return {"posts": _t(POST_COLS, rows), "creators": sorted(creators, key=lambda x: -(x["views"] or 0)), "ig_overview": ov,
            "ig_overview_cols": ov_cols, "other_posts": _t(OTHER_COLS, other)}


# ── YouTube channel ────────────────────────────────────────────────────────
YA_COLS = ["Rank", "Language", "Campaign Title", "Format", "View Count", "Multiplier (vs Mean)", "Multiplier (vs Median)", "Campaign Focus",
           "Spoken Audio Transcript (Tamil / Telugu)", "English Translation & Retail Notes", "YouTube URL"]
YA_BENCH_COLS = ["Brand Name", "Core Regional Market", "Video Mean (Average)", "Video Median (Organic)", "Shorts Mean (Average)",
                 "Shorts Median (Organic)", "Total Boosted Campaigns", "Peak Campaign Views", "Strategic YouTube Ad Insights"]


def youtube_tables(name: str, vids: list[dict], tx: dict[str, dict], channel: dict | None = None) -> dict:
    stats = {}
    for tab in ("videos", "shorts"):
        v = [x["views"] for x in vids if x["tab"] == tab and x.get("views")]
        stats[tab] = (round(statistics.mean(v)) if v else None, round(statistics.median(v)) if len(v) >= 10 else None)
    far = sorted((x for x in vids if x.get("far_above_usual")), key=lambda x: -(x.get("views") or 0))
    rows = []
    for i, x in enumerate(far, 1):
        t = tx.get(f"yt:{x['id']}") or {}
        mean = stats[x["tab"]][0]
        rows.append([i, t.get("language") if t.get("status") == "ok" else (x.get("title_language") or None), x.get("title"),
                     "YouTube Short" if x["tab"] == "shorts" else "Long-Form Video", x.get("views"),
                     f"{round(x['views'] / mean, 1)}x" if mean and x.get("views") else None, f"{x['times_typical']}x",
                     ", ".join(_match(THEMES, f"{x.get('title')} {t.get('english') or ''}")) or None,
                     t.get("original") or None, t.get("english") or None, x.get("url")])
    ch = channel or {}
    bench_cols = ["Channel", "Subscribers", "Total channel views", "Videos on channel", "On YouTube since", "Videos read", "Shorts read",
                  "Typical views: videos", "Average views: videos", "Typical views: Shorts", "Average views: Shorts", "Far above usual"]
    bench = [[ch.get("name") or name, ch.get("subscribers"), ch.get("total_views"), ch.get("videos_on_channel"), ch.get("joined"),
              sum(1 for x in vids if x["tab"] == "videos"), sum(1 for x in vids if x["tab"] == "shorts"),
              stats["videos"][1], stats["videos"][0], stats["shorts"][1], stats["shorts"][0], len(far)]]
    return {"ya": _t(YA_COLS, rows), "ya_bench": bench, "ya_bench_cols": bench_cols}


EMPTY = ["meta", "creator_ads", "yt", "search", "display", "maps", "posts", "ya", "g_overview", "g_mix", "g_mix_live", "g_themes",
         "g_themes_live", "g_agencies", "g_lang", "g_month", "g_qc"]


def build(c, workspace_id: int, today: date | None = None) -> dict:
    """{brands: [...], data: {slug: tables}, groq: {youtube id: transcript}} for one workspace."""
    today = today or date.today()
    brands = c.execute("SELECT id, role, name, slug, website, instagram, youtube, logo_url, detected, fb_page_id, fb_page_name FROM brands "
                       "WHERE workspace_id = %s ORDER BY role, name", (workspace_id,)).fetchall()
    obs = defaultdict(lambda: defaultdict(list))
    tx: dict[int, dict[str, dict]] = defaultdict(dict)
    for r in c.execute("SELECT o.brand_id, o.source, o.external_id, o.data FROM observations o JOIN brands b ON b.id = o.brand_id "
                       "WHERE b.workspace_id = %s", (workspace_id,)):
        if r["source"] == "transcript":
            tx[r["brand_id"]][r["external_id"]] = r["data"]
        else:
            obs[r["brand_id"]][r["source"]].append(r["data"])
    data, groq_map = {}, {}
    for b in brands:
        o, t = obs[b["id"]], tx[b["id"]]
        domain = urllib.parse.urlparse(b["website"] or "").netloc.removeprefix("www.")
        d = {k: _t([], []) for k in EMPTY}
        d |= meta_tables(o["meta"], t)
        d |= google_tables(b["name"], domain, o["google"], t, today)
        d |= ig_tables(b["name"], o["instagram"], t)
        det = b["detected"] or {}
        d |= youtube_tables(b["name"], o["youtube"], t, det.get("yt_channel"))
        own = [a for a in o["meta"] if b["fb_page_id"] and str(a.get("page_id")) == str(b["fb_page_id"])]
        yc = det.get("yt_channel") or {}
        d["profile"] = {"instagram": b["instagram"], "instagram_followers": det.get("ig_followers"),
                        "youtube": yc.get("url") or b["youtube"] or det.get("youtube"), "youtube_name": yc.get("name"),
                        "youtube_subscribers": yc.get("subscribers"), "youtube_total_views": yc.get("total_views"),
                        "youtube_videos": yc.get("videos_on_channel"), "youtube_since": yc.get("joined"),
                        "facebook_page": b["fb_page_name"], "facebook_likes": max((a.get("page_like_count") or 0 for a in own), default=None) or None,
                        "website": b["website"]}
        d["notes"] = []
        d["counts"] = {s: len(v) for s, v in o.items()} | {"transcripts": sum(1 for x in t.values() if x.get("status") == "ok")}
        data[b["slug"]] = d
        for k, v in t.items():
            if k.startswith("yt:"):
                groq_map[k[3:]] = {"status": v.get("status"), "language": (v.get("language") or "").lower(),
                                   "original": v.get("original") or "", "english": v.get("english") or "", "brand": b["slug"]}
    return {"brands": [{"slug": b["slug"], "name": b["name"], "role": b["role"], "logo_url": b["logo_url"],
                        "website": b["website"], "instagram": b["instagram"],
                        "youtube": b["youtube"] or (b["detected"] or {}).get("youtube")} for b in brands],
            "data": data, "groq": groq_map}

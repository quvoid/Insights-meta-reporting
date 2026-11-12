"""Brief builder: observations -> findings, charts, a moves feed and a one-paragraph summary.

Generalised from the South India jewellery brief (client-dashboard/tools/build_intel.py). Rules:
- Every finding is computed from stored observations and names its sample size and source.
- Counts are creatives or posts, never spend. "Live" means active when last collected.
- "Likely boosted" is an inference; "confirmed" only when the creator also ran as a Meta
  partnership ad for the same brand.
- "What we'd do" (`action`) is left empty for a strategist; earlier edits carry over when a
  finding with the same id is rebuilt.
"""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse

WEEKS_BACK = 26
TIER_ORDER = ["Nano", "Micro", "Mid", "Macro", "Mega"]


def pct(a, b):
    return round(100 * a / b) if b else 0


def conf(n: int) -> str:
    return "high" if n >= 150 else "medium" if n >= 40 else "low"


def d(s):
    try:
        return date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def fmt_n(n):
    n = n or 0
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}K" if n >= 1e4 else f"{n:,}"


class Ctx:
    def __init__(self, brands, obs, calendar, today=None):
        self.brands = brands
        self.by_id = {b["id"]: b for b in brands}
        self.client = next((b for b in brands if b["role"] == "client"), None)
        self.obs = defaultdict(lambda: defaultdict(list))   # source -> brand slug -> [data]
        for o in obs:
            self.obs[o["source"]][self.by_id[o["brand_id"]]["slug"]].append(o["data"])
        self.calendar = sorted(({"date": c["date"], "name": c["name"]} for c in calendar if d(c.get("date"))),
                               key=lambda c: c["date"])
        self.today = today or date.today()

    def name(self, slug):
        return next(b["name"] for b in self.brands if b["slug"] == slug)

    def position(self, values: dict, unit="%", higher="more"):
        """One line placing the client in a ranking, so every finding says where *we* stand."""
        if not self.client or self.client["slug"] not in values:
            return None
        ranked = sorted(values, key=lambda s: -values[s])
        r = ranked.index(self.client["slug"]) + 1
        v = values[self.client["slug"]]
        lead = ranked[0]
        if r == 1:
            return f"{self.client['name']} leads on this at {v}{unit}."
        return f"{self.client['name']}: {v}{unit}, {r} of {len(ranked)}. {self.name(lead)} leads at {values[lead]}{unit}."


def cta_label(a: dict) -> str:
    """The button, in English. cta_text is localised by the viewer's IP (we saw Marathi), cta_type is not."""
    t = a.get("cta_type")
    return t.replace("_", " ").capitalize() if t else "No button"


def finding(fid, kicker, title, evidence, chart, n, note, source, client_line=None, links=None):
    return {"id": fid, "kicker": kicker, "title": title, "evidence": evidence, "chart": chart,
            "confidence": conf(n), "sample": n, "note": note, "source": source,
            "client_line": client_line, "links": links or [], "action": ""}


def bars(values: dict, ctx: Ctx, unit="%", extra=None):
    rows = [{"slug": s, "value": v, "label": f"{v}{unit}" if unit else fmt_n(v), **((extra or {}).get(s, {}))}
            for s, v in sorted(values.items(), key=lambda kv: -kv[1])]
    return {"type": "bars", "unit": unit, "rows": rows, "client": ctx.client and ctx.client["slug"]}


# ---------------------------------------------------------------- Meta
def meta_findings(ctx: Ctx) -> tuple[list, list, dict]:
    M = {s: ads for s, ads in ctx.obs["meta"].items() if ads}
    out, moves, stats = [], [], {}
    if not M:
        return out, moves, stats
    live = {s: [a for a in ads if a.get("is_active")] for s, ads in M.items()}
    total_live = sum(len(v) for v in live.values())
    recent_from = ctx.today - timedelta(days=30)

    compare = sum(1 for v in live.values() if v) >= 2
    if total_live and compare:
        share = {s: pct(len(v), total_live) for s, v in live.items()}
        lead = max(share, key=share.get)
        out.append(finding(
            "meta-share", "Meta share of voice",
            f"{ctx.name(lead)} runs {share[lead]}% of the live Meta ads in this set",
            f"{len(live[lead])} of {total_live} ads active when last collected, across {len(live)} brands.",
            bars(share, ctx, extra={s: {"n": len(v)} for s, v in live.items()}), total_live,
            "Counts ads, not spend. Live means active at collection.", "Meta Ad Library",
            ctx.position(share)))

    recent = {s: [a for a in ads if d(a.get("start_date")) and d(a["start_date"]) >= recent_from] for s, ads in M.items()}
    n_recent = sum(len(v) for v in recent.values())
    if n_recent >= 5 and compare:
        cnt = {s: len(v) for s, v in recent.items()}
        lead = max(cnt, key=cnt.get)
        out.append(finding(
            "meta-pace", "Launch pace, last 30 days",
            f"{ctx.name(lead)} launched {cnt[lead]} new Meta ads in the last 30 days, the most in the set",
            f"{n_recent} ads started since {recent_from.strftime('%-d %b')}.",
            bars(cnt, ctx, unit=""), n_recent,
            "Meta keeps running ads, so recent launches are complete but older history is not.", "Meta Ad Library",
            ctx.position(cnt, unit=" ads")))

    if total_live:
        cshare = {s: pct(sum(1 for a in v if a.get("creator_name")), len(v)) for s, v in live.items() if v}
        creators = {s: len({a["creator_name"] for a in v if a.get("creator_name")}) for s, v in live.items()}
        lead = max(cshare, key=cshare.get)
        if cshare[lead] > 0 and compare:
            out.append(finding(
                "meta-creators", "Creator partnership ads",
                f"{ctx.name(lead)} puts {cshare[lead]}% of its live Meta ads behind creators ({creators[lead]} creator{'s' if creators[lead] != 1 else ''})",
                "Partnership ads are the ones Meta shows as “<Creator> with <Brand>”.",
                bars(cshare, ctx, extra={s: {"sub": f"{creators[s]} creators"} for s in cshare}), total_live,
                "Share of each brand's own live ads.", "Meta Ad Library", ctx.position(cshare)))

        def kind(a):
            m = (a.get("media") or {}).get("media_type")
            return {"video": "Video", "image": "Image", "carousel": "Carousel"}.get(m, "Other")
        vshare = {s: pct(sum(1 for a in v if kind(a) == "Video"), len(v)) for s, v in live.items() if v}
        setmed = med(list(vshare.values()))
        lead = max(vshare, key=vshare.get)
        mix = {s: dict(Counter(kind(a) for a in v)) for s, v in live.items() if v}
        if compare: out.append(finding(
            "meta-format", "Creative format",
            f"Video is {vshare[lead]}% of {ctx.name(lead)}'s live Meta ads; the set's median is {round(setmed)}%",
            "Format of each live ad's main media.",
            {"type": "stack", "keys": ["Video", "Image", "Carousel", "Other"],
             "rows": [{"slug": s, "parts": {k: pct(m.get(k, 0), sum(m.values())) for k in ("Video", "Image", "Carousel", "Other")}}
                      for s, m in sorted(mix.items(), key=lambda kv: -vshare[kv[0]])],
             "client": ctx.client and ctx.client["slug"]},
            total_live, "", "Meta Ad Library", ctx.position(vshare)))

        cta_all = Counter(cta_label(a) for v in live.values() for a in v)
        top = [k for k, _ in cta_all.most_common(5)]
        rows = []
        for s, v in live.items():
            c = Counter(cta_label(a) for a in v)
            rows.append({"slug": s, "parts": {k: pct(c.get(k, 0), len(v)) for k in top}})
        lead_cta = top[0]
        out.append(finding(
            "meta-cta", "Call to action",
            f"“{lead_cta}” is the button on {pct(cta_all[lead_cta], total_live)}% of live ads; "
            f"{', '.join(top[1:3]) or 'nothing else'} come next",
            "The button each live ad carries.",
            {"type": "stack", "keys": top, "rows": rows, "client": ctx.client and ctx.client["slug"]},
            total_live, "", "Meta Ad Library"))

        ever = sorted((a | {"_slug": s} for s, v in live.items() for a in v if a.get("days_running")),
                      key=lambda a: -a["days_running"])[:8]
        if ever:
            out.append(finding(
                "meta-evergreen", "Longest-running ads",
                f"{ctx.name(ever[0]['_slug'])}'s longest live ad has run {ever[0]['days_running']} days. Ads kept this long are the ones that work",
                "Brands rarely keep paying for an ad that doesn't perform, so age is a proxy for a winner.",
                {"type": "table", "cols": ["Brand", "Days", "Format", "Opening line"],
                 "rows": [[a["_slug"], a["days_running"], kind(a), ((a.get("body") or a.get("title") or "")[:110]).strip(),
                           a.get("snapshot_url")] for a in ever]},
                len(ever), "Open any row to see the ad in the Meta Ad Library.", "Meta Ad Library"))

        # moves: new UTM campaigns, else bursts of launches in one week
        for s, ads in M.items():
            camp = defaultdict(list)
            for a in ads:
                q = parse_qs(urlparse(a.get("link_url") or "").query)
                name = (q.get("utm_campaign") or [None])[0]
                if name and "{{" not in name and a.get("start_date"):
                    camp[name].append(a["start_date"])
            for name, starts in camp.items():
                first = min(starts)
                if d(first) and d(first) >= ctx.today - timedelta(days=60) and len(starts) >= 4:
                    moves.append({"date": str(first)[:10], "brand": s, "ch": "meta", "size": len(starts),
                                  "text": f"New Meta campaign “{name}” ({len(starts)} ads)"})
        stats["meta_live"] = {s: len(v) for s, v in live.items()}
        stats["meta_creators"] = {s: {a["creator_name"].lower() for a in v if a.get("creator_name")} | {
            urlparse(a.get("creator_profile_url") or "").path.strip("/").split("/")[-1].lower()
            for a in v if "/_u/" in (a.get("creator_profile_url") or "")} for s, v in M.items()}
    return out, moves, stats


# ---------------------------------------------------------------- Google / YouTube
def google_findings(ctx: Ctx) -> tuple[list, list]:
    G = {s: rows for s, rows in ctx.obs["google"].items() if rows}
    out, moves = [], []
    if not G:
        return out, moves
    end = ctx.today - timedelta(days=ctx.today.weekday())
    weeks = [end - timedelta(weeks=i) for i in range(WEEKS_BACK - 1, -1, -1)]
    heat, new = {}, {}
    for s, rows in G.items():
        spans = [(d(r.get("first_shown")), d(r.get("last_shown")) or d(r.get("first_shown"))) for r in rows]
        spans = [(a, b) for a, b in spans if a]
        heat[s] = [sum(1 for a, b in spans if a <= w + timedelta(days=6) and b >= w) for w in weeks]
        new[s] = [sum(1 for a, _ in spans if w <= a < w + timedelta(days=7)) for w in weeks]
    total = sum(len(r) for r in G.values())
    marks = [c for c in ctx.calendar if weeks[0] <= d(c["date"]) <= weeks[-1] + timedelta(days=6)]
    peak = {s: max(range(len(v)), key=lambda i: v[i]) for s, v in heat.items() if any(v)}
    if peak:
        busiest = max(peak, key=lambda s: heat[s][peak[s]])
        wk = weeks[peak[busiest]]
        near = min(marks, key=lambda c: abs((d(c["date"]) - wk).days), default=None)
        gap = abs((d(near["date"]) - wk).days) // 7 if near else None
        tie = "" if gap is None else f", the week of {near['name']}" if gap == 0 else f", {gap} week{'s' if gap > 1 else ''} {'before' if d(near['date']) > wk else 'after'} {near['name']}"
        out.append(finding(
            "google-calendar", "When they're on air",
            f"{ctx.name(busiest)} peaked the week of {wk.strftime('%-d %b')} with {heat[busiest][peak[busiest]]:,} Google creatives live{tie}",
            f"Creatives live per week over the last {WEEKS_BACK} weeks, against this client's calendar.",
            {"type": "heat", "weeks": [w.isoformat() for w in weeks], "marks": marks,
             "rows": [{"slug": s, "values": v} for s, v in sorted(heat.items(), key=lambda kv: -sum(kv[1]))],
             "client": ctx.client and ctx.client["slug"]},
            total, "Counts creatives shown each week: activity, not spend.", "Google Ads Transparency"))

    for s, v in new.items():
        base = med(v[:-1]) or 0
        for i, w in enumerate(weeks[:-1]):
            if v[i] >= max(15, 3 * base):
                moves.append({"date": w.isoformat(), "brand": s, "ch": "google", "size": v[i],
                              "text": f"Launched {v[i]} new Google creatives in one week"
                                      + (f" ({round(v[i] / base)}× its usual pace)" if base else "")})

    mix = {s: Counter(r.get("format") for r in rows) for s, rows in G.items()}
    keys = ["text", "video", "image"] + (["maps"] if any(m["maps"] for m in mix.values()) else [])
    labels = ["Search / text", "Video", "Display", "Maps"][:len(keys)]
    out.append(finding(
        "google-mix", "Google format mix",
        "Where each brand puts its Google creatives: search text, YouTube video or display images",
        f"{total} creatives found by each brand's website domain, including those run by agencies.",
        {"type": "stack", "keys": labels,
         "rows": [{"slug": s, "parts": dict(zip(labels,
                                               [pct(m.get(k, 0), sum(m.values())) for k in keys]))}
                  for s, m in sorted(mix.items(), key=lambda kv: -sum(kv[1].values()))],
         "client": ctx.client and ctx.client["slug"]},
        total, "", "Google Ads Transparency"))

    vids = {}
    for s, rows in G.items():
        for r in rows:
            for y in r.get("youtube") or []:
                if y.get("views"):
                    vids[(s, y["id"])] = y
    if vids:
        # Only Indian-script languages: Latin text could be English or transliterated Hindi, Tamil...
        langs = Counter(y["language"] for y in vids.values() if y.get("language"))
        for lang in [l for l, _ in langs.most_common()][:3]:
            vs = {k: y for k, y in vids.items() if y.get("language") == lang}
            if len(vs) < 5 or len({s for s, _ in vs}) < 2:
                continue
            tv = sum(y["views"] for y in vs.values())
            by = defaultdict(lambda: [0, 0])
            for (s, _), y in vs.items():
                by[s][0] += 1
                by[s][1] += y["views"]
            rows = sorted(({"slug": s, "a": pct(n, len(vs)), "b": pct(v, tv), "sub": f"{n} videos · {fmt_n(v)} views"}
                           for s, (n, v) in by.items()), key=lambda r: -r["b"])
            top = rows[0]
            out.append(finding(
                f"youtube-{lang.lower().replace(' ', '-').replace('/', '-')}", f"YouTube share of voice · {lang}",
                f"{ctx.name(top['slug'])} takes {top['b']}% of {lang} YouTube ad views with {top['a']}% of the videos",
                f"{len(vs)} unique ad videos, {fmt_n(tv)} lifetime views. Language read from the title and description script.",
                {"type": "pair", "a_label": "Share of videos", "b_label": "Share of views", "rows": rows,
                 "client": ctx.client and ctx.client["slug"]},
                len(vs), "YouTube views on ad videos are mostly paid: relative weight, not spend.", "Google Ads Transparency, YouTube",
                ctx.position({r["slug"]: r["b"] for r in rows}),
                links=[f"https://www.youtube.com/watch?v={k[1]}" for k, _ in sorted(vs.items(), key=lambda kv: -kv[1]["views"])[:3]]))
        for (s, vid), y in sorted(vids.items(), key=lambda kv: -kv[1]["views"]):
            pub = d(y.get("published"))
            if pub and pub >= ctx.today - timedelta(days=45) and y["views"] >= 1_000_000:
                moves.append({"date": pub.isoformat(), "brand": s, "ch": "youtube", "size": y["views"],
                              "text": f"YouTube ad “{(y.get('title') or '')[:70]}” went live ({fmt_n(y['views'])} views)",
                              "url": f"https://www.youtube.com/watch?v={vid}"})
    return out, moves


# ---------------------------------------------------------------- Instagram creators
def instagram_findings(ctx: Ctx, meta_stats: dict) -> tuple[list, list]:
    I = {s: p for s, p in ctx.obs["instagram"].items() if p}
    out, moves = [], []
    if not I:
        return out, moves
    meta_cr = meta_stats.get("meta_creators", {})
    for s, posts in I.items():
        for p in posts:
            if p["boost"] in ("Likely boosted", "Unknown") and p["creator"].lower() in meta_cr.get(s, set()):
                p["boost"] = "Confirmed boosted"
    n = sum(len(p) for p in I.values())
    creators = {s: {p["creator"] for p in posts} for s, posts in I.items()}
    cnt = {s: len(c) for s, c in creators.items()}
    lead = max(cnt, key=cnt.get)
    tiers = {s: Counter(p.get("tier") for p in {q["creator"]: q for q in posts}.values()) for s, posts in I.items()}
    if len(cnt) >= 2: out.append(finding(
        "ig-creators", "Creator programme",
        f"{ctx.name(lead)} worked with {cnt[lead]} creators on its own feed, the most in the set",
        f"{n} collab posts on brands' own Instagram grids in the window.",
        {"type": "stack", "keys": TIER_ORDER, "count": True,
         "rows": [{"slug": s, "parts": {t: tiers[s].get(t, 0) for t in TIER_ORDER}, "total": cnt[s]}
                  for s in sorted(cnt, key=lambda s: -cnt[s])],
         "client": ctx.client and ctx.client["slug"]},
        n, "Creator size by followers: Nano <10K, Micro <50K, Mid <100K, Macro <1M, Mega 1M+.", "Instagram",
        ctx.position(cnt, unit=" creators")))

    allp = [p for posts in I.values() for p in posts]
    groups = {"Likely or confirmed boosted": [p for p in allp if p["boost"] in ("Likely boosted", "Confirmed boosted")],
              "Organic": [p for p in allp if p["boost"] == "Organic"]}
    if len(groups["Likely or confirmed boosted"]) >= 3 and len(groups["Organic"]) >= 3:
        lr = {k: med([p["likes"] / p["views"] * 100 for p in v if p.get("views") and p.get("likes") is not None]) for k, v in groups.items()}
        vw = {k: med([p.get("views") for p in v]) for k, v in groups.items()}
        b, o = groups["Likely or confirmed boosted"], groups["Organic"]
        out.append(finding(
            "ig-boost", "Paid reach on creator posts",
            f"Boosted collabs get {fmt_n(vw['Likely or confirmed boosted'])} median views but a {lr['Likely or confirmed boosted']:.2f}% like rate, against {lr['Organic']:.2f}% organically",
            f"{len(b)} likely or confirmed boosted posts against {len(o)} organic ones.",
            {"type": "table", "cols": ["", "Posts", "Median views", "Median like rate"],
             "rows": [[k, len(v), fmt_n(vw[k]), f"{lr[k]:.2f}%", None] for k, v in groups.items()]},
            len(b) + len(o),
            "Boosted is inferred: views at least 3× the creator's usual, with a like rate at most half their usual. "
            "Confirmed means the creator also ran as this brand's Meta partnership ad.", "Instagram, Meta Ad Library"))

    who = defaultdict(set)
    for s, c in creators.items():
        for h in c:
            who[h].add(s)
    shared = sorted(((h, sorted(b)) for h, b in who.items() if len(b) > 1), key=lambda x: -len(x[1]))
    if shared:
        out.append(finding(
            "ig-shared", "Shared creators",
            f"{len(shared)} creator{'s' if len(shared) > 1 else ''} worked with more than one brand in this set",
            "A creator seen on two rivals' feeds is a creator the audience has already seen selling the category.",
            {"type": "table", "cols": ["Creator", "Brands"],
             "rows": [[f"@{h}", ", ".join(ctx.name(s) for s in b), f"https://www.instagram.com/{h}/"] for h, b in shared[:12]]},
            len(shared), "", "Instagram"))

    for s, posts in I.items():
        for p in posts:
            if (p.get("views") or 0) >= 1_000_000 and d(p["date"]) and d(p["date"]) >= ctx.today - timedelta(days=45):
                moves.append({"date": p["date"], "brand": s, "ch": "creator", "size": p["views"], "url": p.get("url"),
                              "text": f"Creator collab with @{p['creator']}: {fmt_n(p['views'])} views, {p['boost'].lower()}"})
    return out, moves


# ---------------------------------------------------------------- per-brand profiles
def _split(v):
    return [x.strip() for x in str(v or "").split(",") if x.strip()]


DIMS = [("Format", lambda a: [a.get("format_label") or (a.get("media") or {}).get("media_type") or "Other"]),
        ("Button", lambda a: [cta_label(a)]),
        ("Destination", lambda a: [a["landing_type"]] if a.get("landing_type") else []),
        ("Occasion", lambda a: _split(a.get("festival"))),
        ("Message", lambda a: _split(a.get("themes")))]


def _shifts(live: list, since: date) -> list:
    new = [a for a in live if d(a.get("start_date")) and d(a["start_date"]) >= since]
    old = [a for a in live if d(a.get("start_date")) and d(a["start_date"]) < since]
    if len(new) < 8 or len(old) < 8:
        return []
    out = []
    for dim, get in DIMS:
        a = Counter(x for r in old for x in get(r))
        b = Counter(x for r in new for x in get(r))
        for k in set(a) | set(b):
            before, after = pct(a[k], len(old)), pct(b[k], len(new))
            if abs(after - before) >= 20:
                out.append({"dim": dim, "what": k, "before": before, "after": after, "delta": after - before})
    return sorted(out, key=lambda x: -abs(x["delta"]))[:6]


def _weak(k: dict, ctx_lang: list) -> list:
    """Observations that read as weaknesses, each with its number. Strategists replace or extend these."""
    out = []
    m, g, cr = k.get("meta") or {}, k.get("google") or {}, k.get("creators") or {}
    if m.get("live", 0) >= 20:
        if m.get("dynamic", 0) >= 30:
            out.append(f"Heavy catalogue automation ({m['dynamic']}% of live Meta ads are dynamic)")
        if m.get("recent_pct", 100) <= 15:
            out.append(f"Slow creative refresh: only {m['recent_pct']}% of live Meta ads launched in the last 30 days")
        if m.get("creator_ads", 0) == 0 and m.get("live", 0) >= 30:
            out.append(f"No creator partnership ads among {m['live']} live Meta ads")
        if m.get("video", 100) <= 15:
            out.append(f"Video is only {m['video']}% of live Meta ads")
        if (m.get("median_days") or 99) < 14:
            out.append(f"Ads don't last: the median live ad has run {m['median_days']} days")
        for lang in ctx_lang:
            if m.get("langs", {}).get(lang, 0) == 0 and m.get("lang_known"):
                out.append(f"No {lang} Meta ads in this snapshot")
    if cr.get("n", 0) >= 5 and cr.get("mega_pct", 0) >= 40:
        out.append(f"{cr['mega_pct']}% of its creators are Mega accounts, which is expensive reach")
    if cr.get("posts", 0) >= 8 and cr.get("boosted_pct", 0) >= 40:
        out.append(f"{cr['boosted_pct']}% of its creator collabs look boosted rather than organic")
    if len(g.get("agencies") or []) >= 3:
        out.append(f"Google media is split across {len(g['agencies'])} advertiser accounts ({', '.join(g['agencies'][:4])})")
    if g.get("dark_weeks", 0) >= 6:
        out.append(f"{g['dark_weeks']} of the last {WEEKS_BACK} weeks with almost no Google activity")
    return out[:5]


def profiles(ctx: Ctx, langs: list) -> dict:
    out = {}
    since = ctx.today - timedelta(days=30)
    months = []
    y, mo = ctx.today.year, ctx.today.month
    for _ in range(12):
        months.insert(0, date(y, mo, 1))
        y, mo = (y, mo - 1) if mo > 1 else (y - 1, 12)
    end = ctx.today - timedelta(days=ctx.today.weekday())
    weeks = [end - timedelta(weeks=i) for i in range(WEEKS_BACK - 1, -1, -1)]
    yt_all = defaultdict(dict)
    for s, rows in ctx.obs["google"].items():
        for r in rows:
            for yv in r.get("youtube") or []:
                if yv.get("views"):
                    yt_all[s][yv["id"]] = yv
    lang_tot = {l: sum(v["views"] for s in yt_all for v in yt_all[s].values() if v.get("language") == l) for l in langs}

    for b in ctx.brands:
        s = b["slug"]
        k, extra = {}, {}
        ads = ctx.obs["meta"].get(s, [])
        live = [a for a in ads if a.get("is_active")]
        if live:
            rec = [a for a in live if d(a.get("start_date")) and d(a["start_date"]) >= since]
            known = [a for a in live if a.get("language")]
            k["meta"] = {"live": len(live), "recent": len(rec), "recent_pct": pct(len(rec), len(live)),
                         "creator_ads": sum(1 for a in live if a.get("creator_name")),
                         "dynamic": pct(sum(1 for a in live if (a.get("media") or {}).get("media_type") == "dynamic"
                                            or "dynamic" in (a.get("format_label") or "").lower()), len(live)),
                         "video": pct(sum(1 for a in live if (a.get("media") or {}).get("media_type") == "video"), len(live)),
                         "median_days": med([a.get("days_running") for a in live]),
                         "langs": dict(Counter(a["language"] for a in known)), "lang_known": len(known) >= 10}
            camp = defaultdict(list)
            for a in live:
                q = parse_qs(urlparse(a.get("link_url") or "").query)
                n = (q.get("utm_campaign") or [None])[0]
                if n and "{{" not in n:
                    camp[n].append(str(a.get("start_date") or "")[:10])
            extra["campaigns"] = sorted(({"name": n, "ads": len(v), "first": min(x for x in v if x) if any(v) else None}
                                         for n, v in camp.items()), key=lambda x: -x["ads"])[:8]
            extra["evergreen"] = [{"days": a.get("days_running"), "hook": ((a.get("hook") or a.get("body") or a.get("title") or "").strip().split("\n")[0])[:120],
                                   "format": a.get("format_label") or (a.get("media") or {}).get("media_type"), "link": a.get("snapshot_url")}
                                  for a in sorted(live, key=lambda a: -(a.get("days_running") or 0))[:5]]
            newest = sorted(rec, key=lambda a: str(a.get("start_date")), reverse=True)
            extra["recent_hooks"] = list(dict.fromkeys(((a.get("hook") or a.get("body") or "").strip().split("\n")[0])[:120]
                                                       for a in newest if (a.get("hook") or a.get("body"))))[:5]
            extra["shifts"] = _shifts(live, since)
        g = ctx.obs["google"].get(s, [])
        if g:
            mix = Counter(r.get("format") for r in g)
            spans = [(d(r.get("first_shown")), d(r.get("last_shown")) or d(r.get("first_shown"))) for r in g]
            spans = [(a, z) for a, z in spans if a]
            monthly = []
            for m0 in months:
                m1 = date(m0.year + (m0.month == 12), m0.month % 12 + 1, 1)
                monthly.append(sum(1 for a, z in spans if a < m1 and z >= m0))
            wk = [sum(1 for a, z in spans if a <= w + timedelta(days=6) and z >= w) for w in weeks]
            k["google"] = {"total": len(g), "search": pct(mix["text"], len(g)), "video": pct(mix["video"], len(g)),
                           "display": pct(mix["image"], len(g)), "maps": pct(mix["maps"], len(g)), "dark_weeks": sum(1 for x in wk[:-1] if x <= 3),
                           "agencies": [n for n, _ in Counter(r.get("advertiser_name") for r in g if r.get("advertiser_name")).most_common()]}
            extra["monthly"] = monthly
        if yt_all.get(s) and langs:
            k["youtube"] = [{"lang": l, "share": round(100 * sum(v["views"] for v in yt_all[s].values() if v.get("language") == l) / lang_tot[l]) if lang_tot[l] else 0,
                             "videos": sum(1 for v in yt_all[s].values() if v.get("language") == l)} for l in langs]
        posts = ctx.obs["instagram"].get(s, [])
        if posts:
            by = {}
            for p in posts:
                by.setdefault(p["creator"], []).append(p)
            tiers = Counter(ps[0].get("tier") for ps in by.values())
            boosted = sum(1 for p in posts if p.get("boost") in ("Likely boosted", "Confirmed boosted"))
            k["creators"] = {"n": len(by), "posts": len(posts), "boosted_pct": pct(boosted, len(posts)),
                             "mega_pct": pct(tiers.get("Mega", 0), len(by)), "views": sum(p.get("views") or 0 for p in posts),
                             "tiers": {t: tiers.get(t, 0) for t in TIER_ORDER}}
            extra["top_creators"] = sorted(({"handle": h, "tier": ps[0].get("tier"), "followers": (ps[0].get("creator_profile") or {}).get("followers"),
                                             "views": sum(p.get("views") or 0 for p in ps), "verdict": ps[0].get("boost")}
                                            for h, ps in by.items()), key=lambda x: -x["views"])[:3]
        parts = []
        if k.get("meta"):
            m = k["meta"]
            parts.append(f"{m['live']} live Meta ads, {m['recent_pct']}% launched in the last 30 days")
            if m["creator_ads"]:
                parts.append(f"{pct(m['creator_ads'], m['live'])}% behind creators")
        if k.get("google"):
            top = max(("search", "video", "display"), key=lambda x: k["google"][x])
            parts.append(f"Google mostly {top} ({k['google'][top]}% of {k['google']['total']:,} creatives)")
        if k.get("creators"):
            parts.append(f"{k['creators']['n']} creators on its own feed")
        out[s] = {"kpis": k, **extra, "auto_line": "; ".join(parts) + "." if parts else "", "auto_weak": _weak(k, langs)}
    return out


def build(c, workspace_id: int, today: date | None = None) -> dict:
    ws = c.execute("SELECT calendar, languages, origin FROM workspaces WHERE id = %s", (workspace_id,)).fetchone()
    brands = c.execute("SELECT id, name, slug, role, logo_url, instagram, fb_page_name FROM brands "
                       "WHERE workspace_id = %s ORDER BY role, name", (workspace_id,)).fetchall()
    obs = c.execute("SELECT brand_id, source, data FROM observations WHERE brand_id = ANY(%s)",
                    ([b["id"] for b in brands],)).fetchall()
    jobs = c.execute("""SELECT DISTINCT ON (j.kind, j.brand_id) j.kind, j.status, j.error, j.result, b.slug
                        FROM jobs j JOIN brands b ON b.id = j.brand_id
                        WHERE j.workspace_id = %s AND j.kind LIKE 'collect:%%' ORDER BY j.kind, j.brand_id, j.id DESC""",
                     (workspace_id,)).fetchall()
    prev = c.execute("SELECT data FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1", (workspace_id,)).fetchone()

    ctx = Ctx(brands, obs, ws["calendar"] or [], today)
    mf, mm, mstats = meta_findings(ctx)
    gf, gm = google_findings(ctx)
    inf, im = instagram_findings(ctx, mstats)
    findings = mf + gf + inf

    kept = {f["id"]: f.get("action", "") for f in (prev["data"].get("findings", []) if prev else [])}
    for f in findings:
        f["action"] = kept.get(f["id"], "")

    coverage = defaultdict(dict)
    for j in jobs:
        coverage[j["kind"].split(":", 1)[1]][j["slug"]] = {"status": j["status"], "note": (j["error"] or "").split("\n")[0] or None,
                                                          "result": j["result"]}
    counts = {src: {s: len(v) for s, v in by.items()} for src, by in ctx.obs.items()}

    lines = [f["title"] for f in findings if f["id"] in ("meta-share", "google-calendar", "ig-creators")]
    lines += [f["title"] for f in findings if f["id"].startswith("youtube-")][:1]
    bluf = ". ".join(lines[:3]) + "." if lines else ""

    moves = sorted(mm + gm + im, key=lambda m: (m["date"], m["size"]), reverse=True)[:60]
    return {"brands": [{k: b[k] for k in ("name", "slug", "role", "logo_url")} for b in brands],
            "coverage": coverage, "counts": counts, "findings": findings, "moves": moves,
            "bluf": prev["data"].get("bluf_edit") if prev and prev["data"].get("bluf_edit") else bluf,
            "bluf_edit": prev["data"].get("bluf_edit") if prev else None,  # carry the edit forward, or the next rebuild drops it
            "bluf_auto": bluf, "built": date.today().isoformat(), "as_of": ctx.today.isoformat(), "origin": ws["origin"],
            "calendar": ctx.calendar, "profiles": profiles(ctx, ws["languages"] or []),
            "months": [date(ctx.today.year - (ctx.today.month - i <= 0), (ctx.today.month - i - 1) % 12 + 1, 1).isoformat()
                       for i in range(11, -1, -1)]}

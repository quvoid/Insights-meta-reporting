"""Import the South India jewellery research from the Schbang dashboard as a RivalBrief workspace.

    uv run python tools/import_dashboard.py <owner email> [--dashboard ~/Downloads/AdTrack/client-dashboard]
                                                         [--google ~/Downloads/All_Brands_Google_Ads.xlsx]

Reads the dashboard's generated files (never writes to them) and maps every row into the shapes
the live collectors produce, so the same brief builder runs over it:
  regional-data/<slug>.json  meta table  -> observations(source='meta')
                             posts table -> observations(source='instagram')
  All_Brands_Google_Ads.xlsx 'All ads'   -> observations(source='google')
  regional-data/intel.json               -> brand profiles and the summary paragraph (strategist copy)
Re-running replaces the workspace's observations; profile edits made in RivalBrief are kept.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import migrate, pool, tx  # noqa: E402
from app.intel.build import build  # noqa: E402

SLUG = "south-india-jewellers"
CLIENT = "grt"
BRANDS = {  # slug: (name, website, instagram, logo file in lookups/avatars)
    "grt": ("GRT", "https://www.grtjewels.com", "grtjewellers", "_brand_grtjewellers.jpg"),
    "malabar": ("Malabar", "https://www.malabargoldanddiamonds.com", "malabargoldanddiamonds", "_brand_malabargoldanddiamonds.jpg"),
    "kalyan-jewellers": ("Kalyan Jewellers", "https://www.kalyanjewellers.net", "kalyanjewellers_official", "_brand_kalyanjewellers_official.jpg"),
    "joy-alukkas": ("Joy Alukkas", "https://www.joyalukkas.in", "joyalukkas", "_brand_joyalukkas.jpg"),
    "jos-alukkas": ("Jos Alukkas", "https://www.josalukkasonline.com", "josalukkas", "_brand_josalukkas.jpg"),
    "bhima": ("Bhima", "https://www.bhimagold.com", "bhimajewelleryofficial", "_brand_bhimajewelleryofficial.jpg"),
    "khazana": ("Khazana", "https://www.khazanajewellery.com", "khazanajewellery", "_brand_khazanajewellery.jpg"),
    "lalitha": ("Lalitha", "https://www.lalithaajewellery.com", "lalithaajewellery_", "_brand_lalithaajewellery_.jpg"),
    "thangamayil": ("Thangamayil", "https://www.thangamayil.com", "thangamayiljewellery", "_brand_thangamayiljewellery.jpg"),
}
GOOGLE_NAMES = {"Malabar": "malabar", "Bhima Gold": "bhima", "Bhima Jewellers": "bhima", "Thangamayil": "thangamayil",
                "GRT": "grt", "Joy Alukkas India": "joy-alukkas", "Jos Alukkas": "jos-alukkas",
                "Kalyan Jewellers": "kalyan-jewellers", "Khazana Jewellery": "khazana", "Lalithaa": "lalitha"}
FORMAT = {"video": "video", "image": "image", "carousel": "carousel"}
BOOST = {"Likely boosted": "Likely boosted", "Possibly boosted": "Likely boosted",
         "Organic outperformance": "Viral organic", "Organic": "Organic"}
G_TYPE = {"Search / text ad": "text", "Shopping (product listing)": "text", "YouTube video": "video",
          "Video (no YouTube link)": "video", "Display / image ad": "image", "Google Maps / Local store ad": "maps"}
WEB = Path(__file__).resolve().parents[2] / "frontend" / "public" / "logos"


def rows(table: dict) -> list[dict]:
    return [dict(zip(table["cols"], r)) for r in table["rows"]]


def iso(v):
    if isinstance(v, (datetime, date)):
        return v.date().isoformat() if isinstance(v, datetime) else v.isoformat()
    return str(v)[:10] if v else None


def tier(f):
    if not f:
        return None
    return "Mega" if f >= 1_000_000 else "Macro" if f >= 100_000 else "Mid" if f >= 50_000 else "Micro" if f >= 10_000 else "Nano"


def meta_obs(r: dict) -> dict | None:
    link = r.get("Ad Library Link") or ""
    m = re.search(r"id=(\d+)", link)
    if not m:
        return None
    fmt = (r.get("Format") or "").lower()
    kind = next((v for k, v in FORMAT.items() if k in fmt), "dynamic" if "dynamic" in fmt else "unknown")
    cta = r.get("CTA Button")
    lang = real_lang(r.get("Spoken Language (video)")) or real_lang(r.get("Caption Language"))
    return {"ad_archive_id": m.group(1), "is_active": r.get("Status") == "Active", "start_date": iso(r.get("Started")),
            "end_date": iso(r.get("Ended")), "days_running": r.get("Days Running"),
            "media": {"media_type": kind}, "format_label": r.get("Format"),
            "creator_name": r.get("Creator Page") if r.get("Creator Partnership") == "Yes" else None,
            "cta_type": cta.upper().replace(" ", "_") if cta else None, "link_url": r.get("Landing URL"),
            "body": r.get("Caption / Body"), "title": r.get("Headline"), "hook": r.get("Hook (first line)"),
            "snapshot_url": link, "language": lang,
            "landing_type": r.get("Landing Page Type"), "festival": r.get("Festival"), "themes": r.get("Themes"),
            "offer_pct": r.get("Offer %"), "collation_count": r.get("Ads Using This Creative"), "imported": True}


def post_obs(r: dict) -> dict | None:
    link = r.get("Post Link") or ""
    code = re.search(r"/(?:reel|p)/([^/]+)", link)
    if not code or not r.get("Creator"):
        return None
    f = r.get("Followers")
    return {"post_id": code.group(1), "creator": r["Creator"].lstrip("@").lower(), "date": iso(r.get("Post Date")),
            "code": code.group(1), "url": link, "views": r.get("Views"), "likes": r.get("Likes"), "comments": r.get("Comments"),
            "caption": (r.get("Caption") or "")[:300], "boost": BOOST.get(r.get("Boost Verdict"), "Unknown"),
            "boost_reason": r.get("Why (boost reasoning)"), "language": real_lang(r.get("Lang")), "tier": tier(f),
            "creator_profile": {"followers": f, "er_pct": r.get("Creator Normal ER %"),
                                "baseline_median_views": r.get("Creator Normal Views")}, "imported": True}


def google_obs(xlsx: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    ws = openpyxl.load_workbook(xlsx, read_only=True)["All ads"]
    it = ws.iter_rows(values_only=True)
    head = next(it)
    for raw in it:
        r = dict(zip(head, raw))
        slug = GOOGLE_NAMES.get(r["Brand"])
        if not slug or not r.get("Creative ID"):
            continue
        yt = []
        if r.get("YouTube URL"):
            vid = re.search(r"v=([\w-]{11})", r["YouTube URL"])
            yt = [{"id": vid.group(1) if vid else r["YouTube URL"], "title": r.get("YouTube title"), "views": r.get("Views"),
                   "length_s": r.get("Length (sec)"), "published": iso(r.get("Published on YouTube")),
                   "language": real_lang(r.get("Spoken language"))}]
        # Some rows were scraped while Google was rate-limiting; their "headline" is Google's 429 error page.
        ok_text = not str(r.get("Text quality") or "").startswith("Missing") and not ERROR_PAGE.search(str(r.get("Headline / product") or ""))
        out.setdefault(slug, []).append({
            "creative_id": r["Creative ID"], "format": G_TYPE.get(r.get("Ad type"), r.get("Google format") or "unknown"),
            "ad_type": r.get("Ad type"), "advertiser_name": r.get("Paid by"), "first_shown": iso(r.get("First shown")),
            "last_shown": iso(r.get("Last shown")), "preview_url": r.get("Google Transparency link"),
            "headline": r.get("Headline / product") if ok_text else None, "themes": r.get("Themes"),
            "youtube": yt, "language": yt[0]["language"] if yt else None, "imported": True})
    return out


ERROR_PAGE = re.compile(r"^Error \d{3} \(|That’s an error|That's an error")


def real_lang(v):
    """A language name, or None for the sheets' placeholders ("-", "Unknown", "— no speech —", "— not downloaded —")."""
    v = (v or "").strip()
    return v if v and v[0].isalpha() and v.lower() not in ("unknown", "none", "n/a") else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("owner_email")
    ap.add_argument("--dashboard", default="~/Downloads/AdTrack/client-dashboard")
    ap.add_argument("--google", default="~/Downloads/All_Brands_Google_Ads.xlsx")
    a = ap.parse_args()
    dash = Path(a.dashboard).expanduser()
    intel = json.loads((dash / "regional-data" / "intel.json").read_text())
    profiles = {b["slug"]: b for b in intel["brands"]}

    WEB.mkdir(parents=True, exist_ok=True)
    for slug, (_, _, _, logo) in BRANDS.items():
        src = dash / "lookups" / "avatars" / logo
        if src.exists():
            shutil.copyfile(src, WEB / f"{slug}.jpg")

    pool.open()
    migrate()
    google = google_obs(Path(a.google).expanduser())
    with tx() as c:
        owner = c.execute("SELECT id FROM users WHERE email = %s", (a.owner_email.lower(),)).fetchone()
        if not owner:
            sys.exit(f"No account for {a.owner_email}. Sign up in the app first.")
        cal = [{"date": f["date"], "name": f["label"]} for f in intel["festivals"]]
        ws = c.execute("""INSERT INTO workspaces (slug, name, category, regions, languages, calendar, sources, status, created_by, origin)
                          VALUES (%s, 'GRT · South India jewellers', 'jewellery', %s, %s, %s, '{meta,google,instagram}', 'ready', %s, %s)
                          ON CONFLICT (slug) DO UPDATE SET calendar = EXCLUDED.calendar, origin = EXCLUDED.origin, status = 'ready'
                          RETURNING id""",
                       (SLUG, ["Tamil Nadu", "Kerala", "Karnataka", "Andhra Pradesh", "Telangana"], ["Tamil", "Telugu"],
                        json.dumps(cal), owner["id"],
                        f"Imported from the Schbang dashboard: Meta to {intel['meta_snapshot']}, Google to {intel['crawl']}")).fetchone()
        c.execute("INSERT INTO members (workspace_id, user_id, role) VALUES (%s, %s, 'owner') ON CONFLICT DO NOTHING",
                  (ws["id"], owner["id"]))
        counts = {}
        for slug, (name, site, ig, _) in BRANDS.items():
            p = profiles.get(slug, {})
            prof = {k: p[k] for k in ("archetype", "weak", "beat", "threat") if p.get(k)}
            if p.get("strategy"):
                prof["line"] = p["strategy"].rstrip(".") + "."
            b = c.execute("""INSERT INTO brands (workspace_id, role, name, slug, website, instagram, logo_url, profile)
                             VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                             ON CONFLICT (workspace_id, slug) DO UPDATE SET role = EXCLUDED.role, logo_url = EXCLUDED.logo_url,
                               profile = CASE WHEN brands.profile = '{}' THEN EXCLUDED.profile ELSE brands.profile END
                             RETURNING id""",
                          (ws["id"], "client" if slug == CLIENT else "competitor", name, slug, site, ig,
                           f"/logos/{slug}.jpg", json.dumps(prof))).fetchone()
            c.execute("DELETE FROM observations WHERE brand_id = %s", (b["id"],))
            data = json.loads((dash / "regional-data" / f"{slug}.json").read_text())
            batches = {"meta": [x for x in map(meta_obs, rows(data["meta"])) if x],
                       "instagram": [x for x in map(post_obs, rows(data["posts"])) if x],
                       "google": google.get(slug, [])}
            for src, items in batches.items():
                key = {"meta": "ad_archive_id", "instagram": "post_id", "google": "creative_id"}[src]
                with c.cursor() as cur:
                    cur.executemany("INSERT INTO observations (brand_id, source, external_id, data) VALUES (%s, %s, %s, %s) "
                                    "ON CONFLICT (brand_id, source, external_id) DO UPDATE SET data = EXCLUDED.data",
                                    [(b["id"], src, str(x[key]), json.dumps(x, default=str)) for x in items])
                counts[(slug, src)] = len(items)
        prev = c.execute("SELECT data FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1", (ws["id"],)).fetchone()
        brief = build(c, ws["id"], today=date.fromisoformat(intel["meta_snapshot"]))
        if not (prev and prev["data"].get("bluf_edit")):  # the dashboard's hand-written answer, unless someone edited it since
            brief["bluf_edit"] = intel["bluf"]
            brief["bluf"] = intel["bluf"]
        c.execute("INSERT INTO briefs (workspace_id, data) VALUES (%s, %s)", (ws["id"], json.dumps(brief, default=str)))
    for (slug, src), n in sorted(counts.items()):
        print(f"{slug:18} {src:10} {n:6}")
    print(f"Workspace: /w/{SLUG}  ({len(brief['findings'])} findings)")


if __name__ == "__main__":
    main()

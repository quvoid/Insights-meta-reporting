"""On-demand collection: the research tables the dashboard reads, the YouTube rule, and Google ad text."""
import json
from datetime import date

import httpx

from app import research
from app.collectors import save_observations
from app.collectors.google import text_ad
from app.collectors.youtube import channel_url, judge
from app.db import tx
from tests.conftest import make_user

TODAY = date(2026, 11, 16)


def _brand_ids(slug):
    with tx() as c:
        return {b["slug"]: b["id"] for b in c.execute(
            "SELECT b.slug, b.id FROM brands b JOIN workspaces w ON w.id = b.workspace_id WHERE w.slug = %s", (slug,)).fetchall()}


def _seed(slug):
    ids = _brand_ids(slug)
    a = ids["alpha"]
    with tx() as c:
        save_observations(c, a, "meta", [
            ("1", {"ad_archive_id": "1", "collation_id": "g1", "is_active": True, "start_date": "2026-10-01", "days_running": 46,
                   "display_format": "VIDEO", "body": "Diwali sale: flat 20% off. Use code GLOW20", "platforms": ["facebook", "instagram"],
                   "link_url": "https://alpha.example/products/ring?utm_campaign=diwali", "cta_text": "Shop now", "media": {"media_type": "video"},
                   "snapshot_url": "https://www.facebook.com/ads/library/?id=1"}),
            ("2", {"ad_archive_id": "2", "collation_id": "g1", "is_active": True, "start_date": "2026-10-02", "days_running": 45,
                   "display_format": "VIDEO", "body": "Diwali sale: flat 20% off", "platforms": ["facebook"], "media": {"media_type": "video"},
                   "creator_name": "Star Creator", "snapshot_url": "https://www.facebook.com/ads/library/?id=2"}),
        ])
        save_observations(c, a, "transcript", [
            ("meta:1", {"status": "ok", "language": "Tamil", "original": "தீபாவளி", "english": "Happy Diwali, twenty percent off"}),
            ("yt:vid00000001", {"status": "ok", "language": "Telugu", "original": "x", "english": "Visit our store today"}),
            ("gimg:c4", {"status": "ok", "headline": "Read Off A Picture", "description": "Shop the sale"}),
        ])
        save_observations(c, a, "google", [
            ("c1", {"creative_id": "c1", "format": "text", "kind": "search", "headline": "Gold Rings 20% Off", "description": "Shop now",
                    "landing": "https://alpha.example/rings", "advertiser_name": "Alpha Ltd", "first_shown": "2026-10-01", "last_shown": "2026-11-15"}),
            ("c2", {"creative_id": "c2", "format": "text", "kind": "search", "headline": "Gold Rings 20% Off", "description": "Shop now",
                    "advertiser_name": "Agency X", "first_shown": "2026-09-01", "last_shown": "2026-09-30"}),
            ("c3", {"creative_id": "c3", "format": "video", "youtube_ids": ["vid00000001"], "advertiser_name": "Alpha Ltd",
                    "first_shown": "2026-11-01", "last_shown": "2026-11-14",
                    "youtube": [{"id": "vid00000001", "title": "Diwali film", "views": 1000, "length_s": 30}]}),
            ("c4", {"creative_id": "c4", "format": "text", "media_urls": ["https://x/simgad/1"], "advertiser_name": "Alpha Ltd",
                    "first_shown": "2026-11-01", "last_shown": "2026-11-10"}),
            ("c5", {"creative_id": "c5", "format": "video", "advertiser_name": "Alpha Ltd"}),   # beyond the lookup cap
        ])
        c.execute("UPDATE brands SET detected = detected || %s WHERE id = %s", (json.dumps({"ig_followers": 1137756, "yt_channel": {
            "url": "https://www.youtube.com/@alpha", "name": "ALPHA", "subscribers": 22200, "total_views": 11729273,
            "videos_on_channel": 1089, "joined": "2022-03-29"}}), a))
        vids = [{"id": f"v{i}", "tab": "videos", "views": 100 + i, "title": f"Film {i}", "url": f"https://www.youtube.com/watch?v=v{i}"}
                for i in range(11)] + [{"id": "big", "tab": "videos", "views": 50_000, "title": "Big film", "url": "u"}]
        judge(vids)
        save_observations(c, a, "youtube", [(v["id"], v) for v in vids])
        save_observations(c, a, "instagram", [
            ("p1", {"post_id": "p1", "creator": "maya", "date": "2026-11-01", "url": "https://www.instagram.com/reel/abc/", "views": 9000,
                    "likes": 90, "comments": 10, "boost": "Likely boosted",
                    "creator_profile": {"followers": 20000, "baseline_median_views": 1000, "baseline_like_rate": 0.05, "er_pct": 3.1,
                                        "category": "Artist"}}),
        ])
    return ids


def _rows(t):
    return [dict(zip(t["cols"], r)) for r in t["rows"]]


def test_research_tables_match_the_dashboard_shape(owner, workspace):
    _seed(workspace)
    with tx() as c:
        wid = c.execute("SELECT id FROM workspaces WHERE slug = %s", (workspace,)).fetchone()["id"]
        out = research.build(c, wid, today=TODAY)
    assert {b["slug"] for b in out["brands"]} == {"alpha", "beta", "gamma"}
    d = out["data"]["alpha"]
    meta = _rows(d["meta"])
    assert len(meta) == 2
    # one transcript per creative group is shared with every ad in the group
    assert all(m["Video Transcript (English)"] == "Happy Diwali, twenty percent off" for m in meta)
    first = next(m for m in meta if m["Ad Library Link"].endswith("=1"))
    assert first["Offer %"] == 20 and first["Promo Code"] == "GLOW20" and first["UTM Campaign"] == "diwali"
    assert first["Festival"] == "Diwali / Dhanteras" and first["Landing Page Type"] == "Product Page (PDP)"
    assert first["Spoken Language (video)"] == "Tamil" and first["Status"] == "Active"
    assert [r["Creator Page"] for r in _rows(d["creator_ads"])] == ["Star Creator"]
    # identical search copy is one row with its creatives counted; live = shown in the last 7 days
    s = _rows(d["search"])
    rings = next(r for r in s if r["Headline"] == "Gold Rings 20% Off")
    assert rings["Creatives"] == 2 and rings["Live creatives"] == 1 and rings["First shown"] == "2026-09-01"
    assert any(r["Headline"] == "Read Off A Picture" for r in s), "a text ad read off its picture becomes a search row"
    yt = _rows(d["yt"])
    assert yt[0]["Transcript (English)"] == "Visit our store today" and yt[0]["Spoken language"] == "Telugu"
    mix = _rows(d["g_mix"])[0]
    assert mix["Not analysed (list only)"] == 1 and mix["Video (no YouTube link)"] == 0, "unchecked videos are not 'no link'"
    agencies = {r["Paid by"]: r["Ads"] for r in _rows(d["g_agencies"])}
    assert agencies == {"Alpha Ltd": 4, "Agency X": 1}, "with only 5 ads, 1 is 20%: an account that size is kept"
    ya = _rows(d["ya"])
    assert [r["Campaign Title"] for r in ya] == ["Big film"], "only videos far above the channel's usual"
    bench = dict(zip(d["ya_bench_cols"], d["ya_bench"][0]))
    assert bench["Subscribers"] == 22200 and bench["Total channel views"] == 11729273 and bench["Videos read"] == 12
    assert d["profile"]["youtube_subscribers"] == 22200 and d["profile"]["instagram_followers"] == 1137756
    post = _rows(d["posts"])[0]
    assert post["Boost Verdict"] == "Likely boosted" and post["Views vs Normal (x)"] == 9.0 and post["ER %"] == 0.5
    assert d["creators"][0]["category"] == "Artist" and d["creators"][0]["tier"] == "Micro"
    assert d["creators"][0]["langs"] == ["-"] and isinstance(d["creators"][0]["verdicts"], dict), "fields the brand Creators tab reads"
    assert out["groq"]["vid00000001"]["english"] == "Visit our store today"
    for slug in ("beta", "gamma"):   # brands with nothing collected still get every table, empty
        assert out["data"][slug]["meta"]["rows"] == [] and "cols" in out["data"][slug]["ya"]


def test_research_endpoint_is_members_only(owner, workspace):
    _seed(workspace)
    r = owner.get(f"/api/workspaces/{workspace}/research")
    assert r.status_code == 200 and r.json()["data"]["alpha"]["counts"]["meta"] == 2
    assert make_user("Outsider").get(f"/api/workspaces/{workspace}/research").status_code in (403, 404)


def test_far_above_usual_has_no_absolute_cap():
    # A big channel: typical 3M views. 150K is far BELOW usual and must never be flagged (the old 100K cap did).
    vids = [{"views": 3_000_000 + i} for i in range(10)] + [{"views": 150_000}, {"views": 12_000_000}]
    judge(vids)
    assert not vids[10]["far_above_usual"] and vids[11]["far_above_usual"]
    few = [{"views": 10}, {"views": 10_000}]
    judge(few)
    assert not any(v["far_above_usual"] for v in few), "under 10 videos there is no fair typical to judge against"


def test_channel_url_forms():
    assert channel_url("@brand") == "https://www.youtube.com/@brand"
    assert channel_url("https://www.youtube.com/@brand/videos") == "https://www.youtube.com/@brand"
    assert channel_url("brand") == "https://www.youtube.com/@brand"
    assert channel_url("") is None


def test_google_text_ad_is_read_from_the_preview():
    html = ('<div class="h">Flat 20% Off on VA</div><div>Upgrade your collection this Diwali Open</div><div>-5%</div>'
            '<a href="https://www.googleadservices.com/x?adurl=https%3A%2F%2Fwww.alpha.example%2Fgold.html&amp;nb=9">x</a>')
    client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=html)))
    t = text_ad(client, "https://displayads-formats.googleusercontent.com/ads/preview/content.js?x=1")
    assert t["headline"] == "Flat 20% Off on VA" and t["description"] == "Upgrade your collection this Diwali"
    assert t["landing"] == "https://www.alpha.example/gold.html" and t["kind"] == "shopping" and t["price_cut"] == "5%"


def test_stray_accounts_linking_to_the_site_are_left_out():
    from app.research import stray_accounts
    ads = [{"advertiser_name": "Brand Pvt Ltd"}] * 600 + [{"advertiser_name": "Agency"}] * 12 + [{"advertiser_name": "Some Person"}] * 2
    assert stray_accounts(ads) == {"Some Person"}


def test_instagram_profiles_biggest_creators_first_and_reuses_them(owner, workspace, monkeypatch):
    from app.collectors import instagram
    from app.config import settings
    posts = [{"post_id": f"p{i}", "creator": f"c{i}", "date": "2026-11-01", "views": v, "likes": 10, "comments": 1, "url": "u"}
             for i, v in enumerate([10, 5_000_000, 300, 90_000])]
    asked = []
    monkeypatch.setattr(instagram, "client", lambda: object())
    monkeypatch.setattr(instagram, "brand_collabs", lambda m, h, since: ({"followers": 1, "pk": "9"}, [dict(p) | {"found_on": "brand feed"} for p in posts]))
    monkeypatch.setattr(instagram, "brand_tagged", lambda m, pk, h, since, known: [])
    monkeypatch.setattr(instagram, "creator_profile", lambda m, h: asked.append(h) or {"status": "ok", "followers": 50_000})
    monkeypatch.setattr(instagram.time, "sleep", lambda s: None)
    monkeypatch.setattr(settings, "ig_max_creators", 2)
    alpha = _brand_ids(workspace)["alpha"]
    with tx() as c:
        c.execute("UPDATE brands SET instagram = 'alpha' WHERE id = %s", (alpha,))
        res = instagram.collect_instagram(c, {"brand_id": alpha})
        assert asked == ["c1", "c3"], "the two biggest creators by views are read first"
        assert res["not_looked_up"] == 2
        st = {r["c"]: r["s"] for r in c.execute("SELECT data->>'creator' c, data->'creator_profile'->>'status' s FROM observations "
                                                  "WHERE brand_id = %s AND source = 'instagram'", (alpha,)).fetchall()}
        assert st == {"c0": "not_looked_up", "c1": "ok", "c2": "not_looked_up", "c3": "ok"}
        asked.clear()
        res = instagram.collect_instagram(c, {"brand_id": alpha})
        assert asked == ["c2", "c0"] and res["profiles_reused"] == 2, "recent profiles are reused, the rest are read next"



def test_boost_verdicts_follow_the_skill_rules():
    from app.collectors.instagram import boost_class
    prof = {"baseline_median_views": 10_000, "baseline_like_rate": 0.05, "baseline_comments_per_1000": 2.0}
    post = lambda v, l, c=10, hidden=False: {"views": v, "likes": None if hidden else l, "comments": c, "likes_hidden": hidden}  # noqa: E731
    assert boost_class(post(30_000, 600), prof) == "Likely boosted"            # 3x views, like rate 0.4x
    assert boost_class(post(20_000, 700), prof) == "Possibly boosted"          # 2x views, like rate 0.7x
    assert boost_class(post(1_200_000, 5_000), {**prof, "baseline_median_views": 1_000_000}) == "Possibly boosted"  # 1M+ at 0.42% likes
    assert boost_class(post(25_000, 1_200), prof) == "Organic outperformance"  # 2.5x views, like rate held (0.96x)
    assert boost_class(post(12_000, 600), prof) == "Organic"
    # hidden likes: judged on comments per 1,000 views (normal 2.0), never on a placeholder count
    assert boost_class(post(40_000, None, c=20, hidden=True), prof) == "Likely boosted"        # 4x views, 0.5 per 1,000 = 0.25x
    assert boost_class(post(40_000, None, c=100, hidden=True), prof) == "Organic outperformance"
    assert boost_class(post(5_000, 100), {"baseline_median_views": None}) == "Unknown"


def test_tagged_posts_and_sister_pages(owner, workspace, monkeypatch):
    from app.collectors import instagram
    from app.collectors.instagram import same_brand
    assert same_brand("thangamayilsilver", "thangamayiljewellery") and same_brand("maduraithangamayil", "thangamayiljewellery")
    assert not same_brand("temple_tones_", "thangamayiljewellery") and not same_brand("thangamayiljewellery", "thangamayiljewellery")
    feed = [{"post_id": "f1", "creator": "maya", "date": "2026-11-01", "views": 9000, "likes": 90, "comments": 1, "url": "u", "code": "f1",
             "found_on": "brand feed", "tag_type": "Collab / co-author"},
            {"post_id": "f2", "creator": "alphasilver", "date": "2026-11-01", "views": 100, "likes": 9, "comments": 1, "url": "u", "code": "f2",
             "found_on": "brand feed", "tag_type": "Collab / co-author"}]
    tagged = [{"post_id": "t1", "creator": "ravi", "date": "2026-11-02", "views": 500, "likes": 50, "comments": 2, "url": "u", "code": "t1",
               "found_on": "tagged tab", "tag_type": "Paid partnership label"},
              {"post_id": "t3", "creator": "happy_buyer", "date": "2026-11-02", "views": 80, "likes": 8, "comments": 1, "url": "u", "code": "t3",
               "found_on": "tagged tab", "tag_type": "Caption mentions brand"},
              {"post_id": "t2", "creator": "fan_01", "date": "2026-11-03", "views": 50, "likes": 5, "comments": 0, "url": "u", "code": "t2",
               "found_on": "tagged tab", "tag_type": "Tag only (no mention)"}]
    asked = []
    monkeypatch.setattr(instagram, "client", lambda: object())
    monkeypatch.setattr(instagram, "brand_collabs", lambda m, h, since: ({"followers": 5, "pk": "9"}, [dict(p) for p in feed]))
    monkeypatch.setattr(instagram, "brand_tagged", lambda m, pk, h, since, known: [dict(p) for p in tagged])
    monkeypatch.setattr(instagram, "creator_profile", lambda m, h: asked.append(h) or {"status": "ok", "followers": 20_000})
    monkeypatch.setattr(instagram.time, "sleep", lambda s: None)
    alpha = _brand_ids(workspace)["alpha"]
    with tx() as c:
        c.execute("UPDATE brands SET instagram = 'alphajewellery' WHERE id = %s", (alpha,))
        res = instagram.collect_instagram(c, {"brand_id": alpha})
        assert sorted(asked) == ["maya", "ravi"], "only paid-label / co-author collabs are profiled"
        assert res["tagged"] == 3 and res["tag_only"] == 1 and res["caption_mentions"] == 1 and res["sister_pages"] == 1
        wid = c.execute("SELECT id FROM workspaces WHERE slug = %s", (workspace,)).fetchone()["id"]
        d = research.build(c, wid, today=TODAY)["data"]["alpha"]
    assert sorted(r["creator"] for r in d["creators"]) == ["@maya", "@ravi"]
    found = {r["Creator"]: r["Found On"] for r in _rows(d["posts"])}
    assert found == {"@maya": "Brand feed", "@ravi": "Tagged tab"}
    other = {r["Account"]: r["Account Type"] for r in _rows(d["other_posts"])}
    assert other == {"@alphasilver": "Same brand (branch / sister page)", "@fan_01": "Creator", "@happy_buyer": "Creator"}

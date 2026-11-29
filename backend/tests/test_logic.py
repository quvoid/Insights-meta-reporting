import json
from datetime import date, timedelta

from app.collectors.detect import parse
from app.collectors.google import script_language
from app.collectors.instagram import boost_class, tier
from app.db import tx
from app.intel.build import build


def test_detect_reads_name_logo_and_socials():
    html = """<html><head><title>Alpha Wear | Shop</title><link rel="apple-touch-icon" href="/icon.png">
    <meta property="og:site_name" content="Alpha"></head><body>
    <a href="https://www.instagram.com/p/xyz/">post</a><a href="https://instagram.com/alpha.wear/">ig</a>
    <a href="https://www.facebook.com/sharer.php?u=x">share</a><a href="https://facebook.com/AlphaWear">fb</a></body></html>"""
    d = parse(html, "https://alpha.example")
    assert d == d | {"name": "Alpha", "logo_url": "https://alpha.example/icon.png", "instagram": "alpha.wear", "facebook_page": "AlphaWear"}


def test_script_language():
    assert script_language("தங்க நகை offer") == "Tamil"
    assert script_language("బంగారం") == "Telugu"
    assert script_language("Gold sale") is None


def test_boost_and_tiers():
    prof = {"baseline_median_views": 1000, "baseline_like_rate": 0.05}
    assert boost_class({"views": 5000, "likes": 50}, prof) == "Likely boosted"
    assert boost_class({"views": 5000, "likes": 400}, prof) == "Organic outperformance"   # the skill's label (was "Viral organic")
    assert boost_class({"views": 900, "likes": 40}, prof) == "Organic"
    assert boost_class({"views": 900, "likes": 40}, {}) == "Unknown"
    assert [tier(x) for x in (5_000, 20_000, 60_000, 200_000, 2_000_000, None)] == ["Nano", "Micro", "Mid", "Macro", "Mega", None]


def _seed(workspace, brands_with_ads):
    today = date.today()
    with tx() as c:
        wid = c.execute("SELECT id FROM workspaces WHERE slug = %s", (workspace,)).fetchone()["id"]
        for slug, n in brands_with_ads.items():
            bid = c.execute("SELECT id FROM brands WHERE workspace_id = %s AND slug = %s", (wid, slug)).fetchone()["id"]
            for i in range(n):
                ad = {"ad_archive_id": f"{slug}{i}", "is_active": True, "start_date": (today - timedelta(days=i * 5)).isoformat(),
                      "days_running": i * 5, "media": {"media_type": "video" if i % 2 else "image"}, "cta_type": "SHOP_NOW",
                      "cta_text": "आता खरेदी करा", "creator_name": "Creator" if i % 3 == 0 else None, "body": f"Ad {i}",
                      "snapshot_url": f"https://www.facebook.com/ads/library/?id={slug}{i}"}
                c.execute("INSERT INTO observations (brand_id, source, external_id, data) VALUES (%s, 'meta', %s, %s)",
                          (bid, ad["ad_archive_id"], json.dumps(ad)))
        return c, wid


def test_brief_needs_two_brands_to_compare(workspace):
    with tx() as c:
        _seed(workspace, {"alpha": 30})
        wid = c.execute("SELECT id FROM workspaces WHERE slug = %s", (workspace,)).fetchone()["id"]
        ids = [f["id"] for f in build(c, wid)["findings"]]
    assert "meta-share" not in ids and "meta-pace" not in ids


def test_brief_findings_and_wording(workspace):
    _seed(workspace, {"alpha": 30, "beta": 10})
    with tx() as c:
        wid = c.execute("SELECT id FROM workspaces WHERE slug = %s", (workspace,)).fetchone()["id"]
        b = build(c, wid)
    by = {f["id"]: f for f in b["findings"]}
    assert by["meta-share"]["title"] == "Alpha runs 75% of the live Meta ads in this set"
    assert by["meta-share"]["client_line"] == "Alpha leads on this at 75%."
    assert "Shop now" in by["meta-cta"]["title"]               # cta_type, not the localised cta_text
    assert "खरेदी" not in json.dumps(b, ensure_ascii=False)
    assert by["meta-share"]["note"].startswith("Counts ads, not spend")
    assert b["profiles"]["alpha"]["kpis"]["meta"]["live"] == 30


def test_strategist_edits_survive_rebuilds(owner, workspace):
    _seed(workspace, {"alpha": 30, "beta": 10})
    with tx() as c:
        wid = c.execute("SELECT id FROM workspaces WHERE slug = %s", (workspace,)).fetchone()["id"]
        c.execute("INSERT INTO briefs (workspace_id, data) VALUES (%s, %s)", (wid, json.dumps(build(c, wid))))
    assert owner.patch(f"/api/workspaces/{workspace}/brief/findings/meta-share", json={"action": "Out-launch them."}).status_code == 200
    with tx() as c:
        again = build(c, wid)
    assert next(f for f in again["findings"] if f["id"] == "meta-share")["action"] == "Out-launch them."

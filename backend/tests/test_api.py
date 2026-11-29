from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from tests.conftest import make_user


def test_signup_login_and_duplicates():
    t = make_user("Ana")
    assert t.get("/api/me").json()["email"] == "ana@example.com"
    again = TestClient(app).post("/api/auth/signup", json={"name": "A", "email": "ANA@example.com", "password": "long-enough-pw"})
    assert again.status_code == 409
    bad = TestClient(app).post("/api/auth/login", json={"email": "ana@example.com", "password": "wrong-password"})
    assert bad.status_code == 401 and "incorrect" in bad.json()["detail"]


def test_validation_messages_are_plain():
    r = TestClient(app).post("/api/auth/signup", json={"name": "x", "email": "nope", "password": "short"})
    assert r.status_code == 422
    assert r.json()["detail"] == "Enter a valid email address. Use a password of at least 10 characters"


def test_login_is_rate_limited():
    make_user("Ana")
    c = TestClient(app)
    codes = [c.post("/api/auth/login", json={"email": "ana@example.com", "password": "wrong-password"}).status_code
             for _ in range(10)]
    assert codes[:8] == [401] * 8 and codes[-1] == 429


def test_signup_can_be_closed(monkeypatch):
    monkeypatch.setattr(settings, "signup_open", False)
    r = TestClient(app).post("/api/auth/signup", json={"name": "Z", "email": "z@example.com", "password": "long-enough-pw"})
    assert r.status_code == 403


def test_signed_out_and_outsiders_get_nothing(workspace):
    assert TestClient(app).get(f"/api/workspaces/{workspace}").status_code == 401
    outsider = make_user("Eve")
    for path in ("", "/brief", "/progress", "/members", "/brands/alpha"):
        assert outsider.get(f"/api/workspaces/{workspace}{path}").status_code == 404, path
    assert outsider.put(f"/api/workspaces/{workspace}/setup", json={"category": "beauty"}).status_code == 404
    assert outsider.post(f"/api/workspaces/{workspace}/build").status_code == 404


def test_viewer_cannot_change_anything(owner, workspace):
    viewer = make_user("Vic")
    assert owner.post(f"/api/workspaces/{workspace}/members", json={"email": "vic@example.com", "role": "viewer"}).status_code == 200
    assert viewer.get(f"/api/workspaces/{workspace}").json()["my_role"] == "viewer"
    assert viewer.put(f"/api/workspaces/{workspace}/setup", json={"category": "beauty"}).status_code == 403
    assert viewer.post(f"/api/workspaces/{workspace}/build").status_code == 403
    assert viewer.patch(f"/api/workspaces/{workspace}/brands/alpha/profile", json={"line": "x"}).status_code == 403
    assert viewer.post(f"/api/workspaces/{workspace}/members", json={"email": "owner@example.com", "role": "editor"}).status_code == 403
    # emails are only for the owner
    assert all("email" not in m for m in viewer.get(f"/api/workspaces/{workspace}/members").json())
    assert all("email" in m for m in owner.get(f"/api/workspaces/{workspace}/members").json())


def test_viewer_sees_only_approved_brief(owner, workspace):
    from app.db import tx
    import json
    with tx() as c:
        wid = c.execute("SELECT id FROM workspaces WHERE slug = %s", (workspace,)).fetchone()["id"]
        c.execute("INSERT INTO briefs (workspace_id, data) VALUES (%s, %s)", (wid, json.dumps({"findings": []})))
    viewer = make_user("Vic")
    owner.post(f"/api/workspaces/{workspace}/members", json={"email": "vic@example.com", "role": "viewer"})
    assert viewer.get(f"/api/workspaces/{workspace}/brief").status_code == 404
    assert owner.post(f"/api/workspaces/{workspace}/brief/approve").status_code == 200
    assert viewer.get(f"/api/workspaces/{workspace}/brief").status_code == 200


def test_cross_site_writes_are_blocked(owner, workspace):
    r = owner.put(f"/api/workspaces/{workspace}/setup", json={"category": "beauty"},
                  headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    ok = owner.put(f"/api/workspaces/{workspace}/setup", json={"category": "beauty"},
                   headers={"Origin": "http://localhost:5190"})
    assert ok.status_code == 200


def test_security_headers(owner):
    h = owner.get("/api/me").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"


def test_setup_validation(owner, workspace):
    too_many = [{"name": f"B{i}"} for i in range(settings.max_competitors + 1)]
    assert owner.put(f"/api/workspaces/{workspace}/setup", json={"competitors": too_many}).status_code == 422
    assert owner.put(f"/api/workspaces/{workspace}/setup", json={"category": "nope"}).status_code == 422
    assert owner.put(f"/api/workspaces/{workspace}/setup", json={"sources": ["tiktok"]}).status_code == 422
    names = [b["name"] for b in owner.get(f"/api/workspaces/{workspace}").json()["brands"]]
    assert sorted(names) == ["Alpha", "Beta", "Gamma"]


def test_build_needs_competitors_and_blocks_double_runs(owner):
    slug = owner.post("/api/workspaces", json={"name": "Solo"}).json()["slug"]
    owner.put(f"/api/workspaces/{slug}/setup", json={"client": {"name": "Only"}})
    assert owner.post(f"/api/workspaces/{slug}/build").status_code == 422
    owner.put(f"/api/workspaces/{slug}/setup", json={"competitors": [{"name": "Rival"}]})
    assert owner.post(f"/api/workspaces/{slug}/build").status_code == 200
    assert owner.post(f"/api/workspaces/{slug}/build").status_code == 409


def test_profile_edit_and_rows(owner, workspace):
    r = owner.patch(f"/api/workspaces/{workspace}/brands/beta/profile", json={"line": "  Discount-led.  ", "weak": ["a", " ", "b"]})
    assert r.json() == {"line": "Discount-led.", "weak": ["a", "b"]}
    assert owner.patch(f"/api/workspaces/{workspace}/brands/beta/profile", json={"weak": []}).json() == {"line": "Discount-led."}
    rows = owner.get(f"/api/workspaces/{workspace}/brands/beta/rows?source=meta&q=%27%20OR%201=1--").json()
    assert rows["total"] == 0
    assert owner.get(f"/api/workspaces/{workspace}/brands/beta/rows?source=x").status_code == 422
    assert owner.get(f"/api/workspaces/{workspace}/brands/nobody").status_code == 404


def test_session_is_null_when_signed_out():
    r = TestClient(app).get("/api/session")
    assert r.status_code == 200 and r.json() == {"user": None}
    assert make_user("Sam").get("/api/session").json()["user"]["email"] == "sam@example.com"


def test_csv_export(owner, workspace):
    from app.db import tx
    with tx() as c:
        bid = c.execute("SELECT b.id FROM brands b JOIN workspaces w ON w.id = b.workspace_id WHERE w.slug = %s AND b.slug = 'beta'",
                        (workspace,)).fetchone()["id"]
        c.execute("INSERT INTO observations (brand_id, source, external_id, data) VALUES (%s, 'meta', 'x1', %s)",
                  (bid, '{"start_date": "2026-11-01", "is_active": true, "body": "=HYPERLINK(1) பொன்", "snapshot_url": "https://example.com/a"}'))
    r = owner.get(f"/api/workspaces/{workspace}/brands/beta/rows.csv?source=meta")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert 'filename="' in r.headers["content-disposition"]
    text = r.content.decode("utf-8-sig")
    lines = text.strip().splitlines()
    assert lines[0].startswith("Started,Live,Days") and lines[0].endswith(",Link")
    assert "'=HYPERLINK(1) பொன்" in lines[1]  # formula escaped, Tamil kept
    assert owner.get(f"/api/workspaces/{workspace}/brief.csv").status_code == 404  # nothing built yet
    assert make_user("Eve").get(f"/api/workspaces/{workspace}/brands/beta/rows.csv?source=meta").status_code in (403, 404)


def test_slides_export(owner, workspace):
    import json as _json
    from app.db import tx
    assert owner.get(f"/api/workspaces/{workspace}/brief.pptx").status_code == 404  # no brief yet
    brief = {"bluf": "Beta leads.", "as_of": "2026-11-07", "brands": [{"name": "Alpha", "slug": "alpha", "role": "client"},
             {"name": "Beta", "slug": "beta", "role": "competitor"}], "profiles": {},
             "findings": [{"id": "x", "title": "Beta runs 60% of live ads", "evidence": "6 of 10.", "client_line": "Alpha: 40%.",
                           "action": "", "confidence": "high", "source": "Meta Ad Library", "note": "Counts ads, not spend.",
                           "chart": {"type": "bars", "rows": [{"slug": "beta", "value": 60}, {"slug": "alpha", "value": 40}]}}]}
    with tx() as c:
        c.execute("INSERT INTO briefs (workspace_id, data) SELECT id, %s FROM workspaces WHERE slug = %s", (_json.dumps(brief), workspace))
    r = owner.get(f"/api/workspaces/{workspace}/brief.pptx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    from pptx import Presentation
    import io
    deck = Presentation(io.BytesIO(r.content))
    assert len(deck.slides) == 7  # title, answer, 1 finding, 2 profile slides (3 brands, 2 per slide), opportunities, method
    assert make_user("Mallory").get(f"/api/workspaces/{workspace}/brief.pptx").status_code in (403, 404)


def test_origin_check_allows_own_host_only():
    c = TestClient(app)
    ok = c.post("/api/auth/login", json={"email": "x@example.com", "password": "wrongpassword1"},
                headers={"Origin": "https://demo.trycloudflare.com", "Host": "demo.trycloudflare.com"})
    assert ok.status_code != 403  # same address as the page: allowed (fails later on the bad password)
    bad = c.post("/api/auth/login", json={"email": "x@example.com", "password": "wrongpassword1"},
                 headers={"Origin": "https://evil.example", "Host": "demo.trycloudflare.com"})
    assert bad.status_code == 403

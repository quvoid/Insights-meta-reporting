"""HTTP API. Run: `uv run uvicorn app.main:app --port 8020`."""
import csv
import io
import json
import re
import secrets
from contextlib import asynccontextmanager

import httpx
from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field, field_validator

from . import auth, jobqueue, research
from .collectors import SOURCE_INFO, detect
from .collectors.detect import normalise_url
from .config import settings
from .db import migrate, pool, tx
from .intel.presets import LANGUAGES_IN, PRESETS, REGIONS_IN


@asynccontextmanager
async def lifespan(_):
    pool.open()
    migrate()
    yield
    pool.close()


app = FastAPI(title="RivalBrief", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")


SECURITY_HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                    "Referrer-Policy": "strict-origin-when-cross-origin", "Cache-Control": "no-store",
                    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'"}


@app.middleware("http")
async def guard(request: Request, call_next):
    # Cookie auth + a state-changing request from another site = CSRF. Browsers always send Origin on these.
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        allowed = {o.strip() for o in settings.allowed_origins.split(",") if o.strip()}
        # The page's own address is always allowed (e.g. a public tunnel link); other sites are not.
        own = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
        same_site = origin and origin.split("://", 1)[-1] == own
        if origin and origin not in allowed and not same_site:
            return JSONResponse({"detail": "Request blocked: it came from another site"}, status_code=403)
    resp = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        resp.headers.setdefault(k, v)
    return resp


def limit(key: str, max_hits: int, window_s: int):
    """Fixed-window limit shared across workers. Raises 429 once `key` exceeds max_hits in the window."""
    with tx() as c:
        hits = c.execute("""INSERT INTO rate_limits (key, window_start) VALUES (%s, to_timestamp(floor(extract(epoch FROM now()) / %s) * %s))
                            ON CONFLICT (key, window_start) DO UPDATE SET hits = rate_limits.hits + 1 RETURNING hits""",
                         (key, window_s, window_s)).fetchone()["hits"]
        if hits == 1:
            c.execute("DELETE FROM rate_limits WHERE window_start < now() - interval '1 day'")
    if hits > max_hits:
        raise HTTPException(429, f"Too many attempts. Wait {window_s // 60 or 1} minute{'s' if window_s >= 120 else ''} and try again")


def client_ip(request: Request) -> str:
    # Behind a Cloudflare tunnel, Cloudflare sets CF-Connecting-IP and overwrites any value a visitor sends.
    # X-Forwarded-For is only trusted from the local proxy; anyone can write that header themselves.
    cf = request.headers.get("cf-connecting-ip", "").strip()
    if cf:
        return cf
    peer = request.client.host if request.client else "?"
    if peer in ("127.0.0.1", "::1"):
        return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or peer
    return peer


FIELD_MSG = {"email": "Enter a valid email address", "password": "Use a password of at least 10 characters",
             "name": "Enter a name", "website": "Enter a website such as brand.com"}


@app.exception_handler(RequestValidationError)
async def friendly_validation(_req: Request, exc: RequestValidationError):
    msgs = []
    for e in exc.errors():
        field = next((str(p) for p in reversed(e["loc"]) if isinstance(p, str)), "")
        m = FIELD_MSG.get(field) or str(e.get("msg", "Check this field")).removeprefix("Value error, ")
        if m not in msgs:
            msgs.append(m)
    return JSONResponse({"detail": ". ".join(msgs)}, status_code=422)


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "brand"


# ---------- auth ----------
class Signup(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)

    @field_validator("email")
    @classmethod
    def lower(cls, v):
        return v.lower()


class Login(BaseModel):
    email: EmailStr
    password: str

    @field_validator("email")
    @classmethod
    def lower(cls, v):
        return v.lower()


@app.post("/api/auth/signup")
def signup(body: Signup, resp: Response, request: Request):
    limit(f"signup:{client_ip(request)}", 5, 3600)
    if not settings.signup_open:
        raise HTTPException(403, "Sign-up is closed. Ask a workspace owner to invite you")
    allowed = [d.strip().lower() for d in settings.signup_domains.split(",") if d.strip()]
    if allowed and body.email.split("@")[1].lower() not in allowed:
        raise HTTPException(403, "Sign-up is limited to approved company email domains")
    with tx() as c:
        if c.execute("SELECT 1 FROM users WHERE email = %s", (body.email,)).fetchone():
            raise HTTPException(409, "An account with this email already exists")
        u = c.execute("INSERT INTO users (email, name, pw_hash) VALUES (%s, %s, %s) RETURNING id, email, name",
                      (body.email, body.name.strip(), auth.hash_pw(body.password))).fetchone()
    auth.start_session(resp, u["id"])
    return u


@app.post("/api/auth/login")
def login(body: Login, resp: Response, request: Request):
    limit(f"login:{client_ip(request)}", 20, 900)
    limit(f"login:{body.email}", 8, 900)
    with tx() as c:
        u = c.execute("SELECT * FROM users WHERE email = %s", (body.email,)).fetchone()
    if not u or not auth.check_pw(u["pw_hash"], body.password):
        raise HTTPException(401, "Email or password is incorrect")
    auth.start_session(resp, u["id"])
    return {"id": u["id"], "email": u["email"], "name": u["name"]}


@app.post("/api/auth/logout")
def logout(resp: Response, rb_session: str | None = Cookie(default=None)):
    auth.end_session(resp, rb_session)
    return {"ok": True}


@app.get("/api/session")
def session(rb_session: str | None = Cookie(default=None)):
    """Who is signed in, or null. 200 either way, so a signed-out visit isn't logged as an error."""
    try:
        user = auth.current_user(rb_session)
    except HTTPException:
        return {"user": None}
    return {"user": me(user)}


@app.get("/api/me")
def me(user=Depends(auth.current_user)):
    with tx() as c:
        ws = c.execute("SELECT w.slug, w.name, w.status, m.role, "
                       "(SELECT b.logo_url FROM brands b WHERE b.workspace_id = w.id AND b.role = 'client' LIMIT 1) AS logo_url "
                       "FROM workspaces w JOIN members m ON m.workspace_id = w.id "
                       "WHERE m.user_id = %s ORDER BY w.created_at DESC", (user["id"],)).fetchall()
    return {**user, "workspaces": ws}


# ---------- onboarding ----------
@app.get("/api/options")
def options():
    return {"categories": [{"id": k, "label": v["label"], "calendar": v["calendar"]} for k, v in PRESETS.items()],
            "regions": REGIONS_IN, "languages": LANGUAGES_IN, "sources": SOURCE_INFO,
            "max_competitors": settings.max_competitors}


class DetectIn(BaseModel):
    website: str


@app.post("/api/detect")
def detect_now(body: DetectIn, user=Depends(auth.current_user)):
    limit(f"detect:{user['id']}", 30, 600)
    try:
        return detect(body.website)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except httpx.HTTPError:
        # Not fatal: the user can still fill the fields by hand.
        return {"website": normalise_url(body.website), "error": "We couldn't read that site. Fill the details below."}


class WorkspaceIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@app.post("/api/workspaces")
def create_workspace(body: WorkspaceIn, user=Depends(auth.current_user)):
    slug = f"{slugify(body.name)}-{secrets.token_hex(2)}"
    with tx() as c:
        ws = c.execute("INSERT INTO workspaces (slug, name, created_by) VALUES (%s, %s, %s) RETURNING slug",
                       (slug, body.name.strip(), user["id"])).fetchone()
        c.execute("INSERT INTO members (workspace_id, user_id, role) SELECT id, %s, 'owner' FROM workspaces WHERE slug = %s",
                  (user["id"], slug))
    return ws


class BrandIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    website: str | None = None
    instagram: str | None = None
    facebook_page: str | None = None
    youtube: str | None = None
    google_names: list[str] = []
    logo_url: str | None = None

    @field_validator("instagram")
    @classmethod
    def strip_at(cls, v):
        return v.strip().lstrip("@") or None if v else None


class Setup(BaseModel):
    category: str | None = None
    countries: list[str] | None = None
    regions: list[str] | None = None
    languages: list[str] | None = None
    calendar: list[dict] | None = None
    sources: list[str] | None = None
    client: BrandIn | None = None
    competitors: list[BrandIn] | None = None


def _upsert_brand(c, ws_id: int, role: str, b: BrandIn) -> None:
    website = normalise_url(b.website) if b.website else None
    c.execute("""INSERT INTO brands (workspace_id, role, name, slug, website, instagram, facebook_page, youtube, google_names, logo_url)
                 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                 ON CONFLICT (workspace_id, slug) DO UPDATE SET role = EXCLUDED.role, name = EXCLUDED.name,
                   website = EXCLUDED.website, instagram = EXCLUDED.instagram, facebook_page = EXCLUDED.facebook_page,
                   youtube = EXCLUDED.youtube, google_names = EXCLUDED.google_names, logo_url = EXCLUDED.logo_url""",
              (ws_id, role, b.name.strip(), slugify(b.name), website, b.instagram, b.facebook_page, (b.youtube or "").strip() or None,
               b.google_names or [b.name.strip()], b.logo_url))


@app.put("/api/workspaces/{slug}/setup")
def save_setup(body: Setup, ws=Depends(auth.member_of)):
    if ws["my_role"] == "viewer":
        raise HTTPException(403, "Viewers can't change setup")
    if body.category and body.category not in PRESETS:
        raise HTTPException(422, "Unknown category")
    if body.sources and set(body.sources) - set(SOURCE_INFO):
        raise HTTPException(422, "Unknown source")
    if body.competitors is not None and len(body.competitors) > settings.max_competitors:
        raise HTTPException(422, f"Up to {settings.max_competitors} competitors")
    with tx() as c:
        cols = {k: v for k, v in body.model_dump(include={"category", "countries", "regions", "languages", "sources"}).items()
                if v is not None}
        if body.calendar is not None:
            cols["calendar"] = json.dumps(body.calendar)
        if body.category and body.calendar is None:
            cols["calendar"] = json.dumps(PRESETS[body.category]["calendar"])
        if cols:
            c.execute(f"UPDATE workspaces SET {', '.join(f'{k} = %s' for k in cols)} WHERE id = %s",
                      (*cols.values(), ws["id"]))
        if body.client:
            c.execute("DELETE FROM brands WHERE workspace_id = %s AND role = 'client' AND slug <> %s",
                      (ws["id"], slugify(body.client.name)))
            _upsert_brand(c, ws["id"], "client", body.client)
        if body.competitors is not None:
            keep = [slugify(b.name) for b in body.competitors]
            c.execute("DELETE FROM brands WHERE workspace_id = %s AND role = 'competitor' AND NOT slug = ANY(%s)",
                      (ws["id"], keep))
            for b in body.competitors:
                _upsert_brand(c, ws["id"], "competitor", b)
        fresh = c.execute("SELECT * FROM workspaces WHERE id = %s", (ws["id"],)).fetchone()
    return workspace(fresh | {"my_role": ws["my_role"]})


@app.get("/api/workspaces/{slug}")
def workspace(ws=Depends(auth.member_of)):
    with tx() as c:
        brands = c.execute("SELECT id, role, name, slug, website, instagram, facebook_page, youtube, google_names, logo_url, "
                           "detected->>'youtube' AS youtube_found FROM brands WHERE workspace_id = %s ORDER BY role, name",
                           (ws["id"],)).fetchall()
    return {k: ws[k] for k in ("slug", "name", "category", "countries", "regions", "languages", "calendar",
                               "sources", "status", "my_role")} | {"brands": brands}


class MemberIn(BaseModel):
    email: EmailStr
    role: str = Field(pattern="^(editor|viewer)$")


@app.get("/api/workspaces/{slug}/members")
def members(ws=Depends(auth.member_of)):
    with tx() as c:
        rows = c.execute("SELECT u.email, u.name, m.role FROM members m JOIN users u ON u.id = m.user_id "
                         "WHERE m.workspace_id = %s ORDER BY m.role, u.name", (ws["id"],)).fetchall()
    if ws["my_role"] != "owner":          # only the owner needs teammates' email addresses
        for r in rows:
            r.pop("email")
    return rows


@app.post("/api/workspaces/{slug}/members")
def add_member(body: MemberIn, ws=Depends(auth.member_of)):
    if ws["my_role"] != "owner":
        raise HTTPException(403, "Only the owner can share this workspace")
    with tx() as c:
        u = c.execute("SELECT id FROM users WHERE email = %s", (body.email.lower(),)).fetchone()
        if not u:
            raise HTTPException(404, "No account with that email. Ask them to sign up first")
        c.execute("INSERT INTO members (workspace_id, user_id, role) VALUES (%s, %s, %s) "
                  "ON CONFLICT (workspace_id, user_id) DO UPDATE SET role = EXCLUDED.role WHERE members.role <> 'owner'",
                  (ws["id"], u["id"], body.role))
    return members(ws)


@app.delete("/api/workspaces/{slug}/members/{email}")
def remove_member(email: str, ws=Depends(auth.member_of)):
    if ws["my_role"] != "owner":
        raise HTTPException(403, "Only the owner can change sharing")
    with tx() as c:
        c.execute("DELETE FROM members m USING users u WHERE m.user_id = u.id AND m.workspace_id = %s "
                  "AND u.email = %s AND m.role <> 'owner'", (ws["id"], email.lower()))
    return members(ws)


@app.post("/api/workspaces/{slug}/build")
def start_build(ws=Depends(auth.member_of)):
    with tx() as c:
        brands = c.execute("SELECT id FROM brands WHERE workspace_id = %s", (ws["id"],)).fetchall()
        has_client = c.execute("SELECT 1 FROM brands WHERE workspace_id = %s AND role = 'client'", (ws["id"],)).fetchone()
        if not has_client or len(brands) < 2:
            raise HTTPException(422, "Add your brand and at least one competitor first")
        if ws["my_role"] == "viewer":
            raise HTTPException(403, "Viewers can't start collection")
        if c.execute("SELECT 1 FROM jobs WHERE workspace_id = %s AND status IN ('queued','running')", (ws["id"],)).fetchone():
            raise HTTPException(409, "A build is already running")
        for b in brands:
            jobqueue.enqueue(c, "detect_brand", ws["id"], b["id"])
            for src in ws["sources"]:
                jobqueue.enqueue(c, f"collect:{src}", ws["id"], b["id"])
        jobqueue.enqueue(c, "build_brief", ws["id"], delay_s=5)
        c.execute("UPDATE workspaces SET status = 'building' WHERE id = %s", (ws["id"],))
    return {"ok": True}


@app.get("/api/workspaces/{slug}/progress")
def progress(ws=Depends(auth.member_of)):
    with tx() as c:
        rows = c.execute("""SELECT DISTINCT ON (j.brand_id, j.kind) j.kind, j.status, j.error, j.result, j.run_after, b.slug AS brand
                            FROM jobs j LEFT JOIN brands b ON b.id = j.brand_id
                            WHERE j.workspace_id = %s ORDER BY j.brand_id, j.kind, j.id DESC""", (ws["id"],)).fetchall()
        status = c.execute("SELECT status FROM workspaces WHERE id = %s", (ws["id"],)).fetchone()["status"]
    for r in rows:
        if r["error"]:
            r["error"] = r["error"].splitlines()[0]
    return {"status": status, "jobs": rows}


@app.get("/api/workspaces/{slug}/brief")
def brief(ws=Depends(auth.member_of)):
    with tx() as c:
        b = c.execute("SELECT id, data, status, created_at FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1",
                      (ws["id"],)).fetchone()
    if not b or (ws["my_role"] == "viewer" and b["status"] != "approved"):
        raise HTTPException(404, "No brief yet")
    return b


class FindingEdit(BaseModel):
    action: str = Field(max_length=1200)


@app.patch("/api/workspaces/{slug}/brief/findings/{fid}")
def edit_finding(fid: str, body: FindingEdit, ws=Depends(auth.member_of)):
    if ws["my_role"] == "viewer":
        raise HTTPException(403, "Viewers can't edit")
    with tx() as c:
        b = c.execute("SELECT id, data FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1 FOR UPDATE",
                      (ws["id"],)).fetchone()
        if not b:
            raise HTTPException(404, "No brief yet")
        f = next((f for f in b["data"]["findings"] if f["id"] == fid), None)
        if not f:
            raise HTTPException(404, "Finding not found")
        f["action"] = body.action.strip()
        c.execute("UPDATE briefs SET data = %s, status = 'draft', approved_by = NULL WHERE id = %s",
                  (json.dumps(b["data"]), b["id"]))
    return f


class BlufEdit(BaseModel):
    bluf: str = Field(max_length=2000)


@app.patch("/api/workspaces/{slug}/brief/bluf")
def edit_bluf(body: BlufEdit, ws=Depends(auth.member_of)):
    if ws["my_role"] == "viewer":
        raise HTTPException(403, "Viewers can't edit")
    with tx() as c:
        b = c.execute("SELECT id, data FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1 FOR UPDATE",
                      (ws["id"],)).fetchone()
        if not b:
            raise HTTPException(404, "No brief yet")
        text = body.bluf.strip()
        b["data"]["bluf_edit"] = text or None
        b["data"]["bluf"] = text or b["data"].get("bluf_auto", "")
        c.execute("UPDATE briefs SET data = %s, status = 'draft', approved_by = NULL WHERE id = %s",
                  (json.dumps(b["data"]), b["id"]))
    return {"bluf": b["data"]["bluf"]}


@app.post("/api/workspaces/{slug}/brief/approve")
def approve(ws=Depends(auth.member_of), user=Depends(auth.current_user)):
    if ws["my_role"] != "owner":
        raise HTTPException(403, "Only the workspace owner can approve")
    with tx() as c:
        n = c.execute("UPDATE briefs SET status = 'approved', approved_by = %s WHERE id = "
                      "(SELECT id FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1)",
                      (user["id"], ws["id"])).rowcount
    if not n:
        raise HTTPException(404, "No brief yet")
    return {"ok": True}


# ---------- brand pages ----------
TABLES = {
    "meta": {"cols": [("start_date", "Started"), ("is_active", "Live"), ("days_running", "Days"), ("format", "Format"),
                      ("creator_name", "Creator"), ("cta", "Button"), ("text", "Opening line"), ("language", "Language")],
             "search": ("body", "title", "hook", "creator_name"), "link": "snapshot_url", "date": "start_date"},
    "google": {"cols": [("first_shown", "First shown"), ("last_shown", "Last shown"), ("format", "Format"),
                        ("advertiser_name", "Paid by"), ("text", "Headline or video"), ("views", "Views"), ("language", "Language")],
               "search": ("headline", "advertiser_name"), "link": "preview_url", "date": "first_shown"},
    "instagram": {"cols": [("date", "Posted"), ("creator", "Creator"), ("tier", "Size"), ("views", "Views"), ("likes", "Likes"),
                           ("boost", "Verdict"), ("text", "Caption")],
                  "search": ("creator", "caption"), "link": "url", "date": "date"},
}


def _row(src: str, x: dict) -> dict:
    if src == "meta":
        x["format"] = x.get("format_label") or (x.get("media") or {}).get("media_type")
        x["cta"] = (x.get("cta_type") or "").replace("_", " ").capitalize() or None
        x["text"] = ((x.get("hook") or x.get("body") or x.get("title") or "").strip().split("\n")[0])[:160]
    elif src == "google":
        y = (x.get("youtube") or [{}])[0]
        x["text"] = (y.get("title") or x.get("headline") or "")[:160]
        x["views"] = y.get("views")
    else:
        x["text"] = (x.get("caption") or "")[:160]
    return {k: x.get(k) for k, _ in TABLES[src]["cols"]} | {"link": x.get(TABLES[src]["link"])}


def _brand(c, ws_id: int, brand: str):
    b = c.execute("SELECT id, role, name, slug, website, instagram, logo_url, profile FROM brands "
                  "WHERE workspace_id = %s AND slug = %s", (ws_id, brand)).fetchone()
    if not b:
        raise HTTPException(404, "Brand not found in this workspace")
    return b


@app.get("/api/workspaces/{slug}/brands/{brand}")
def brand_page(brand: str, ws=Depends(auth.member_of)):
    with tx() as c:
        b = _brand(c, ws["id"], brand)
        counts = {r["source"]: r["n"] for r in c.execute(
            "SELECT source, count(*) AS n FROM observations WHERE brand_id = %s GROUP BY source", (b["id"],))}
        br = c.execute("SELECT data FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1", (ws["id"],)).fetchone()
    data = (br or {}).get("data") or {}
    return {"brand": b, "counts": counts, "profile": (data.get("profiles") or {}).get(brand, {}),
            "moves": [m for m in data.get("moves", []) if m["brand"] == brand], "months": data.get("months", []),
            "calendar": data.get("calendar", []), "as_of": data.get("as_of"), "origin": data.get("origin")}


class ProfileIn(BaseModel):
    line: str | None = Field(default=None, max_length=300)
    weak: list[str] | None = Field(default=None, max_length=8)
    beat: list[str] | None = Field(default=None, max_length=8)


@app.patch("/api/workspaces/{slug}/brands/{brand}/profile")
def edit_profile(brand: str, body: ProfileIn, ws=Depends(auth.member_of)):
    if ws["my_role"] == "viewer":
        raise HTTPException(403, "Viewers can't edit")
    with tx() as c:
        b = _brand(c, ws["id"], brand)
        prof = dict(b["profile"])
        for k, v in body.model_dump(exclude_none=True).items():
            v = [x.strip()[:200] for x in v if x.strip()] if isinstance(v, list) else v.strip()
            if v:
                prof[k] = v
            else:
                prof.pop(k, None)
        c.execute("UPDATE brands SET profile = %s WHERE id = %s", (json.dumps(prof), b["id"]))
    return prof


def _rows_query(c, ws, brand: str, source: str, q: str, live: bool):
    """WHERE clause and args for one brand's rows in one source, shared by the table and its CSV export."""
    if source not in TABLES:
        raise HTTPException(422, "Unknown source")
    t = TABLES[source]
    b = _brand(c, ws["id"], brand)
    where, args = ["brand_id = %s", "source = %s"], [b["id"], source]
    if q.strip():
        where.append("(" + " OR ".join(f"data->>'{f}' ILIKE %s" for f in t["search"]) + ")")
        args += [f"%{q.strip()[:80]}%"] * len(t["search"])
    if live and source == "meta":
        where.append("(data->>'is_active')::boolean")
    return t, b, " AND ".join(where), args


@app.get("/api/workspaces/{slug}/brands/{brand}/rows")
def brand_rows(brand: str, source: str, q: str = "", live: bool = False, page: int = 0, ws=Depends(auth.member_of)):
    with tx() as c:
        t, _, sql, args = _rows_query(c, ws, brand, source, q, live)
        total = c.execute(f"SELECT count(*) FROM observations WHERE {sql}", args).fetchone()["count"]
        rows = c.execute(f"SELECT data FROM observations WHERE {sql} ORDER BY data->>'{t['date']}' DESC NULLS LAST, id "
                         "LIMIT 50 OFFSET %s", (*args, max(page, 0) * 50)).fetchall()
    return {"cols": [{"key": k, "label": l} for k, l in t["cols"]], "total": total, "page": page,
            "rows": [_row(source, r["data"]) for r in rows]}


CSV_CAP = 20_000


def _cell(v) -> str:
    """One CSV cell. Lists are joined, and text a spreadsheet would run as a formula is escaped."""
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        v = "; ".join(str(x) for x in v)
    v = str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _csv(filename: str, header: list[str], rows) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        w.writerow([_cell(x) for x in r])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",  # BOM so Excel reads ₹ and Tamil
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/workspaces/{slug}/brands/{brand}/rows.csv")
def brand_rows_csv(brand: str, source: str, q: str = "", live: bool = False, ws=Depends(auth.member_of)):
    with tx() as c:
        t, b, sql, args = _rows_query(c, ws, brand, source, q, live)
        rows = c.execute(f"SELECT data FROM observations WHERE {sql} ORDER BY data->>'{t['date']}' DESC NULLS LAST, id "
                         "LIMIT %s", (*args, CSV_CAP)).fetchall()
    out = [_row(source, r["data"]) for r in rows]
    return _csv(f"{ws['slug']}-{b['slug']}-{source}.csv", [l for _, l in t["cols"]] + ["Link"],
                ([r.get(k) for k, _ in t["cols"]] + [r.get("link")] for r in out))


@app.get("/api/workspaces/{slug}/brief.csv")
def brief_csv(ws=Depends(auth.member_of)):
    with tx() as c:
        b = c.execute("SELECT data FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1", (ws["id"],)).fetchone()
    if not b:
        raise HTTPException(404, "No brief yet")
    f = b["data"].get("findings", [])
    return _csv(f"{ws['slug']}-brief.csv", ["Finding", "For the client", "What we'd do", "Confidence", "Source", "Based on"],
                ([x.get("title"), x.get("client_line"), x.get("action"), x.get("confidence"), x.get("source"), x.get("sample")] for x in f))


@app.get("/api/workspaces/{slug}/brief.pptx")
def brief_pptx(ws=Depends(auth.member_of)):
    from app.slides import build_deck  # python-pptx loads only when someone exports
    with tx() as c:
        b = c.execute("SELECT data FROM briefs WHERE workspace_id = %s ORDER BY id DESC LIMIT 1", (ws["id"],)).fetchone()
        brands = c.execute("SELECT name, slug, role, profile FROM brands WHERE workspace_id = %s ORDER BY role, name", (ws["id"],)).fetchall()
    if not b:
        raise HTTPException(404, "No brief yet")
    return Response(build_deck(ws, b["data"], brands),
                    media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    headers={"Content-Disposition": f'attachment; filename="{ws["slug"]}-brief.pptx"'})


_research_cache: dict[int, tuple[tuple, dict]] = {}


@app.get("/api/workspaces/{slug}/research")
def research_tables(ws=Depends(auth.member_of)):
    """Every research table the dashboard pages read, for every brand in the workspace, built from what the
    collectors stored. Cached until the workspace's data changes (new or updated observations)."""
    with tx() as c:
        stamp = c.execute("""SELECT count(*) AS n, max(o.seen_at) AS at FROM observations o JOIN brands b ON b.id = o.brand_id
                             WHERE b.workspace_id = %s""", (ws["id"],)).fetchone()
        brand_stamp = c.execute("SELECT string_agg(slug || coalesce(youtube, ''), ',' ORDER BY id) AS s FROM brands WHERE workspace_id = %s",
                                (ws["id"],)).fetchone()["s"]
        key = (stamp["n"], stamp["at"], brand_stamp)
        hit = _research_cache.get(ws["id"])
        if hit and hit[0] == key:
            return hit[1]
        out = research.build(c, ws["id"]) | {"workspace": {"slug": ws["slug"], "name": ws["name"], "status": ws["status"]}}
    if len(_research_cache) > 50:
        _research_cache.clear()
    _research_cache[ws["id"]] = (key, out)
    return out


@app.get("/api/health")
def health():
    with tx() as c:
        c.execute("SELECT 1")
    return {"ok": True}

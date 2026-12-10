"""Production entry point: one server for the public site, the app and the API.

    uv run uvicorn app.gateway:app --host 127.0.0.1 --port 8080 --workers 4

Routes, in order:
    /api/*                         the FastAPI app (app.main)
    /logos/*                       brand logos
    /, /features…, /legal…, …      the public site (Astro build)
    /assets/*                      the app's hashed JS/CSS (cached for a year)
    data files and media           the dashboard's data (data.js, media/, lookups/, regional-data/…), signed-in only
    everything else                the app (index.html; React Router takes it from there)

On EC2, Caddy sits in front for HTTPS; this file still decides what is served where.
"""
import hashlib
import os
import re
import time
from http.cookies import SimpleCookie
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, PlainTextResponse
from starlette.types import Receive, Scope, Send

from app.auth import COOKIE
from app.db import tx
from app.main import app as api

HOME = Path.home()
SITE = Path(os.environ.get("RB_SITE_DIR", HOME / "Desktop/rivalbrief/site/dist")).resolve()
APP = Path(os.environ.get("RB_APP_DIR", HOME / "Desktop/rivalbrief/dashboard/build")).resolve()
DATA = Path(os.environ.get("RB_DATA_DIR", HOME / "Desktop/rivalbrief/dashboard")).resolve()
LOGOS = Path(os.environ.get("RB_LOGOS_DIR", HOME / "Desktop/rivalbrief/frontend/public/logos")).resolve()

PUBLIC = re.compile(r"^/($|features(/|$)|legal(/|$)|_astro/|robots\.txt$|sitemap[^/]*\.xml$|favicon\.svg$)")
DATA_FILES = {"/data.js", "/ig.js", "/insights.js", "/summary.js", "/regional.js"}
DATA_DIRS = ("/media/", "/lookups/", "/regional-data/", "/raw-transcripts/", "/transcripts/", "/projects/")

# Client research (ads, transcripts, creators, media) is only for signed-in people. The session cookie is
# checked against the sessions table, with each good token remembered for a minute so a page full of
# requests costs one lookup. Logos and the public site stay public.
_SESSION_TTL = 60.0
_known: dict[str, float] = {}


def _session_token(scope: Scope) -> str | None:
    for k, v in scope.get("headers", []):
        if k == b"cookie":
            jar = SimpleCookie()
            try:
                jar.load(v.decode("latin-1"))
            except Exception:  # noqa: BLE001
                return None
            return jar[COOKIE].value if COOKIE in jar else None
    return None


def _check_session(digest: str) -> bool:
    with tx() as c:
        return bool(c.execute("SELECT 1 FROM sessions WHERE token = %s AND expires_at > now()", (digest,)).fetchone())


async def _signed_in(scope: Scope) -> bool:
    token = _session_token(scope)
    if not token:
        return False
    digest = hashlib.sha256(token.encode()).hexdigest()
    now = time.monotonic()
    if _known.get(digest, 0) > now:
        return True
    ok = await run_in_threadpool(_check_session, digest)
    if ok:
        if len(_known) > 5000:
            _known.clear()
        _known[digest] = now + _SESSION_TTL
    return ok

# Pages: same-origin scripts and data, Google Fonts for the public site, brand images and ad media from their CDNs.
PAGE_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; img-src 'self' data: blob: https:; media-src 'self' blob: https:; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
BASE_HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "strict-origin-when-cross-origin"}
YEAR, DAY, FIVE_MIN = "public, max-age=31536000, immutable", "public, max-age=86400", "public, max-age=300"


def _inside(root: Path, rel: str) -> Path | None:
    """The file for a URL path under root, or None. Refuses ../ escapes and anything that isn't a file."""
    p = (root / rel.lstrip("/")).resolve()
    if p != root and root not in p.parents:
        return None
    if p.is_dir():
        p = p / "index.html"
    return p if p.is_file() else None


def _file(path: Path, cache: str, *, status: int = 200, page: bool = False) -> FileResponse:
    headers = dict(BASE_HEADERS) | {"Cache-Control": cache}
    if page:
        headers["Content-Security-Policy"] = PAGE_CSP
    return FileResponse(path, status_code=status, headers=headers)  # Range requests work, so videos seek


def _static(path: str):
    if path.startswith("/logos/"):
        f = _inside(LOGOS, path[len("/logos/"):])
        return f and _file(f, DAY)
    if PUBLIC.match(path):
        f = _inside(SITE, path)
        if f:
            hashed = path.startswith("/_astro/")
            return _file(f, YEAR if hashed else "no-cache", page=f.suffix == ".html")
        nf = SITE / "404.html"
        return _file(nf, "no-cache", status=404, page=True) if nf.is_file() else PlainTextResponse("Not found", 404)
    if path.startswith("/assets/"):
        f = _inside(APP, path)
        return f and _file(f, YEAR)
    if path in DATA_FILES or path.startswith(DATA_DIRS):
        f = _inside(DATA, path)
        return f and _file(f, FIVE_MIN if path in DATA_FILES or path.endswith(".json") else DAY)
    # Anything else is an app route; React Router shows its own not-found page.
    index = APP / "index.html"
    return _file(index, "no-cache", page=True) if index.is_file() else PlainTextResponse(
        "The app isn't built. Run ./prod.sh build", 503)


# While this file exists the GRT research is open to anyone with the link (no sign-in). Delete it to lock again.
OPEN_GRT = Path(os.environ.get("RB_OPEN_GRT_FLAG", HOME / "Desktop/rivalbrief/run/open-grt"))


def _is_data(path: str) -> bool:
    return path in DATA_FILES or path.startswith(DATA_DIRS)


async def _serve(scope: Scope, receive: Receive, send: Send):
    if scope["path"].startswith("/api"):
        return await api(scope, receive, send)
    if scope["method"] not in ("GET", "HEAD"):
        return await PlainTextResponse("Method not allowed", 405)(scope, receive, send)
    if _is_data(scope["path"]) and not OPEN_GRT.exists() and not await _signed_in(scope):
        return await PlainTextResponse("Sign in to see this data", 401, headers=BASE_HEADERS | {"Cache-Control": "no-store"})(scope, receive, send)
    resp = _static(scope["path"]) or PlainTextResponse("Not found", 404, headers=BASE_HEADERS)
    await resp(scope, receive, send)


_gzip = GZipMiddleware(_serve, minimum_size=1024)
BINARY = re.compile(r"\.(mp4|webm|mov|jpe?g|png|webp|gif|avif|woff2?)$", re.I)


async def app(scope: Scope, receive: Receive, send: Send):
    if scope["type"] == "lifespan":
        return await api(scope, receive, send)  # opens the database pool in each worker
    # Text gets gzipped; media goes out untouched so byte ranges (video seeking) stay correct.
    if scope["type"] == "http" and BINARY.search(scope["path"]):
        return await _serve(scope, receive, send)
    return await _gzip(scope, receive, send)

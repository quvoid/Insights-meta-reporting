"""Email + password accounts with server-side sessions in an httpOnly cookie."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, HTTPException, Response

from .config import settings
from .db import tx

ph = PasswordHasher()
COOKIE = "rb_session"


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def hash_pw(pw: str) -> str:
    return ph.hash(pw)


def check_pw(h: str, pw: str) -> bool:
    try:
        return ph.verify(h, pw)
    except VerifyMismatchError:
        return False


def start_session(resp: Response, user_id: int):
    token = secrets.token_urlsafe(32)
    exp = datetime.now(timezone.utc) + timedelta(days=settings.session_days)
    with tx() as c:
        c.execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (%s, %s, %s)", (_digest(token), user_id, exp))
    resp.set_cookie(COOKIE, token, max_age=settings.session_days * 86400, httponly=True,
                    secure=settings.cookie_secure, samesite="lax", path="/")


def end_session(resp: Response, token: str | None):
    if token:
        with tx() as c:
            c.execute("DELETE FROM sessions WHERE token = %s", (_digest(token),))
    resp.delete_cookie(COOKIE, path="/")


def current_user(rb_session: str | None = Cookie(default=None)) -> dict:
    if not rb_session:
        raise HTTPException(401, "Sign in to continue")
    with tx() as c:
        u = c.execute("SELECT u.id, u.email, u.name FROM sessions s JOIN users u ON u.id = s.user_id "
                      "WHERE s.token = %s AND s.expires_at > now()", (_digest(rb_session),)).fetchone()
    if not u:
        raise HTTPException(401, "Your session has ended. Sign in again")
    return u


def member_of(slug: str, user: dict = Depends(current_user)) -> dict:
    with tx() as c:
        ws = c.execute("SELECT w.*, m.role AS my_role FROM workspaces w JOIN members m ON m.workspace_id = w.id "
                       "WHERE w.slug = %s AND m.user_id = %s", (slug, user["id"])).fetchone()
    if not ws:
        raise HTTPException(404, "Workspace not found")
    return ws

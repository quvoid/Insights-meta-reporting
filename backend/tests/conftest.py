"""Tests run against a throwaway `rivalbrief_test` database on the local dev Postgres (devdb.py)."""
import os
from pathlib import Path

import psycopg
import pytest

SOCK = Path(__file__).resolve().parents[1] / ".pgdata"
ADMIN = f"postgresql://postgres:@/postgres?host={SOCK}"
os.environ["RB_DATABASE_URL"] = f"postgresql://postgres:@/rivalbrief_test?host={SOCK}"

with psycopg.connect(ADMIN, autocommit=True) as c:
    c.execute("DROP DATABASE IF EXISTS rivalbrief_test WITH (FORCE)")
    c.execute("CREATE DATABASE rivalbrief_test")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import migrate, pool, tx  # noqa: E402
from app.main import app  # noqa: E402

pool.open()
migrate()


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "signup_open", True)  # tests create users through sign-up; it is closed in production
    with tx() as c:
        c.execute("TRUNCATE users, workspaces, jobs, rate_limits RESTART IDENTITY CASCADE")
    yield


def make_user(name="Ana", email=None):
    t = TestClient(app)
    email = email or f"{name.lower()}@example.com"
    r = t.post("/api/auth/signup", json={"name": name, "email": email, "password": "long-enough-pw"})
    assert r.status_code == 200, r.text
    return t


@pytest.fixture
def owner():
    return make_user("Owner")


@pytest.fixture
def workspace(owner):
    slug = owner.post("/api/workspaces", json={"name": "Test client"}).json()["slug"]
    r = owner.put(f"/api/workspaces/{slug}/setup", json={
        "category": "fashion", "client": {"name": "Alpha", "website": "alpha.example"},
        "competitors": [{"name": "Beta", "website": "beta.example"}, {"name": "Gamma"}]})
    assert r.status_code == 200, r.text
    return slug

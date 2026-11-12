"""Connection pool and file-based migrations."""
from contextlib import contextmanager
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import settings

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"

pool = ConnectionPool(settings.database_url, min_size=1, max_size=10, open=False,
                      kwargs={"row_factory": dict_row, "autocommit": False})


@contextmanager
def tx():
    """One transaction; commits on success, rolls back on error."""
    with pool.connection() as conn:
        with conn.transaction():
            yield conn


def migrate() -> list[str]:
    applied = []
    with tx() as c:
        # Several server processes start at once; the lock makes them take turns, so each migration runs once.
        c.execute("SELECT pg_advisory_xact_lock(4207011)")
        c.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, at timestamptz DEFAULT now())")
        done = {r["name"] for r in c.execute("SELECT name FROM schema_migrations")}
        for f in sorted(MIGRATIONS.glob("*.sql")):
            if f.name in done:
                continue
            c.execute(f.read_text())
            c.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))
            applied.append(f.name)
    return applied

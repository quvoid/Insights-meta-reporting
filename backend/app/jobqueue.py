"""Postgres job queue: enqueue rows, claim one at a time with SKIP LOCKED, retry with backoff.

Safe with any number of worker processes. No Redis, no extra service.
"""
import json

from psycopg import Connection

CLAIM = """
UPDATE jobs SET status = 'running', attempts = attempts + 1, started_at = now(), error = NULL, claimed_by = %(who)s
WHERE id = (
  SELECT id FROM jobs
  WHERE status = 'queued' AND run_after <= now()
    -- one Facebook / Instagram scrape, and one Groq reader, at a time across all workers: all rate-limit per account
    AND NOT (kind IN ('collect:meta', 'collect:instagram', 'collect:transcripts')
             AND (EXISTS (SELECT 1 FROM jobs r WHERE r.status = 'running' AND r.kind = jobs.kind)
                  -- two claimers at the same instant can't both see "none running": the first takes this
                  -- kind's lock until its claim commits, the other skips the kind (never waits)
                  OR NOT pg_try_advisory_xact_lock(hashtext(jobs.kind))))
  ORDER BY run_after, id
  FOR UPDATE SKIP LOCKED
  LIMIT 1
)
RETURNING *
"""


def enqueue(c: Connection, kind: str, workspace_id: int | None = None, brand_id: int | None = None,
            payload: dict | None = None, delay_s: int = 0) -> int:
    row = c.execute(
        "INSERT INTO jobs (kind, workspace_id, brand_id, payload, run_after) "
        "VALUES (%s, %s, %s, %s, now() + make_interval(secs => %s)) RETURNING id",
        (kind, workspace_id, brand_id, json.dumps(payload or {}), delay_s),
    ).fetchone()
    return row["id"]


def claim(c: Connection, who: str | None = None):
    return c.execute(CLAIM, {"who": who}).fetchone()


def finish(c: Connection, job_id: int, status: str, result=None, error: str | None = None):
    c.execute("UPDATE jobs SET status = %s, result = %s, error = %s, finished_at = now() WHERE id = %s",
              (status, json.dumps(result) if result is not None else None, error, job_id))


def retry_or_fail(c: Connection, job: dict, error: str):
    if job["attempts"] < job["max_attempts"]:
        backoff = 30 * 2 ** (job["attempts"] - 1)   # 30s, 60s, 120s
        c.execute("UPDATE jobs SET status = 'queued', error = %s, run_after = now() + make_interval(secs => %s) "
                  "WHERE id = %s", (error, backoff, job["id"]))
    else:
        finish(c, job["id"], "failed", error=error)


def requeue_stale(c: Connection, minutes: int = 30) -> int:
    """Jobs left 'running' by a crashed worker go back to the queue."""
    return c.execute("UPDATE jobs SET status = 'queued' WHERE status = 'running' "
                     "AND started_at < now() - make_interval(mins => %s)", (minutes,)).rowcount


def requeue_orphans(c: Connection, host: str) -> int:
    """Running jobs claimed by a process on this host that no longer exists (killed by a reload) go back to the queue."""
    import os
    n = 0
    for r in c.execute("SELECT id, claimed_by FROM jobs WHERE status = 'running' AND claimed_by LIKE %s", (host + ":%",)).fetchall():
        try:
            os.kill(int(r["claimed_by"].rsplit(":", 1)[1]), 0)
            continue                      # still alive: another worker on this host owns it
        except (ProcessLookupError, ValueError):
            pass
        except PermissionError:
            continue
        n += c.execute("UPDATE jobs SET status = 'queued', attempts = GREATEST(attempts - 1, 0) WHERE id = %s", (r["id"],)).rowcount
    return n

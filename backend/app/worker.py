"""Job worker. Run one or more: `uv run python -m app.worker`.

Job kinds:
  detect_brand          brand_id -> fills name/logo/socials suggestions from the homepage
  collect:<source>      brand_id -> observations for that source
  build_brief           workspace_id -> waits for collectors, then writes a draft brief
"""
import json
import logging
import os
import signal
import socket
import threading
import time
import traceback

from . import jobqueue
from .collectors import COLLECTORS, NotConnected, RetryLater, detect
from .config import settings
from .db import pool, tx

log = logging.getLogger("worker")
stop = False
HOST = socket.gethostname()
WHO = f"{HOST}:{os.getpid()}"


def _detect(c, job):
    b = c.execute("SELECT * FROM brands WHERE id = %s", (job["brand_id"],)).fetchone()
    if not b or not b["website"]:
        return {"skipped": "no website"}
    d = detect(b["website"])
    # Fill only blanks: never overwrite what a person typed.
    c.execute("""UPDATE brands SET detected = %s,
                   instagram = COALESCE(instagram, %s), facebook_page = COALESCE(facebook_page, %s),
                   logo_url = COALESCE(logo_url, %s), youtube = COALESCE(youtube, %s)
                 WHERE id = %s""",
              (json.dumps(d), d["instagram"], d["facebook_page"], d["logo_url"], d.get("youtube"), b["id"]))
    return d


def _build_brief(c, job):
    ws = job["workspace_id"]
    # Transcripts fill in after the brief: the brief only needs the ads themselves.
    pending = c.execute("SELECT count(*) n FROM jobs WHERE workspace_id = %s AND kind LIKE 'collect:%%' "
                        "AND kind <> 'collect:transcripts' AND status IN ('queued','running')", (ws,)).fetchone()["n"]
    if pending:
        jobqueue.enqueue(c, "build_brief", workspace_id=ws, delay_s=20)
        return {"waiting_for": pending}
    from .intel.build import build
    data = build(c, ws)
    c.execute("INSERT INTO briefs (workspace_id, data) VALUES (%s, %s)", (ws, json.dumps(data)))
    c.execute("UPDATE workspaces SET status = 'ready' WHERE id = %s", (ws,))
    return {"findings": len(data.get("findings", []))}


def handle(c, job):
    k = job["kind"]
    if k == "detect_brand":
        return _detect(c, job)
    if k == "build_brief":
        return _build_brief(c, job)
    if k.startswith("collect:"):
        return COLLECTORS[k.split(":", 1)[1]](c, job)
    raise ValueError(f"unknown job kind {k}")


def run_once() -> bool:
    with tx() as c:
        job = jobqueue.claim(c, WHO)
    if not job:
        return False
    try:
        # Autocommit: collectors run for minutes and save as they go, so a crash keeps what was stored.
        with pool.connection() as c:
            c.autocommit = True
            res = handle(c, job)
        with tx() as c:
            jobqueue.finish(c, job["id"], "done", res)
    except RetryLater as e:
        with tx() as c:
            c.execute("UPDATE jobs SET status = 'queued', attempts = attempts - 1, error = %s, "
                      "run_after = now() + make_interval(secs => %s) WHERE id = %s", (str(e), e.seconds, job["id"]))
    except NotConnected as e:
        with tx() as c:
            jobqueue.finish(c, job["id"], "skipped", error=str(e))
    except Exception as e:  # noqa: BLE001
        log.warning("job %s failed: %s", job["id"], e)
        with tx() as c:
            jobqueue.retry_or_fail(c, job, f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=3)}")
    return True


def schedule_refreshes() -> int:
    """Rebuild ready workspaces whose newest brief is older than refresh_days."""
    with tx() as c:
        due = c.execute("""SELECT w.id, w.sources FROM workspaces w
                           WHERE w.status = 'ready'
                             AND NOT EXISTS (SELECT 1 FROM jobs j WHERE j.workspace_id = w.id AND j.status IN ('queued','running'))
                             AND (SELECT max(created_at) FROM briefs b WHERE b.workspace_id = w.id) < now() - make_interval(days => %s)""",
                        (settings.refresh_days,)).fetchall()
        for w in due:
            for b in c.execute("SELECT id FROM brands WHERE workspace_id = %s", (w["id"],)).fetchall():
                for src in w["sources"]:
                    jobqueue.enqueue(c, f"collect:{src}", w["id"], b["id"])
            jobqueue.enqueue(c, "build_brief", w["id"], delay_s=10)
            c.execute("UPDATE workspaces SET status = 'building' WHERE id = %s", (w["id"],))
    return len(due)


def housekeeping() -> dict:
    """Keeps the tables from growing without bound: expired sessions, old rate-limit windows, finished jobs
    older than 30 days, and draft briefs beyond the newest 12 per workspace (approved ones are kept)."""
    with tx() as c:
        n = {"sessions": c.execute("DELETE FROM sessions WHERE expires_at < now()").rowcount,
             "rate_limits": c.execute("DELETE FROM rate_limits WHERE window_start < now() - interval '1 day'").rowcount,
             "jobs": c.execute("DELETE FROM jobs WHERE status IN ('done','failed','skipped') AND finished_at < now() - interval '30 days'").rowcount,
             "briefs": c.execute("""DELETE FROM briefs b USING (
                                      SELECT id, row_number() OVER (PARTITION BY workspace_id ORDER BY id DESC) AS rn FROM briefs) r
                                    WHERE r.id = b.id AND r.rn > 12 AND b.status <> 'approved'""").rowcount}
    return n


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    signal.signal(signal.SIGTERM, lambda *_: globals().__setitem__("stop", True))
    pool.open()
    with tx() as c:
        n = jobqueue.requeue_stale(c) + jobqueue.requeue_orphans(c, HOST)
    log.info("worker up (requeued %d stale jobs), %d job threads", n, settings.worker_threads)

    def loop():
        while not stop:
            try:
                busy = run_once()
            except Exception as e:  # noqa: BLE001  (a database blip must not kill the thread)
                log.warning("job loop error: %s", e)
                busy = False
            if not busy:
                time.sleep(settings.worker_poll_seconds)

    threads = [threading.Thread(target=loop, name=f"jobs-{i}", daemon=True) for i in range(max(1, settings.worker_threads))]
    for t in threads:
        t.start()
    last_sched = 0.0
    while not stop:
        if time.time() - last_sched > 3600:
            last_sched = time.time()
            try:
                n = schedule_refreshes()
                if n:
                    log.info("scheduled %d weekly refreshes", n)
                gone = housekeeping()
                if any(gone.values()):
                    log.info("housekeeping removed %s", gone)
            except Exception as e:  # noqa: BLE001
                log.warning("refresh scheduling failed: %s", e)
        time.sleep(settings.worker_poll_seconds)
    for t in threads:
        t.join(timeout=30)


if __name__ == "__main__":
    main()

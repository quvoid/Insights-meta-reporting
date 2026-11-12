from app import jobqueue, worker
from app.collectors import RetryLater
from app.db import tx


def q(kind="detect_brand", **kw):
    with tx() as c:
        return jobqueue.enqueue(c, kind, **kw)


def status(jid):
    with tx() as c:
        return c.execute("SELECT status, attempts, run_after > now() AS later, error FROM jobs WHERE id = %s", (jid,)).fetchone()


def test_two_claims_never_get_the_same_job():
    a, b = q(), q()
    with tx() as c1, tx() as c2:
        j1, j2 = jobqueue.claim(c1), jobqueue.claim(c2)
    assert {j1["id"], j2["id"]} == {a, b}


def test_only_one_meta_scrape_runs_at_a_time():
    q("collect:meta"), q("collect:meta"), q("detect_brand")
    with tx() as c:
        first = jobqueue.claim(c)
    with tx() as c:
        second = jobqueue.claim(c)
    with tx() as c:
        third = jobqueue.claim(c)
    assert first["kind"] == "collect:meta" and second["kind"] == "detect_brand" and third is None


def test_failures_retry_with_backoff_then_fail(monkeypatch):
    jid = q("boom")
    monkeypatch.setattr(worker, "handle", lambda c, job: (_ for _ in ()).throw(RuntimeError("nope")))
    assert worker.run_once()
    s = status(jid)
    assert s["status"] == "queued" and s["later"] and "nope" in s["error"]
    with tx() as c:
        c.execute("UPDATE jobs SET attempts = max_attempts - 1, run_after = now() WHERE id = %s", (jid,))
    worker.run_once()
    assert status(jid)["status"] == "failed"


def test_retry_later_does_not_spend_an_attempt(monkeypatch):
    jid = q("collect:meta")

    def limited(c, job):
        raise RetryLater(3600, "rate limited")
    monkeypatch.setattr(worker, "handle", limited)
    worker.run_once()
    s = status(jid)
    assert s["status"] == "queued" and s["attempts"] == 0 and s["later"]


def test_crashed_jobs_are_requeued():
    jid = q()
    with tx() as c:
        jobqueue.claim(c)
        c.execute("UPDATE jobs SET started_at = now() - interval '2 hours' WHERE id = %s", (jid,))
        assert jobqueue.requeue_stale(c) == 1
    assert status(jid)["status"] == "queued"

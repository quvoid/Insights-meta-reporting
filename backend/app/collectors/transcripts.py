"""Transcripts and image text for one brand's ads, read with Groq after the other collectors have run.

What gets read, most-seen first:
  yt:<video id>    YouTube videos behind the brand's Google video ads, then its own videos far above usual
  meta:<ad id>     Meta video ads (one per creative group; the library's video links expire within hours)
  ig:<post id>     creator reels from the brand's feed
  img:<ad id>      Meta image ads: the text printed on them, in English, and what they show
  gimg:<id>        Google text ads served only as a picture: the words on it
Each result is an observation (source 'transcript'). Done items are never redone; download failures are
retried on the next build. Media is downloaded to a temp folder and deleted straight after reading.

The job runs in batches of about BATCH_SECONDS and requeues itself while work is left, so a long run
never looks like a stuck worker. It waits for the brand's other collectors before starting.
"""
from __future__ import annotations

import time

from .. import groq
from ..config import settings
from . import NotConnected, RetryLater, save_observations

BATCH_SECONDS = 15 * 60
# Per build. Creator reels and Meta videos go first: their links expire within hours, YouTube's don't.
SHARE = {"creator reel": 80, "meta video": 60, "youtube ad": 80, "channel video": 40}
MAX_IMAGES = 40
MAX_GOOGLE_IMAGES = 40
OTHER = ("collect:meta", "collect:google", "collect:youtube", "collect:instagram")


def _done(c, brand_id: int) -> dict[str, str]:
    return {r["external_id"]: r["status"] for r in c.execute(
        "SELECT external_id, data->>'status' AS status FROM observations WHERE brand_id = %s AND source = 'transcript'",
        (brand_id,)).fetchall()}


def queue(c, brand_id: int) -> tuple[list[dict], list[dict]]:
    """(audio items, image items), most-seen first, skipping what is already read."""
    done = _done(c, brand_id)
    fresh = lambda k: done.get(k) in (None, "download_failed")  # noqa: E731
    audio: list[dict] = []
    seen: set[str] = set()

    took: dict[str, int] = {}

    def add(key, url, **kw):
        k = kw["kind"]
        if key not in seen and fresh(key) and took.get(k, 0) < SHARE[k]:
            seen.add(key)
            took[k] = took.get(k, 0) + 1
            audio.append({"key": key, "url": url, **kw})

    for r in c.execute("""SELECT external_id, data->>'video_url' AS url, (data->>'views')::bigint AS views FROM observations
                          WHERE brand_id = %s AND source = 'instagram' AND data->>'video_url' IS NOT NULL
                          ORDER BY 3 DESC NULLS LAST""", (brand_id,)).fetchall():
        add(f"ig:{r['external_id']}", r["url"], kind="creator reel", views=r["views"])

    groups: set[str] = set()
    for r in c.execute("""SELECT external_id, data->'media'->>'video_url' AS url, data->>'collation_id' AS grp FROM observations
                          WHERE brand_id = %s AND source = 'meta' AND data->'media'->>'video_url' IS NOT NULL
                          ORDER BY (data->>'is_active')::boolean DESC, (data->>'days_running')::int DESC NULLS LAST""",
                       (brand_id,)).fetchall():
        if r["grp"] and r["grp"] in groups:
            continue
        groups.add(r["grp"] or r["external_id"])
        add(f"meta:{r['external_id']}", r["url"], kind="meta video")
    for r in c.execute("""SELECT y->>'id' AS id, max((y->>'views')::bigint) AS views FROM observations o,
                            jsonb_array_elements(COALESCE(o.data->'youtube', '[]'::jsonb)) y
                          WHERE o.brand_id = %s AND o.source = 'google' AND y->>'id' IS NOT NULL
                          GROUP BY 1 ORDER BY 2 DESC NULLS LAST""", (brand_id,)).fetchall():
        add(f"yt:{r['id']}", f"https://www.youtube.com/watch?v={r['id']}", kind="youtube ad", views=r["views"])
    for r in c.execute("""SELECT external_id, data->>'url' AS url, (data->>'views')::bigint AS views FROM observations
                          WHERE brand_id = %s AND source = 'youtube' AND (data->>'far_above_usual')::boolean
                          ORDER BY 3 DESC NULLS LAST""", (brand_id,)).fetchall():
        add(f"yt:{r['external_id']}", r["url"], kind="channel video", views=r["views"])
    images, groups = [], set()
    for r in c.execute("""SELECT external_id, data->'media'->'image_urls'->>0 AS url, data->>'collation_id' AS grp FROM observations
                          WHERE brand_id = %s AND source = 'meta' AND data->'media'->>'media_type' IN ('image', 'carousel')
                            AND data->'media'->'image_urls'->>0 IS NOT NULL
                          ORDER BY (data->>'is_active')::boolean DESC, (data->>'days_running')::int DESC NULLS LAST""",
                       (brand_id,)).fetchall():
        if (r["grp"] or r["external_id"]) in groups or not fresh(f"img:{r['external_id']}"):
            continue
        groups.add(r["grp"] or r["external_id"])
        images.append({"key": f"img:{r['external_id']}", "url": r["url"], "kind": "meta image"})
    # Google text ads that are served only as a picture of the ad: read the words off the image.
    pics = set()
    for r in c.execute("""SELECT external_id, data->'media_urls'->>0 AS url FROM observations
                          WHERE brand_id = %s AND source = 'google' AND data->>'format' = 'text' AND data->>'kind' IS NULL
                            AND data->'media_urls'->>0 IS NOT NULL ORDER BY data->>'last_shown' DESC NULLS LAST""", (brand_id,)).fetchall():
        if r["url"] in pics or not fresh(f"gimg:{r['external_id']}"):
            continue
        pics.add(r["url"])
        images.append({"key": f"gimg:{r['external_id']}", "url": r["url"], "kind": "google text image"})
        if len(pics) >= MAX_GOOGLE_IMAGES:
            break
    meta_imgs = [x for x in images if x["kind"] == "meta image"][:MAX_IMAGES]
    return audio, meta_imgs + [x for x in images if x["kind"] == "google text image"]


def collect_transcripts(c, job) -> dict:
    if not groq.configured():
        raise NotConnected("Groq keys not set (RB_GROQ_KEYS), so ads can't be transcribed")
    waiting = c.execute("SELECT count(*) n FROM jobs WHERE brand_id = %s AND kind = ANY(%s) AND status IN ('queued','running')",
                        (job["brand_id"], list(OTHER))).fetchone()["n"]
    if waiting:
        raise RetryLater(60, f"waiting for {waiting} collector(s) to finish")
    audio, images = queue(c, job["brand_id"])
    start, n = time.time(), {"ok": 0, "no_speech": 0, "download_failed": 0, "images": 0, "failed": 0}
    g = groq.Groq()
    try:
        for x in audio + images:
            if time.time() - start > BATCH_SECONDS:
                raise RetryLater(30, f"read {sum(n.values())} items; continuing in the next batch")
            try:
                rec = (g.read_search_ad(x["url"]) if x["kind"] == "google text image" else g.read_image(x["url"]) if x["kind"] == "meta image"
                       else groq.transcribe_url(g, x["url"]))
                if "image" in x["kind"]:
                    rec["status"] = "ok"
            except groq.OutOfKeys:
                raise
            except Exception as e:  # noqa: BLE001  (one bad item shouldn't end the run)
                n["failed"] += 1
                if n["failed"] >= 8 and not (n["ok"] + n["images"]):
                    raise RuntimeError(f"8 reads failed in a row: {type(e).__name__}: {e}") from e
                continue
            rec |= {"kind": x["kind"], "url": x["url"] if x["kind"] != "meta video" else None, "views": x.get("views")}
            save_observations(c, job["brand_id"], "transcript", [(x["key"], rec)])
            n["images" if "image" in x["kind"] else rec["status"]] += 1
            time.sleep(2.5)  # stay well under Groq's per-minute request limit
    except groq.OutOfKeys as e:
        raise RetryLater(3600, str(e)) from e
    finally:
        g.close()
    return n | {"queued_audio": len(audio), "queued_images": len(images)}

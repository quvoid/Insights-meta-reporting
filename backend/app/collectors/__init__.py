"""Collector registry. Each source is a function (conn, job) -> result dict.

A collector that is not wired to a real data source raises NotConnected; the worker marks the job
'skipped' with that reason, and the UI shows the source as "not connected" instead of inventing data.
"""
import json

from .detect import detect


def save_observations(c, brand_id: int, source: str, items: list[tuple[str, dict]]) -> int:
    """Upsert (external_id, data) pairs for one brand and source. Every collector stores through here."""
    with c.cursor() as cur:
        cur.executemany(
            "INSERT INTO observations (brand_id, source, external_id, data) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (brand_id, source, external_id) DO UPDATE SET data = EXCLUDED.data, seen_at = now()",
            [(brand_id, source, str(k), json.dumps(v, default=str, ensure_ascii=False)) for k, v in items])
    return len(items)


class NotConnected(Exception):
    pass


class RetryLater(Exception):
    """Temporary block (e.g. a rate limit): requeue after `seconds` without spending an attempt."""

    def __init__(self, seconds: int, msg: str):
        super().__init__(msg)
        self.seconds = seconds


def collect_meta(c, job):
    from .meta.collect import collect_meta as run
    return run(c, job)


def collect_google(c, job):
    from .google import collect_google as run
    return run(c, job)


def collect_instagram(c, job):
    from .instagram import collect_instagram as run
    return run(c, job)


def collect_youtube(c, job):
    from .youtube import collect_youtube as run
    return run(c, job)


def collect_transcripts(c, job):
    from .transcripts import collect_transcripts as run
    return run(c, job)


COLLECTORS = {"meta": collect_meta, "google": collect_google, "instagram": collect_instagram,
              "youtube": collect_youtube, "transcripts": collect_transcripts}

SOURCE_INFO = {
    "meta": {"label": "Meta Ad Library", "gives": "Live ads, creator partnership ads, formats, CTAs, landing pages",
             "cannot": "Spend, impressions or audience for Indian commercial ads"},
    "google": {"label": "Google Ads Transparency", "gives": "Search, display and YouTube creatives and when they ran",
               "cannot": "Spend or impressions"},
    "instagram": {"label": "Instagram creators", "gives": "Creator collabs, engagement rate with the posts behind it, likely boosted posts",
                  "cannot": "Confirm a post was paid; boosted is an inference"},
    "youtube": {"label": "YouTube channel", "gives": "The brand's own videos and Shorts, and which ones ran far above the channel's usual views",
                "cannot": "Spend; far above usual means very likely promoted, not confirmed"},
    "transcripts": {"label": "Transcripts and image text", "gives": "What the ads say: speech in YouTube, Meta and creator videos, text on image ads",
                    "cannot": "Read music-only videos (they are marked as no speech)"},
}

__all__ = ["save_observations", "detect", "COLLECTORS", "SOURCE_INFO", "NotConnected", "RetryLater"]

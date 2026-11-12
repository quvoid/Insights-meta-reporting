"""Copied from AdTrack adlib_scrape/parse.py. Normalize a GraphQL `collated_result` into our unified ad shape.

The GraphQL response conveniently carries direct media URLs (video_hd/sd_url,
original_image_url), so media extraction is just a download — no snapshot render.
"""
from __future__ import annotations

from datetime import date, datetime


def _epoch_to_date(v) -> date | None:
    if not v:
        return None
    try:
        return datetime.utcfromtimestamp(int(v)).date()
    except Exception:
        return None


def iter_ads(response: dict):
    """Yield each collated ad dict from a GraphQL search response."""
    conn = (((response or {}).get("data") or {}).get("ad_library_main") or {}).get(
        "search_results_connection"
    ) or {}
    for edge in conn.get("edges", []):
        for ad in (edge.get("node") or {}).get("collated_results", []):
            yield ad


def creator_info(ad: dict) -> dict | None:
    """The creator behind a paid partnership ad, or None for a plain brand ad.

    Meta renders these in the Ad Library as "<Creator> with <Brand>", and that label
    is assembled from TWO different fields: the top-level `page_name` is the brand
    that paid, while `snapshot.page_name` is the creator whose post was boosted. So
    a disagreement between them IS the partnership signal, not bad data.

    Do NOT use `snapshot.branded_content` for this — it usually just echoes the brand
    (every one of Jockey's live collabs tags branded_content.page_name = "Jockey"),
    and it is missing entirely on some real partnership ads.

    The rest of the snapshot's page_* fields describe the CREATOR's page here, not
    the brand's — see normalize() for why that distinction matters.
    """
    snap = ad.get("snapshot") or {}
    brand = (ad.get("page_name") or "").strip()
    creator = (snap.get("page_name") or "").strip()
    if not (creator and brand) or creator.casefold() == brand.casefold():
        return None
    return {
        "name": creator,
        "page_id": str(snap.get("page_id")) if snap.get("page_id") else None,
        "profile_url": snap.get("page_profile_uri"),
        "picture_url": snap.get("page_profile_picture_url"),
        "like_count": snap.get("page_like_count"),
    }


def name_candidates(ad: dict) -> list[str]:
    """Every plausible ADVERTISER-name value on one raw ad. Meta's top-level
    `page_name` and the nested `snapshot.page_name` occasionally disagree — callers
    vote across every ad in a batch rather than trusting whichever field happens to
    be set on a single ad, which is how a wrong name silently overwrites a correct one.

    On a partnership ad that disagreement is meaningful (snapshot.page_name is the
    creator), so offering it as an advertiser-name candidate would vote creators into
    the brand's own name. Those ads contribute only the top-level brand name.
    """
    snap = ad.get("snapshot") or {}
    if creator_info(ad):
        return [n for n in (ad.get("page_name"),) if n]
    return [n for n in (ad.get("page_name"), snap.get("page_name")) if n]


def page_info(response: dict) -> tuple[str | None, bool]:
    conn = (((response or {}).get("data") or {}).get("ad_library_main") or {}).get(
        "search_results_connection"
    ) or {}
    pi = conn.get("page_info") or {}
    has_next = pi.get("has_next_page") in (True, "true", "True")
    return pi.get("end_cursor"), has_next


def media_urls(snap: dict) -> dict:
    """Pull the best downloadable media URLs from a snapshot.
    Returns {media_type, video_url, poster_url, image_urls}."""
    videos = snap.get("videos") or []
    images = snap.get("images") or []
    cards = snap.get("cards") or []
    # carousel cards each carry their own image/video
    card_imgs = [c.get("original_image_url") or c.get("resized_image_url") for c in cards if c.get("original_image_url") or c.get("resized_image_url")]
    card_vid = next((c.get("video_hd_url") or c.get("video_sd_url") for c in cards if c.get("video_hd_url") or c.get("video_sd_url")), None)

    if videos:
        v = videos[0]
        return {
            "media_type": "video",
            "video_url": v.get("video_sd_url") or v.get("video_hd_url"),
            "poster_url": v.get("video_preview_image_url"),
            "image_urls": [v.get("video_preview_image_url")] if v.get("video_preview_image_url") else [],
        }
    if card_vid:
        return {"media_type": "video", "video_url": card_vid, "poster_url": card_imgs[0] if card_imgs else None,
                "image_urls": card_imgs[:1]}
    if len(images) > 1 or len(card_imgs) > 1:
        imgs = [i.get("original_image_url") or i.get("resized_image_url") for i in images] or card_imgs
        return {"media_type": "carousel", "video_url": None, "poster_url": imgs[0] if imgs else None, "image_urls": [u for u in imgs if u]}
    if images:
        i = images[0]
        u = i.get("original_image_url") or i.get("resized_image_url")
        return {"media_type": "image", "video_url": None, "poster_url": u, "image_urls": [u] if u else []}
    if card_imgs:
        return {"media_type": "image", "video_url": None, "poster_url": card_imgs[0], "image_urls": card_imgs[:1]}
    return {"media_type": "unknown", "video_url": None, "poster_url": None, "image_urls": []}


def normalize(ad: dict) -> dict:
    """Return a normalized record (before media download)."""
    snap = ad.get("snapshot") or {}
    body = (snap.get("body") or {}).get("text") if isinstance(snap.get("body"), dict) else snap.get("body")
    platforms = [p.lower() for p in (ad.get("publisher_platform") or [])]
    start = _epoch_to_date(ad.get("start_date"))
    end = _epoch_to_date(ad.get("end_date"))
    is_active = ad.get("is_active") in (True, "true", "True")
    media = media_urls(snap)
    days = ((end if (end and not is_active) else date.today()) - start).days if start else None
    branded = snap.get("branded_content") or {}
    creator = creator_info(ad)
    cards = snap.get("cards") or []
    # On a partnership ad every snapshot.page_* field describes the CREATOR's page,
    # not the brand's. Passing those through as the advertiser's own identity is how
    # a brand's follower count and avatar get silently replaced by an influencer's —
    # upsert_advertiser writes any non-empty value it is handed, so the last ad
    # processed wins. Withhold them here and let the brand's own ads supply them.
    brand_snap: dict = {} if creator else snap
    return {
        "ad_archive_id": str(ad.get("ad_archive_id")),
        "page_id": str(ad.get("page_id")),
        "page_name": ad.get("page_name") or snap.get("page_name") or "",
        "page_like_count": brand_snap.get("page_like_count"),
        "page_categories": brand_snap.get("page_categories") or [],
        "page_profile_picture_url": brand_snap.get("page_profile_picture_url"),
        "body": body,
        "title": snap.get("title"),
        "cta_type": snap.get("cta_type"),
        "cta_text": snap.get("cta_text"),
        "link_url": snap.get("link_url"),
        "platforms": platforms or ["facebook"],
        "start_date": start,
        "end_date": end,
        "is_active": is_active,
        "days_running": max(days, 0) if days is not None else None,
        "collation_count": ad.get("collation_count"),
        "collation_id": str(ad.get("collation_id")) if ad.get("collation_id") else None,
        "display_format": snap.get("display_format"),
        "is_reshared": bool(snap.get("is_reshared") or snap.get("root_reshared_post")),
        "contains_digital_created_media": bool(ad.get("contains_digital_created_media")),
        "cards": [
            {
                "title": c.get("title"), "body": c.get("body"), "link_url": c.get("link_url"),
                "cta_type": c.get("cta_type"),
            }
            for c in cards
        ],
        "media": media,
        "spend": ad.get("spend"),
        "reach": (ad.get("reach_estimate") or {}).get("lower_bound") if isinstance(ad.get("reach_estimate"), dict) else ad.get("reach_estimate"),
        "snapshot_url": f"https://www.facebook.com/ads/library/?id={ad.get('ad_archive_id')}",
        # Partnership ads — only present when this ad is a paid creator collab.
        # `creator_*` is the real signal (see creator_info); the `branded_content_*`
        # fields are kept because they are already persisted and occasionally name a
        # third party, but they mostly just echo the brand and must not be relied on.
        "creator_name": creator["name"] if creator else None,
        "creator_page_id": creator["page_id"] if creator else None,
        "creator_profile_url": creator["profile_url"] if creator else None,
        "creator_picture_url": creator["picture_url"] if creator else None,
        "creator_like_count": creator["like_count"] if creator else None,
        "branded_content_name": branded.get("page_name"),
        "branded_content_page_id": branded.get("page_id"),
        "branded_content_profile_url": branded.get("page_profile_uri"),
    }

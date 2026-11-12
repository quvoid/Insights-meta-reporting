"""Brand detection from the brand's own homepage: name, logo, Instagram, Facebook, YouTube.

Reads only public HTML the site serves to every visitor. The result is a suggestion the user confirms
in onboarding; nothing here is treated as verified.
"""
import re
from urllib.parse import urljoin, urlparse

import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from ..config import settings

IG_SKIP = {"p", "reel", "reels", "explore", "stories", "accounts", "tv", "_u", "share"}
FB_SKIP = {"sharer", "sharer.php", "share", "dialog", "plugins", "tr", "groups", "events", "watch"}


def normalise_url(raw: str) -> str:
    raw = raw.strip()
    if not re.match(r"^https?://", raw):
        raw = "https://" + raw
    u = urlparse(raw)
    if not u.netloc or "." not in u.netloc:
        raise ValueError("Enter a website such as brand.com")
    return f"{u.scheme}://{u.netloc}"


def _handle(href: str, host: str, skip: set[str]) -> str | None:
    u = urlparse(href)
    if not u.netloc.endswith(host):
        return None
    parts = [p for p in u.path.split("/") if p]
    if parts and parts[0] == "_u" and len(parts) > 1:
        parts = parts[1:]
    if not parts or parts[0].lower() in skip:
        return None
    h = parts[0]
    return h if re.fullmatch(r"[A-Za-z0-9._-]{2,60}", h) else None


def parse(html: str, base: str) -> dict:
    t = HTMLParser(html)

    def meta(*keys):
        for k in keys:
            n = t.css_first(f'meta[property="{k}"]') or t.css_first(f'meta[name="{k}"]')
            if n and n.attributes.get("content"):
                return n.attributes["content"].strip()
        return None

    title = (t.css_first("title").text(strip=True) if t.css_first("title") else "") or ""
    name = meta("og:site_name", "application-name") or re.split(r"\s[|\-–—:]\s", title)[0].strip() or None

    logo = None
    for sel in ('link[rel="apple-touch-icon"]', 'link[rel="icon"][sizes]', 'link[rel="icon"]', 'link[rel="shortcut icon"]'):
        n = t.css_first(sel)
        if n and n.attributes.get("href"):
            logo = urljoin(base + "/", n.attributes["href"])
            break
    og_image = meta("og:image")

    ig = fb = yt = None
    for a in t.css("a[href]"):
        href = a.attributes.get("href") or ""
        ig = ig or _handle(href, "instagram.com", IG_SKIP)
        fb = fb or _handle(href, "facebook.com", FB_SKIP)
        if not yt and "youtube.com/" in href and any(k in href for k in ("/@", "/channel/", "/c/", "/user/")):
            yt = href.split("?")[0]

    return {"name": name, "logo_url": logo, "og_image": og_image and urljoin(base + "/", og_image),
            "instagram": ig, "facebook_page": fb, "youtube": yt,
            "description": meta("og:description", "description")}


def detect(website: str) -> dict:
    base = normalise_url(website)
    with httpx.Client(follow_redirects=True, timeout=15, headers={"User-Agent": settings.user_agent}) as cl:
        r = cl.get(base)
        r.raise_for_status()
    final = f"{r.url.scheme}://{r.url.host}"
    out = parse(r.text, final)
    out["website"] = final
    return out

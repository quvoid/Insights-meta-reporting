"""Data and thumbnails for the public site's Fintech page (Schbang-Dashboard repo, fintech.html).

  uv run python tools/fintech_site.py <site folder>

Reads creatives/fintech/ads.json (tools/meta_creatives.py) and writes, into the site folder:
  fintech-data.js        window.FIN = {brands, ads, stats}: every ad with its Library details and what it says
  media/fin/<hash>.jpg   one small thumbnail per creative (images resized; videos: a frame at 1 s)
Every number on the page is counted from these rows; nothing is written by a model.
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from PIL import Image

SRC = Path.home() / "Desktop/rivalbrief/creatives/fintech"
BRANDS = ["Navi Money", "Jupiter", "Jio Finance", "True Balance", "Jumpp", "Shoonya"]
TODAY = date(2026, 11, 18)

# What an ad is about, read from its own words (caption, headline, cards, spoken English, image text). Whole words only.
MESSAGES = [
    ("Personal loans", r"\b(personal loans?|instant loans?|loans? of|loan up to|loans?|credit line|emi|emis)\b"),
    ("Credit card", r"\bcredit cards?\b"),
    ("UPI & payments", r"\b(upi|bill payments?|pay bills?|recharges?|scan (and|&) pay|payments?)\b"),
    ("Investing & trading", r"\b(mutual funds?|sip|sips|stocks?|trading|traders?|f&o|ipos?|demat|invest(ing|ment|ments)?|brokerage|nifty|sensex|market)\b"),
    ("Gold", r"\b(digital gold|gold)\b"),
    ("Savings & interest", r"\b(savings account|fixed deposits?|fds?|interest rates?|p\.a\.|returns?)\b"),
    ("Rewards & cashback", r"\b(cashback|cash back|rewards?|coins|scratch cards?)\b"),
    ("Zero fees", r"(\b(zero|no|₹ ?0|rs\.? ?0|inr 0)\s+(joining |annual |hidden |account opening )?(fees?|charges?|brokerage|commission)\b|\blifetime free\b|\bfree of cost\b)"),
    ("Speed", r"\b(instant(ly)?|in (just )?\d+ (minutes?|mins?|seconds?)|within minutes|quick(ly)?)\b"),
    ("Trust & regulation", r"\b(rbi|sebi|nbfc|regulated|registered|secure|safe|trusted)\b"),
    ("Insurance", r"\b(insurance|health cover|term plan)\b"),
    ("Hiring", r"\b(hiring|job openings?|walk-in|recruitment)\b"),
]
MSG = [(k, re.compile(p, re.I)) for k, p in MESSAGES]

# How a video argues its case, read from what is said (English translation) and its caption. Whole words only.
ANGLES = [
    ("Money emergency", r"\b(emergency|emergencies|urgent(ly)?|hospital|medical|sudden(ly)?|trouble|stuck|short of money|need money|needed money|in need|rent|school fees?|fees|month[- ]end|salary)\b"),
    ("Something to buy or do", r"\b(phone|iphone|laptop|bike|scooty|car|wedding|marriage|trip|travel|vacation|holiday|renovat\w*|business|shop|dukaan|fridge|tv|camera|pre-wedding)\b"),
    ("Easy steps, no paperwork", r"\b(paperwork|paperless|documents?|kyc|steps?|download|fill|in (just )?\d+ (minutes?|mins?)|within minutes|completely online|100% digital|digital process)\b"),
    ("Against banks", r"\b(bank (queue|line|branch)|guarantor|cibil|credit score|rejected|rejection|without a bank|no bank)\b"),
    ("Proof from users", r"\b(i took|i got|i applied|i used|my loan|it helped me|helped me|i was able|crore (users|indians|people)|lakh (users|people)|trusted by)\b"),
    ("Festival", r"\b(diwali|deepavali|dhanteras|festive|festival|rakhi|navratri|durga puja|onam|pongal)\b"),
    ("Daily cashback", r"\b(daily cashback|cashback)\b"),
    ("Zero cost", r"\b(zero (brokerage|fees?|charges?|joining|annual)|lifetime free|no hidden charges|zero hidden)\b"),
]
ANG = [(k, re.compile(p, re.I)) for k, p in ANGLES]
TAGS = json.loads((SRC / "tags/video_style.json").read_text()) if (SRC / "tags/video_style.json").exists() else {}


def kind_of(fmt: str, files: list[str]) -> str:
    f = (fmt or "").lower()
    if "dco" in f or "dynamic" in f:
        return "Dynamic (DCO)"
    if "dpa" in f or "product" in f:
        return "Catalogue (DPA)"
    if "carousel" in f:
        return "Carousel"
    if any(x.endswith(".mp4") for x in files):
        return "Video"
    return "Image"


def lands(url: str, kind: str) -> str:
    u = (url or "").lower()
    if "play.google.com" in u:
        return "Play Store"
    if "apps.apple.com" in u or "itunes.apple.com" in u:
        return "App Store"
    if "instagram.com" in u or "facebook.com" in u or "fb.me" in u:
        return "Instagram / Facebook"
    if not u:
        return "No link"
    return "Website"


def thumb(src: Path, out: Path) -> bool:
    if out.exists():
        return True
    try:
        if src.suffix == ".mp4":
            tmp = out.with_suffix(".frame.jpg")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", str(src), "-frames:v", "1", str(tmp)], check=True, timeout=60)
            src = tmp
        im = Image.open(src).convert("RGB"); im.thumbnail((480, 480)); im.save(out, "JPEG", quality=72, optimize=True)
        if src.name.endswith(".frame.jpg"):
            src.unlink()
        return True
    except Exception:  # noqa: BLE001
        return False


def web_video(src: Path, out: Path) -> bool:
    """A small web MP4 (shorter side at most 480 px, H.264 + AAC, starts playing before it has fully loaded)."""
    if out.exists() and out.stat().st_size > 1000:
        return True
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", "scale='if(gt(iw,ih),-2,min(480,iw))':'if(gt(iw,ih),min(480,ih),-2)'",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(out)],
                       timeout=300)
    return r.returncode == 0 and out.exists()


def first_sentence(t: str) -> str:
    t = (t or "").strip()
    m = re.match(r"(.{12,160}?[.!?])(\s|$)", t)
    return (m.group(1) if m else t[:160]).strip()


def main():
    site = Path(sys.argv[1]); (site / "media/fin").mkdir(parents=True, exist_ok=True)
    # brands whose video ads are published as playable files: --videos="Navi Money,Jupiter" (kept in media/fin/v/videos.txt)
    vlist = site / "media/fin/v/videos.txt"
    arg = next((x.split("=", 1)[1] for x in sys.argv if x.startswith("--videos=")), None)
    if arg is not None:
        vlist.parent.mkdir(parents=True, exist_ok=True); vlist.write_text(arg)
    VIDEO_BRANDS = {b.strip() for b in (vlist.read_text() if vlist.exists() else "").split(",") if b.strip()}
    rows = json.loads((SRC / "ads.json").read_text())
    creator = {}
    for f in SRC.glob("*/nodes.json"):
        if f.parent.name.startswith("_"):
            continue
        for n in json.loads(f.read_text()):
            bc = (n.get("snapshot") or {}).get("branded_content") or {}
            if bc.get("page_name") and bc.get("page_name") != n.get("page_name"):
                creator[str(n.get("ad_archive_id"))] = bc["page_name"].strip()
    reads = json.loads((SRC / "reads.json").read_text())
    ads = []
    for r in rows:
        files = [f for f in (r["Files"] or "").split(" | ") if f]
        thumbs, style, secs, vid = [], "", None, None
        for f in files:
            p = SRC / f
            if p.suffix == ".mp4" and p.exists():
                hh = hashlib.sha256(p.read_bytes()).hexdigest()
                style = (TAGS.get(hh) or {}).get("style", ""); secs = (reads.get(hh) or {}).get("secs")
                vid = (p, hh)          # decided below: all of a brand's videos, or only the ones featured on its pages
                break
        for f in files[:4]:
            p = SRC / f
            if not p.exists():
                continue
            h = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
            if thumb(p, site / f"media/fin/{h}.jpg"):
                thumbs.append([f"media/fin/{h}.jpg", "v" if p.suffix == ".mp4" else "i"])
        # the app's own menu bar shows up in screenshots of the app ("Home Investments Loans Insurance History",
        # "recharge Electricity Credit card More"): interface text, not the ad's message
        img_txt = r["Text on image (English)"] or ""
        if re.search(r"SAFE PAYMENTS|Use to save|\d Offers", img_txt):   # a screenshot of the app: its tab bar isn't the message
            img_txt = re.sub(r"\b(Home|Investments?|Loans|Insurance|History|Credit card|Electricity|Mobile recharge|recharge|More|SAFE PAYMENTS)\b", " ", img_txt, flags=re.I)
        said = " ".join(x for x in (r["Transcript (English)"], img_txt) if x)
        text = " ".join(x for x in (r["Caption"], r["Headline"], r["Link description"], r["Card titles"], said) if x)
        msgs = [k for k, rx in MSG if rx.search(text)]
        if "Hiring" in msgs:          # job posts: their salary and benefits (e.g. health insurance) aren't the brand's message
            msgs = ["Hiring"]
        spoken = " ".join(x for x in (r["Transcript (English)"], r["Caption"], r["Headline"]) if x)
        angles = [k for k, rx in ANG if rx.search(spoken)] if style else []
        k = kind_of(r["Format"], files)
        ads.append({
            "b": r["brand"], "id": r["Library ID"], "url": r["Ad Library link"], "live": r["Status"] == "Active",
            "start": r["Started"], "end": r["Ended"], "days": int(r["Days running"] or 0), "kind": k, "fmt": r["Format"],
            "plat": r["Platforms"], "copies": int(r["Ads using this creative"] or 1), "cta": r["CTA"], "lands": lands(r["Landing URL"], k),
            "landing": r["Landing URL"], "cap": (r["Caption"] or "")[:600], "head": r["Headline"] or "", "cards": (r["Card titles"] or "")[:300],
            "lang": r["Spoken language"] or "", "tx": (r["Transcript (English)"] or "")[:1500], "txo": (r["Transcript (original)"] or "")[:1500],
            "opening": first_sentence(r["Transcript (English)"]) if r["Spoken language"] not in ("", "No speech (music only)") else "",
            "img": (r["Text on image (English)"] or "")[:600], "ocr": (r.get("Text on image (OCR, as printed)") or "")[:600],
            "shows": (r["What the image shows"] or "")[:300], "msgs": msgs, "th": thumbs, "creator": creator.get(r["Library ID"], ""),
            "style": style, "angles": angles, "secs": round(secs) if secs else None, "vid": vid,
        })
    # Playable videos. Brands in VIDEO_BRANDS get all of them. True Balance (about 280 videos) gets only the ones its
    # pages feature: the creator ads row (8 most-used creator creatives) and "Running the longest" (4 longest-live).
    def groups(rows):
        g = {}
        for x in rows:
            k = f'{x["b"]}|{x["th"][0][0] if x["th"] else x["id"]}|{x["cap"][:80]}'
            if k not in g:
                g[k] = {"n": 0, "days": x["days"], "ids": []}
            g[k]["n"] += 1; g[k]["days"] = max(g[k]["days"], x["days"]); g[k]["ids"].append(x["id"])
        return list(g.values())
    featured = set()
    for b in BRANDS:
        a = [x for x in ads if x["b"] == b]
        for g in sorted(groups([x for x in a if x["creator"]]), key=lambda g: (-g["n"], -g["days"]))[:8]:
            featured.update(g["ids"])
        for g in sorted(groups([x for x in a if x["live"]]), key=lambda g: -g["days"])[:4]:
            featured.update(g["ids"])
    for x in ads:
        v = x.pop("vid", None)
        x["vid"] = None
        if v and (x["b"] in VIDEO_BRANDS or x["id"] in featured):
            p, hh = v
            if web_video(p, site / f"media/fin/v/{hh[:16]}.mp4"):
                x["vid"] = f"media/fin/v/{hh[:16]}.mp4"
    # stats per brand: counted from the rows
    stats = {}
    for b in BRANDS:
        a = [x for x in ads if x["b"] == b]
        if not a:
            continue
        spoken = [x for x in a if x["lang"] and not x["lang"].startswith("No speech")]
        stats[b] = {
            "ads": len(a), "live": sum(x["live"] for x in a), "creatives": len({x["th"][0][0] for x in a if x["th"]}),
            "kinds": collections.Counter(x["kind"] for x in a), "langs": collections.Counter(x["lang"] for x in spoken),
            "spoken": len(spoken), "video": sum(any(t[1] == "v" for t in x["th"]) for x in a),
            "msgs": collections.Counter(m for x in a for m in x["msgs"]), "lands": collections.Counter(x["lands"] for x in a),
            "first": min(x["start"] for x in a if x["start"]), "last": max(x["start"] for x in a if x["start"]),
            "live_days": sorted(x["days"] for x in a if x["live"]),
            "new30": sum(1 for x in a if x["start"] and (TODAY - date.fromisoformat(x["start"])).days <= 30),
            "plats": collections.Counter(p.strip() for x in a for p in (x["plat"] or "").split(",") if p.strip()),
        }
    # each brand's page picture from its own ads (the Library's profile image), saved small
    import httpx
    logos = {}
    for b in BRANDS:
        d = SRC / "".join(ch if ch.isalnum() else "-" for ch in b.lower()).strip("-")
        if not (d / "nodes.json").exists():
            continue
        dst = site / f"media/fin/logo-{d.name}.jpg"
        if not dst.exists():
            for n in json.loads((d / "nodes.json").read_text()):
                u = (n.get("snapshot") or {}).get("page_profile_picture_url")
                bc = (n.get("snapshot") or {}).get("branded_content")
                if not u or bc:
                    continue
                try:
                    r = httpx.get(u, timeout=30, follow_redirects=True)
                    if r.status_code == 200 and len(r.content) > 500:
                        from io import BytesIO
                        im = Image.open(BytesIO(r.content)).convert("RGB"); im.thumbnail((96, 96)); im.save(dst, "JPEG", quality=85)
                        break
                except Exception:  # noqa: BLE001
                    continue
        if dst.exists():
            logos[b] = f"media/fin/{dst.name}"
    out = {"asOf": TODAY.isoformat(), "brands": [b for b in BRANDS if b in stats], "messages": [k for k, _ in MESSAGES],
           "angles": [k for k, _ in ANGLES], "styles": ["Creator / presenter to camera", "Skit, creator-style", "Produced ad film", "App demo on a phone",
           "Motion graphics / text card", "Lifestyle or product shot", "AI-generated imagery", "Screen recording of other content"], "ads": ads, "stats": stats, "logos": logos}
    (site / "fintech-data.js").write_text("window.FIN=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(len(ads), "ads;", len(list((site / "media/fin").glob("*.jpg"))), "thumbnails;", round((site / "fintech-data.js").stat().st_size / 1e6, 2), "MB data")
    for b, s in stats.items():
        print(b, {k: (dict(v.most_common(6)) if isinstance(v, collections.Counter) else v) for k, v in s.items() if k != "live_days"},
              "typical live days", s["live_days"][len(s["live_days"]) // 2] if s["live_days"] else None)


if __name__ == "__main__":
    main()

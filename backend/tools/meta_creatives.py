"""Every Meta Ad Library creative for a set of brands: details, the image and video files, and what they say.

  uv run python tools/meta_creatives.py <set.json> [--only brand,...] [--skip-read]

<set.json>: {"name": "fintech", "country": "IN", "brands": {"Navi Money": ["110076520687362"], ...}}
Writes to ~/Desktop/rivalbrief/creatives/<name>/:
  <brand>/nodes.json          the raw Ad Library records (every field the Library gives)
  <brand>/media/<ad id>_<n>.<ext>   every image, video and carousel card, kept (not deleted)
  reads.json                  Groq results keyed by file hash: videos transcribed (Whisper + English), images read
  ads.json, ads.csv           one row per ad: Library details + its files + transcript / image text
Links in the Library expire within hours, so files are downloaded right after each page is scanned.
Re-running resumes: files already saved and creatives already read are not redone.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
IGV = Path.home() / "Desktop/InstagramAnalyticsVersion2"
sys.path.append(str(IGV))   # after the backend, so its app.py never shadows our app package
from core.meta_ad_library import enumerate_page_ads, normalize  # noqa: E402  (the scraper used for the jewellers)

from app import groq  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def slug(s: str) -> str:
    return "".join(ch if ch.isalnum() else "-" for ch in s.lower()).strip("-")


def assets(node: dict) -> list[tuple[str, str]]:
    """(url, kind) for every video, image and carousel card in an ad, best quality first, no repeats."""
    s = node.get("snapshot") or {}
    out, seen = [], set()

    def add(u, k):
        if u and u not in seen:
            seen.add(u); out.append((u, k))
    for v in s.get("videos") or []:
        add(v.get("video_hd_url") or v.get("video_sd_url"), "video")
    for i in s.get("images") or []:
        add(i.get("original_image_url") or i.get("resized_image_url"), "image")
    for c in s.get("cards") or []:
        if c.get("video_hd_url") or c.get("video_sd_url"):
            add(c.get("video_hd_url") or c.get("video_sd_url"), "video")
        else:
            add(c.get("original_image_url") or c.get("resized_image_url"), "image")
    return out


def download(url: str, path: Path) -> bool:
    if path.exists() and path.stat().st_size > 1000:
        return True
    import httpx
    for _ in range(2):
        try:
            r = httpx.get(url, timeout=180, headers=UA, follow_redirects=True)
            if r.status_code == 200 and len(r.content) > 1000:
                path.write_bytes(r.content)
                return True
        except Exception:  # noqa: BLE001
            time.sleep(3)
    return False


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def scan(name: str, pages: list[str], out: Path, log) -> list[dict]:
    nodes = asyncio.run(enumerate_page_ads(pages, active_only=False, max_scrolls=200, log=log))
    nodes = list(nodes.values()) if isinstance(nodes, dict) else list(nodes)
    out.mkdir(parents=True, exist_ok=True)
    (out / "nodes.json").write_text(json.dumps(nodes, ensure_ascii=False))
    log(f"{name}: {len(nodes)} ads; downloading their files")
    media = out / "media"; media.mkdir(exist_ok=True)
    jobs = []
    for n in nodes:
        aid = str(n.get("ad_archive_id"))
        for i, (u, k) in enumerate(assets(n)):
            jobs.append((u, media / f"{aid}_{i}.{'mp4' if k == 'video' else 'jpg'}"))
    with ThreadPoolExecutor(6) as ex:
        ok = list(ex.map(lambda j: download(*j), jobs))
    log(f"{name}: saved {sum(ok)} of {len(jobs)} files")
    return nodes


def small(p: Path, side: int = 768) -> bytes:
    """The image at most `side` px on its longer edge, as JPEG: about a third of the tokens, same words readable."""
    import io
    from PIL import Image
    im = Image.open(p).convert("RGB"); im.thumbnail((side, side))
    b = io.BytesIO(); im.save(b, "JPEG", quality=85); return b.getvalue()


def read_all(base: Path, brands: list[str], log) -> dict:
    R = json.loads((base / "reads.json").read_text()) if (base / "reads.json").exists() else {}
    files = [p for b in brands for p in sorted((base / slug(b) / "media").glob("*")) if p.suffix in (".mp4", ".jpg")]
    todo, hashes = [], {}
    for p in files:
        h = sha(p); hashes[str(p)] = h
        if h not in R or R[h].get("status") == "failed":
            if h not in {x[1] for x in todo}:
                todo.append((p, h))
    todo.sort(key=lambda x: x[0].suffix != '.mp4')   # videos first: Whisper has room; the image model has a daily token cap
    log(f"{len(files)} files, {len(set(hashes.values()))} distinct creatives, {len(todo)} to read")
    g = groq.Groq()
    wait = 60
    images_off = False
    try:
        i = 0
        while i < len(todo):
            p, h = todo[i]
            try:
                if p.suffix == ".mp4":
                    with tempfile.TemporaryDirectory() as tmp:
                        a = Path(tmp) / "a.mp3"
                        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(p), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", str(a)])
                        rec = g.transcribe_file(a) if r.returncode == 0 and a.exists() else {"status": "no_audio"}
                        rec["kind"] = "video"
                else:
                    if images_off:
                        i += 1; continue
                    rec = g.read_image_bytes(small(p)) | {"status": "ok", "kind": "image"}
            except groq.OutOfKeys:
                if 'tokens per day' in getattr(g, 'last_refusal', '') and p.suffix != '.mp4':
                    images_off = True
                    log(f"image model's daily token cap reached at {i}/{len(todo)}: images resume on the next run (after the cap resets)")
                    g.close(); g = groq.Groq(); continue
                # every key hit its per-minute or per-hour limit: wait, then a fresh client (all keys back) retries this item
                log(f"Groq keys rate-limited at {i}/{len(todo)}; waiting {wait // 60} min | {getattr(g, 'last_refusal', '')[:200]}"); time.sleep(wait)
                g.close(); g = groq.Groq(); wait = min(wait * 2, 1200); continue
            except Exception as e:  # noqa: BLE001
                rec = {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:120]}"}
            R[h] = rec; i += 1; wait = 60
            (base / "reads.json").write_text(json.dumps(R, ensure_ascii=False))
            if i % 25 == 0 or i == len(todo):
                log(f"  read {i}/{len(todo)}")
            time.sleep(1.5)
    finally:
        g.close()
    return R


COLS = ["brand", "page", "Library ID", "Ad Library link", "Status", "Started", "Ended", "Days running", "Format", "Platforms",
        "Ads using this creative", "Creator partnership", "Creator page", "Caption language", "Caption", "Headline", "Link description",
        "Card titles", "CTA", "Landing URL", "Landing page type", "Offer %", "Promo code", "AI-generated media", "Files",
        "Spoken language", "Transcript (original)", "Transcript (English)", "Text on image (English)", "What the image shows", "Text on image (OCR, as printed)"]


def table(base: Path, brands: list[str], R: dict) -> None:
    # local EasyOCR (Hindi + English) for images the Groq image model hasn't read yet (its daily token cap)
    OCR = {}
    for f in base.glob("ocr_*.json"):
        OCR.update(json.loads(f.read_text()))
    rows = []
    for b in brands:
        d = base / slug(b)
        if not (d / "nodes.json").exists():
            continue
        for n in json.loads((d / "nodes.json").read_text()):
            a = normalize(n, brand=b)
            aid = str(a["ad_archive_id"])
            fs = sorted((d / "media").glob(f"{aid}_*"), key=lambda p: int(p.stem.split("_")[1]))
            vids = [R.get(sha(p), {}) for p in fs if p.suffix == ".mp4"]
            imgs = [R.get(sha(p), {}) for p in fs if p.suffix == ".jpg"]
            ocr = [OCR.get(sha(p), {}) for p in fs if p.suffix == ".jpg" and R.get(sha(p), {}).get("status") != "ok"]
            v = next((x for x in vids if x.get("status") == "ok"), vids[0] if vids else {})
            spoken = v.get("language") if v.get("status") == "ok" else ("No speech (music only)" if v.get("status") == "no_speech" else "")
            rows.append({"brand": b, "page": a.get("brand_page_name"), "Library ID": aid, "Ad Library link": a["ad_library_url"],
                         "Status": a["status"], "Started": a["started_running"], "Ended": a["ended_running"], "Days running": a["days_active"],
                         "Format": a["display_format"], "Platforms": a["publisher_platforms"], "Ads using this creative": a["collation_count"],
                         "Creator partnership": a["is_creator_partnership"], "Creator page": a["creator_page_name"], "Caption language": a["language"],
                         "Caption": a["body"], "Headline": a["title"], "Link description": a["link_description"], "Card titles": a["card_titles"],
                         "CTA": a["cta_text"], "Landing URL": a["link_url"], "Landing page type": a["landing_page_type"], "Offer %": a["offer_pct"],
                         "Promo code": a["promo_code"], "AI-generated media": a["ai_generated_media"],
                         "Files": " | ".join(str(p.relative_to(base)) for p in fs),
                         "Spoken language": spoken, "Transcript (original)": v.get("original", ""), "Transcript (English)": v.get("english", ""),
                         "Text on image (English)": "\n".join(f"[{i + 1}] {x['text']}" if len(imgs) > 1 else x["text"] for i, x in enumerate(imgs) if x.get("text")),
                         "What the image shows": "\n".join(x.get("shows", "") for x in imgs if x.get("shows"))[:1500],
                         "Text on image (OCR, as printed)": "\n".join(x["text"] for x in ocr if x.get("text"))[:3000]})
    (base / "ads.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    with (base / "ads.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} ads → {base / 'ads.csv'}")


def main():
    cfg = json.loads(Path(sys.argv[1]).read_text())
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--only=")), None)
    base = Path.home() / "Desktop/rivalbrief/creatives" / cfg["name"]
    base.mkdir(parents=True, exist_ok=True)
    log = lambda *a: print(*a, flush=True)  # noqa: E731
    brands = [b for b in cfg["brands"] if not only or b in only]
    for b in brands:
        if "--read-only" in sys.argv:
            break
        scan(b, cfg["brands"][b], base / slug(b), log)
        time.sleep(20)          # the Library rate-limits fast page walks
    R = {} if "--skip-read" in sys.argv else read_all(base, list(cfg["brands"]), log)
    if not R and (base / "reads.json").exists():
        R = json.loads((base / "reads.json").read_text())
    table(base, list(cfg["brands"]), R)


if __name__ == "__main__":
    main()

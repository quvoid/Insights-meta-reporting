"""Transcribe the jewellers' YouTube ads that have no transcript, with Groq's hosted Whisper.

    uv run python tools/groq_transcribe.py --limit 50          # the 50 most-viewed videos still missing one
    uv run python tools/groq_transcribe.py --brand grt --limit 20
    uv run python tools/groq_transcribe.py --dry-run           # list what would be done, call nothing
    uv run python tools/groq_transcribe.py --boosted --limit 400   # also the boosted channel videos the audit only
                                                                   # labelled "Regional South" (Tamil or Telugu), to hear which

Uses every Groq key it finds: GROQ_API_KEY, backend/.env, then ~/Downloads/AdTrack/_shared/.groq_key1-4
(values never printed), rotating to the next key when one is rate-limited. Downloads audio with yt-dlp,
transcribes it in its own language (whisper-large-v3-turbo), and when it isn't English, also asks Whisper
for an English translation (whisper-large-v3) so the Insights keyword analysis can read it.

Results go to <dashboard>/transcripts/groq.json, keyed by YouTube video id, saved after every video so a
run can stop and resume. The generated regional-data files are never modified.

Rate limits: a rate-limited key is set aside for the rest of the run; when every key is limited the run
stops with a message to resume later. Three failures in a row also stop it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

DASH = Path(os.environ.get("RB_DATA_DIR", Path(__file__).resolve().parents[2] / "dashboard"))
OUT = DASH / "transcripts" / "groq.json"
BRANDS = ["malabar", "grt", "thangamayil", "kalyan-jewellers", "joy-alukkas", "jos-alukkas", "bhima", "khazana", "lalitha"]
API = "https://api.groq.com/openai/v1/audio"
TRANSCRIBE_MODEL, TRANSLATE_MODEL = "whisper-large-v3-turbo", "whisper-large-v3"
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


SHARED_KEYS = [Path.home() / f"Downloads/AdTrack/_shared/.groq_key{i}" for i in range(1, 5)]  # the lookup service's rotation


def groq_keys() -> list[str]:
    """Every Groq key available: the environment, backend/.env, then the shared key files. Values are never printed."""
    keys = [os.environ.get("GROQ_API_KEY", "")]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            m = re.match(r"\s*(?:RB_)?GROQ_API_KEY\s*=\s*(.+)\s*$", line)
            if m:
                keys.append(m.group(1).strip().strip('"').strip("'"))
    for f in SHARED_KEYS:
        if f.exists():
            keys.append(f.read_text().strip())
    keys = list(dict.fromkeys(k for k in keys if k))
    if not keys:
        sys.exit("No Groq key found (GROQ_API_KEY, backend/.env or _shared/.groq_key1-4).")
    return keys


def vid(url: str) -> str | None:
    m = re.search(r"(?:youtu\.be/|v=|shorts/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else None


def todo(brands: list[str], include_music: bool, include_boosted: bool = False) -> list[dict]:
    """Videos still without a usable transcript, most-viewed first."""
    out = []
    for b in brands:
        d = json.loads((DASH / "regional-data" / f"{b}.json").read_text())
        if include_boosted and d.get("ya"):
            # Boosted channel videos the audit marked only "Regional South": the audio decides Tamil, Telugu, or neither.
            heard = {vid(r[d["yt"]["cols"].index("YouTube URL")]) for r in d["yt"]["rows"]
                     if str(r[d["yt"]["cols"].index("Spoken language")] or "").strip() and not str(r[d["yt"]["cols"].index("Spoken language")]).startswith("—")}
            ca = d["ya"]["cols"]
            for r in d["ya"]["rows"]:
                v = vid(r[ca.index("YouTube URL")])
                if v and v not in heard and re.search(r"regional south", str(r[ca.index("Language")] or ""), re.I):
                    out.append({"id": v, "brand": b, "url": r[ca.index("YouTube URL")], "views": float(r[ca.index("View Count")] or 0), "title": str(r[ca.index("Campaign Title")] or "")})
        c = d["yt"]["cols"]
        for r in d["yt"]["rows"]:
            t = str(r[c.index("Transcript (English)")] or "")
            missing = t in ("", "None") or t.startswith("(YouTube refused")
            if include_music and t.startswith("(Music only"):
                missing = True
            v = vid(r[c.index("YouTube URL")])
            if missing and v:
                out.append({"id": v, "brand": b, "url": r[c.index("YouTube URL")], "views": float(r[c.index("Views")] or 0),
                            "title": r[c.index("YouTube title")]})
    seen, uniq = set(), []
    for x in sorted(out, key=lambda x: -x["views"]):
        if x["id"] not in seen:
            seen.add(x["id"])
            uniq.append(x)
    return uniq


def audio(url: str, folder: str) -> Path | None:
    """Small mono mp3 (well under Groq's 25 MB limit). None if YouTube won't give it."""
    tpl = str(Path(folder) / "%(id)s.%(ext)s")
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "--no-playlist", "-f", "bestaudio/best", "-x",
                        "--audio-format", "mp3", "--postprocessor-args", "ffmpeg:-ac 1 -ar 16000 -b:a 32k", "-o", tpl, url],
                       capture_output=True, text=True, timeout=180)
    files = list(Path(folder).glob("*.mp3"))
    if r.returncode != 0 or not files:
        return None
    return files[0]


FILLER = re.compile(r"\b(foreign|thank you for watching|subscribe|music|applause|ah+|oh+|la la)\b", re.I)


def clear_speech(text: str) -> bool:
    """Whisper invents filler over music ("foreign foreign", "Ah, ah"). Real speech has varied words."""
    words = [w.strip(".,!?\"'()-") for w in text.lower().split()]  # spaces, so Devanagari/Tamil vowel marks don't split words
    words = [w for w in words if w]
    if len(words) < 6:  # "Thank you. Thanks for watching!" is Whisper's stock invention over silence
        return False
    if re.fullmatch(r"[\s\W]*(thank you|thanks for watching|please subscribe|music|foreign)[\s\W\w]{0,40}", text.strip(), re.I):
        return False
    filler = len(FILLER.findall(text))
    return len(set(words)) / len(words) >= 0.35 and filler / len(words) < 0.3


class Stop(Exception):
    pass


class Keys:
    """Rotates through the keys: a rate-limited or rejected key is set aside and the next one is used."""
    def __init__(self, keys: list[str]):
        self.keys, self.i, self.out = keys, 0, set()

    def current(self) -> str:
        return self.keys[self.i]

    def drop(self, why: str):
        self.out.add(self.i)
        left = [j for j in range(len(self.keys)) if j not in self.out]
        if not left:
            raise Stop(f"All {len(self.keys)} Groq keys are {why}. Stopping; run again later to resume.")
        self.i = left[0]
        print(f"  key {len(self.out)} of {len(self.keys)} is {why}; switching to the next one", flush=True)


def call(client: httpx.Client, keys: Keys, endpoint: str, path: Path, model: str) -> dict:
    while True:  # ends: a success, or Keys.drop raising Stop once every key is spent
        with path.open("rb") as f:
            resp = client.post(f"{API}/{endpoint}", headers={"Authorization": f"Bearer {keys.current()}"},
                               files={"file": (path.name, f, "audio/mpeg")},
                               data={"model": model, "response_format": "verbose_json", "temperature": "0"})
        if resp.status_code == 429:
            keys.drop("rate-limited")
            continue
        if resp.status_code in (401, 403):
            keys.drop("rejected")
            continue
        resp.raise_for_status()
        return resp.json()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=25, help="videos to do this run (most-viewed first)")
    ap.add_argument("--brand", action="append", choices=BRANDS, help="only these brands (repeatable)")
    ap.add_argument("--include-music", action="store_true", help="also retry videos marked music-only")
    ap.add_argument("--boosted", action="store_true", help="also the boosted videos labelled only 'Regional South'")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    queue = [x for x in todo(a.brand or BRANDS, a.include_music, a.boosted) if x["id"] not in done][: a.limit]
    print(f"{len(queue)} videos to transcribe this run ({len(done)} already done).", flush=True)
    if a.dry_run:
        for x in queue:
            print(f"  {x['brand']:16} {int(x['views']):>12,}  {x['title'][:70]}")
        return

    keys = Keys(groq_keys())
    print(f"Using {len(keys.keys)} Groq key(s), rotating when one is rate-limited.", flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fails = 0
    with httpx.Client(timeout=120) as client:
        for i, x in enumerate(queue, 1):
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    path = audio(x["url"], tmp)
                    if not path:
                        done[x["id"]] = {"brand": x["brand"], "status": "download_failed", "at": datetime.now(timezone.utc).isoformat()}
                        print(f"[{i}/{len(queue)}] {x['id']} {x['brand']}: YouTube wouldn't give the audio", flush=True)
                        continue
                    t = call(client, keys, "transcriptions", path, TRANSCRIBE_MODEL)
                    text, lang = (t.get("text") or "").strip(), (t.get("language") or "").lower()
                    rec = {"brand": x["brand"], "status": "ok" if text and clear_speech(text) else "no_speech", "language": lang, "original": text,
                           "english": text if lang in ("en", "english") else "", "secs": t.get("duration"), "model": TRANSCRIBE_MODEL,
                           "at": datetime.now(timezone.utc).isoformat()}
                    if rec["status"] == "ok" and not rec["english"]:
                        tr = call(client, keys, "translations", path, TRANSLATE_MODEL)
                        rec["english"] = (tr.get("text") or "").strip()
                    done[x["id"]] = rec
                    fails = 0
                    print(f"[{i}/{len(queue)}] {x['id']} {x['brand']}: {rec['status']} ({lang or '?'}) {rec['english'][:70]}", flush=True)
                except Stop as e:
                    print(str(e), flush=True)
                    break
                except Exception as e:  # noqa: BLE001  (one bad video shouldn't end the run, three in a row should)
                    fails += 1
                    print(f"[{i}/{len(queue)}] {x['id']} {x['brand']}: error {type(e).__name__}: {str(e)[:120]}", flush=True)
                    if fails >= 3:
                        print("Three failures in a row. Stopping.", flush=True)
                        break
                finally:
                    OUT.write_text(json.dumps(done, ensure_ascii=False, indent=1))
            time.sleep(3.2)  # stay under ~20 requests a minute
    ok = sum(1 for v in done.values() if v.get("status") == "ok")
    print(f"Saved {OUT} · {ok} transcripts in total.", flush=True)


if __name__ == "__main__":
    main()

"""Groq helpers for the collectors: Whisper transcripts of ad audio and text read off ad images.

Keys come from RB_GROQ_KEYS (comma separated, env file only) and rotate when one is rate-limited.
Downloaded media lives in a temporary folder and is gone when the call returns.
Same rules as tools/groq_transcribe.py: Whisper invents filler over music, so clear_speech() decides
whether a transcript is real speech; anything else is stored as no_speech, never as words.
"""
from __future__ import annotations

import base64
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

from .config import settings

API = "https://api.groq.com/openai/v1"
TRANSCRIBE_MODEL = "whisper-large-v3-turbo"
TRANSLATE_MODEL = "whisper-large-v3"
VISION_MODEL = "qwen/qwen3.8-27b"   # the vision model these keys can use (checked 2026-11-16)
FILLER = re.compile(r"\b(foreign|thank you for watching|subscribe|music|applause|ah+|oh+|la la)\b", re.I)
LANG = {"ta": "Tamil", "te": "Telugu", "ml": "Malayalam", "kn": "Kannada", "hi": "Hindi", "mr": "Marathi", "bn": "Bengali",
        "gu": "Gujarati", "pa": "Punjabi", "en": "English", "ur": "Urdu", "or": "Odia"}


class OutOfKeys(Exception):
    """Every key is rate-limited or rejected: stop for now and resume on the next run."""


def keys() -> list[str]:
    return [k.strip() for k in settings.groq_keys.split(",") if k.strip()]


def configured() -> bool:
    return bool(keys())


def language_name(code: str | None) -> str:
    c = (code or "").lower()
    return LANG.get(c) or LANG.get(c[:2]) or (c.title() if c else "")


def clear_speech(text: str) -> bool:
    """Whisper invents filler over music ("foreign foreign", "Ah, ah"). Real speech has varied words."""
    words = [w.strip(".,!?\"'()-") for w in text.lower().split()]
    words = [w for w in words if w]
    if len(words) < 6:
        return False
    if re.fullmatch(r"[\s\W]*(thank you|thanks for watching|please subscribe|music|foreign)[\s\W\w]{0,40}", text.strip(), re.I):
        return False
    return len(set(words)) / len(words) >= 0.35 and len(FILLER.findall(text)) / len(words) < 0.3


class Groq:
    """One client per job. Rotates keys: a rate-limited or rejected key is set aside for the rest of the job."""

    def __init__(self):
        self.keys, self.i, self.out = keys(), 0, set()
        if not self.keys:
            raise OutOfKeys("No Groq keys configured (RB_GROQ_KEYS)")
        self.http = httpx.Client(timeout=120)

    def close(self):
        self.http.close()

    def _drop(self):
        self.out.add(self.i)
        left = [j for j in range(len(self.keys)) if j not in self.out]
        if not left:
            raise OutOfKeys(f"All {len(self.keys)} Groq keys are rate-limited")
        self.i = left[0]

    def _post(self, path: str, **kw) -> dict:
        for _ in range(len(self.keys) * 2 + 2):
            r = self.http.post(f"{API}/{path}", headers={"Authorization": f"Bearer {self.keys[self.i]}"}, **kw)
            if r.status_code in (401, 403, 429):
                self.last_refusal = f"{r.status_code} {r.text[:240]}"   # which limit, for the logs (no key in it)
                self._drop()
                continue
            if r.status_code >= 500:
                time.sleep(5)
                continue
            r.raise_for_status()
            return r.json()
        raise OutOfKeys("Groq kept refusing")

    def _audio_call(self, endpoint: str, path: Path, model: str) -> dict:
        def send():
            with path.open("rb") as f:
                return self._post(f"audio/{endpoint}", files={"file": (path.name, f, "audio/mpeg")},
                                  data={"model": model, "response_format": "verbose_json", "temperature": "0"})
        return send()

    def transcribe_file(self, path: Path) -> dict:
        """{status: ok|no_speech, language, original, english, secs}. English comes from Whisper's translation."""
        t = self._audio_call("transcriptions", path, TRANSCRIBE_MODEL)
        text, lang = (t.get("text") or "").strip(), (t.get("language") or "").lower()
        rec = {"status": "ok" if text and clear_speech(text) else "no_speech", "language": language_name(lang),
               "original": text if text and clear_speech(text) else "", "english": "", "secs": t.get("duration")}
        if rec["status"] == "ok":
            rec["english"] = text if lang in ("en", "english") else (self._audio_call("translations", path, TRANSLATE_MODEL).get("text") or "").strip()
        return rec

    def read_search_ad(self, url: str) -> dict:
        """A Google text ad served as a picture: its headline and description, without the interface labels."""
        prompt = ("This is a screenshot of a Google search ad. Reply in exactly two lines, in English.\n"
                  "HEADLINE: the ad's headline.\nDESCRIPTION: the ad's description text.\n"
                  "Leave out interface labels such as Sponsored, Collapsed ad, Expanded ad, menu icons and the site address.")
        out = self._vision(url, prompt)
        h = re.search(r"HEADLINE:\s*(.*?)(?:\n|$)", out)
        d = re.search(r"DESCRIPTION:\s*(.*)", out, re.S)
        return {"headline": h.group(1).strip() if h else "", "description": d.group(1).strip() if d else ""}

    def _vision(self, url: str, prompt: str) -> str:
        img = self.http.get(url, timeout=30, follow_redirects=True)
        img.raise_for_status()
        b64 = base64.b64encode(img.content[:4_000_000]).decode()
        j = self._post("chat/completions", json={"model": VISION_MODEL, "temperature": 0, "max_tokens": 1200, "messages": [
            {"role": "user", "content": [{"type": "text", "text": prompt},
                                         {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]}]})
        return re.sub(r"<think>.*?</think>", "", j["choices"][0]["message"]["content"] or "", flags=re.S).strip()

    def read_image(self, url: str) -> dict:
        """Text printed on an ad image (in English) and one line on what it shows. One image per call (Groq's limit)."""
        img = self.http.get(url, timeout=30, follow_redirects=True)
        img.raise_for_status()
        return self.read_image_bytes(img.content)

    def read_image_bytes(self, content: bytes) -> dict:
        """read_image for an image already on disk (e.g. a saved ad creative)."""
        b64 = base64.b64encode(content[:4_000_000]).decode()
        prompt = ("Read this advertisement image. Reply in exactly two lines.\n"
                  "TEXT: every word printed on the image, translated to English if it is not English (or NONE).\n"
                  "SHOWS: one short sentence describing what the image shows.")
        j = self._post("chat/completions", json={"model": VISION_MODEL, "temperature": 0, "max_tokens": 1200, "messages": [
            {"role": "user", "content": [{"type": "text", "text": prompt},
                                         {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]}]})
        out = re.sub(r"<think>.*?</think>", "", j["choices"][0]["message"]["content"] or "", flags=re.S).strip()
        text = re.search(r"TEXT:\s*(.*?)(?:\n\s*SHOWS:|$)", out, re.S)
        shows = re.search(r"SHOWS:\s*(.*)", out, re.S)
        t = (text.group(1).strip() if text else "").strip()
        return {"text": "" if t.upper().startswith("NONE") else t, "shows": shows.group(1).strip() if shows else ""}


def download_audio(url: str, folder: str) -> Path | None:
    """Small mono mp3 from a YouTube page or a direct video URL (well under Groq's 25 MB limit). None on failure."""
    tpl = str(Path(folder) / "a.%(ext)s")
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "--no-playlist", "-f", "bestaudio/best", "-x",
                        "--audio-format", "mp3", "--postprocessor-args", "ffmpeg:-ac 1 -ar 16000 -b:a 32k", "-o", tpl, url],
                       capture_output=True, text=True, timeout=240)
    files = list(Path(folder).glob("a.mp3"))
    return files[0] if r.returncode == 0 and files else None


def transcribe_url(g: Groq, url: str) -> dict:
    """Download, transcribe, delete. {status: ok|no_speech|download_failed, ...}."""
    with tempfile.TemporaryDirectory() as tmp:
        path = download_audio(url, tmp)
        if not path:
            return {"status": "download_failed"}
        return g.transcribe_file(path)

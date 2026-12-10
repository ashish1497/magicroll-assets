"""Voice input: speech -> script text with Gemini audio (GEMINI_API_KEY).

Keeps the spoken language's own script (Devanagari, Kannada, Telugu, Tamil; Hinglish in Roman script),
adds punctuation, one sentence per line, never translates. Audio stays in memory; only the transcript
is cached (keyed by a hash of the audio). Every failure returns a friendly message, never raises.
"""
import base64
import hashlib
import io
import logging
import re
import wave

import requests

from . import cache
from .config import env, has
from .llm import GEMINI_API, gemini_models, parse_json

log = logging.getLogger(__name__)

LANGS = ["Auto", "English", "Hindi", "Kannada", "Telugu", "Tamil", "Hinglish (code-mixed)"]
SCRIPT_OF = {"English": "Latin script", "Hindi": "Devanagari script", "Kannada": "Kannada script",
             "Telugu": "Telugu script", "Tamil": "Tamil script",
             "Hinglish (code-mixed)": "Roman (Latin) script, Hindi and English words as spoken"}
MIN_SECONDS = 2.0
TTL_S = 24 * 3600

MSG = {
    "no_audio": "No audio recorded. Tap the mic, read the script, then stop.",
    "too_short": "That recording is under 2 seconds. Record the full script and try again.",
    "no_speech": "No speech detected. Try again a little closer to the mic.",
    "failed": "Couldn't transcribe that recording. Try again, or type the script.",
    "no_key": "Voice input needs a Gemini key.",
}

SYSTEM = """You transcribe a short spoken news script from an Indian newsroom. Output JSON only:
{{"language": "English" | "Hindi" | "Kannada" | "Telugu" | "Tamil" | "Hinglish" | "other",
 "no_speech": true/false,
 "text": "the transcript"}}
Rules:
- Write exactly what was said. NEVER translate. NEVER summarise or add words.
- Keep the spoken language's own script: Hindi in Devanagari, Kannada in Kannada script, Telugu in Telugu
  script, Tamil in Tamil script, English in Latin script. Hinglish (Hindi-English code-mixing) in Roman
  script as spoken, e.g. "Aaj subah market mein aag lag gayi".
- Add punctuation (Hindi may use ।). Put each sentence on its own line.
- Keep names of places, people and numbers exactly as spoken.
{hint}"""


def available() -> bool:
    return has("GEMINI_API_KEY")


def duration_s(audio: bytes):
    """Length of a WAV recording in seconds; None when it is not WAV (then the length check is skipped)."""
    try:
        with wave.open(io.BytesIO(audio)) as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        return None


def one_sentence_per_line(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", (text or "").strip())
    parts = re.split(r"(?<=[.!?।॥])\s+", text.replace("\r", ""))
    lines = [ln.strip() for p in parts for ln in p.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def _call(audio: bytes, mime: str, language: str) -> dict:
    hint = (f"The speaker chose: {language}. Write it in {SCRIPT_OF[language]}."
            if language in SCRIPT_OF else "Detect the language yourself.")
    body = {"systemInstruction": {"parts": [{"text": SYSTEM.format(hint=hint)}]},
            "contents": [{"role": "user", "parts": [
                {"inline_data": {"mime_type": mime, "data": base64.b64encode(audio).decode()}},
                {"text": "Transcribe this recording."}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0,
                                 "maxOutputTokens": 4096}}
    model = gemini_models()["fast"]
    hdrs = {"x-goog-api-key": env("GEMINI_API_KEY"), "Content-Type": "application/json"}
    r = requests.post(f"{GEMINI_API}/models/{model}:generateContent", json=body, headers=hdrs, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"Gemini HTTP {r.status_code}")
    cands = r.json().get("candidates") or []
    parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
    data = parse_json("".join(p.get("text", "") for p in parts if not p.get("thought")))
    if not isinstance(data, dict):
        raise ValueError("no JSON in reply")
    return data


def transcribe(audio, mime: str = "audio/wav", language: str = "Auto") -> dict:
    """-> {"text", "language", "error"}; error is a friendly message ('' on success). Never raises."""
    out = {"text": "", "language": "", "error": ""}
    if not available():
        return {**out, "error": MSG["no_key"]}
    if not audio:
        return {**out, "error": MSG["no_audio"]}
    d = duration_s(audio)
    if d is not None and d < MIN_SECONDS:
        return {**out, "error": MSG["too_short"]}
    key = cache.make_key("voice", {"audio": hashlib.sha1(audio).hexdigest(), "lang": language})
    hit = cache.get(key, ttl_s=TTL_S, ns="voice")
    if isinstance(hit, dict):
        return hit
    data = None
    for _ in range(2):
        try:
            data = _call(audio, mime or "audio/wav", language)
            break
        except Exception as e:
            log.warning("transcription failed: %s", type(e).__name__)
    if data is None:
        return {**out, "error": MSG["failed"]}
    text = one_sentence_per_line(str(data.get("text") or ""))
    if data.get("no_speech") or not text:
        return {**out, "error": MSG["no_speech"]}
    lang = str(data.get("language") or "").strip()
    if language != "Auto" and lang.lower() in ("", "other"):
        lang = language
    res = {"text": text, "language": "Hinglish" if lang.lower().startswith("hinglish") else lang.title(),
           "error": ""}
    cache.put(key, res, ns="voice")
    return res

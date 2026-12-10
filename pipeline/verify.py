"""Verification: keyword pre-filter, deterministic date check, Haiku vision check."""
import base64
import io
import logging
import re
from datetime import datetime

import requests
from PIL import Image

from . import cache
from .config import HTTP_TIMEOUT, IST, MODEL_FAST, headers
from .llm import active_provider, call_json

log = logging.getLogger(__name__)
STOP = {"the", "a", "an", "of", "in", "at", "on", "and", "to", "for", "india", "city", "area", "road"}


def keywords(inc) -> tuple[set, set]:
    """(place words, event/object words), lowercase tokens >= 3 chars."""
    def toks(items):
        out = set()
        for s in items:
            for w in re.findall(r"[^\W\d_]{3,}", (s or "").lower()):
                if w not in STOP:
                    out.add(w)
        return out
    loc = inc.location
    place = toks([loc.place, loc.area, loc.city] + list(inc.places))
    event = toks([inc.event_type] + list(inc.objects))
    return place, event


def keyword_score(c, inc) -> int:
    place, event = keywords(inc)
    text = " ".join([c.title, c.description, c.owner if c.kind == "page" else ""]).lower()
    return 2 * sum(1 for w in place if w in text) + sum(1 for w in event if w in text)


def on_story(c, inc) -> bool:
    """Text mentions a specific place word AND an event/object word (for search-engine page hits)."""
    place, event = keywords(inc)
    if inc.location.state:
        place.discard(inc.location.state.lower())
    event |= set(re.findall(r"[^\W\d_]{3,}", (inc.event_type or "").lower()))
    text = " ".join([c.title, c.description]).lower()
    return any(w in text for w in place) and any(w in text for w in event)


META_LABELS = {"commons": ("Commons DateTimeOriginal", "Commons upload timestamp"),
               "injected": ("Commons DateTimeOriginal", "Commons upload timestamp"),
               "openverse": ("taken date", "Openverse index date"),
               "youtube": ("recorded date", "YouTube publishedAt"),
               "exa_official": ("image date", "page publish date")}


def add_check(c, name: str) -> None:
    checks = getattr(c, "checks", None)
    if checks is None:
        c.checks = checks = []
    if name not in checks:
        checks.append(name)


def add_evidence(c, check: str, date: str, detail: str = "", link: str = "") -> None:
    ev = getattr(c, "evidence", None)
    if ev is None:
        c.evidence = ev = []
    ev.append({"check": check, "date": date, "detail": detail, "link": link})


def earliest_evidence(c) -> dict:
    ev = [e for e in (getattr(c, "evidence", None) or []) if e.get("date")]
    return min(ev, key=lambda e: e["date"]) if ev else {}


def date_check(c, inc) -> None:
    """Metadata backdate check, run on EVERY image candidate (social posts have no media we read).
    Records the dates as evidence; flags only INCIDENT visuals whose earliest date predates the incident
    (context visuals are archival by nature)."""
    if c.kind == "social_post" or c.source in ("instagram", "exa_social"):
        return
    add_check(c, "metadata")
    taken_lbl, posted_lbl = META_LABELS.get(c.source, ("taken date", "published date"))
    for lbl, ts in ((taken_lbl, c.taken_at), (posted_lbl, c.posted_at)):
        if not ts:
            continue
        try:
            d = datetime.fromisoformat(ts).astimezone(IST).date().isoformat()
        except Exception:
            continue
        add_evidence(c, "metadata", d, lbl, c.landing_url)
    first = earliest_evidence(c)
    if c.category == "incident" and first and inc.incident_date and first["date"] < inc.incident_date:
        if "predates_incident" not in c.flags:
            c.flags.append("predates_incident")


VISION_SYSTEM = """You check one image for a newsroom. Story: {summary}
Places: {places}. Objects: {objects}.
Return ONLY JSON: {{"relevance": 0-10 (how well this image fits the story or its place/objects),
"category": "incident" if it shows the event itself happening/aftermath, else "context",
"description": "<= 15 words, factual, our own words",
"watermark": true/false (visible agency/stock/TV channel logo or watermark text),
"watermark_text": "",
"ai_suspected": true/false (signs of AI generation or heavy manipulation),
"ai_reason": "",
"clarity": 0-10,
"looks_older": true/false (signage, vehicles, clothing, weather or season suggest an older or different event),
"older_reason": "<= 12 words, only if looks_older"}}
Relevance guide: 8-10 shows the exact place/event; 6-7 clearly shows the same kind of place or a key object
(e.g. fire tender, the city's market); 0-5 unrelated or generic."""


def _fetch_b64(url: str) -> tuple[str, str]:
    r = requests.get(url, headers=headers(), timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    im = Image.open(io.BytesIO(r.content)).convert("RGB")
    im.thumbnail((640, 640))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode(), "image/jpeg"


# Only these sources' preview images may be fetched (into memory, never to disk). Never social media.
FETCHABLE_SOURCES = {"commons", "openverse", "youtube", "exa_official", "injected"}


def can_fetch(c) -> bool:
    return (c.kind != "social_post" and bool(c.preview_url) and c.source in FETCHABLE_SOURCES)


def vision_check(c, inc) -> dict:
    """Mutates c (relevance, description, category, flags). Returns meta. Never raises.
    Never called on social posts (no media download for social)."""
    if not can_fetch(c):
        return {"error": "no fetchable image"}
    inc_hash = "|".join([inc.event_type, inc.location.city, inc.location.area, inc.incident_date]).lower()
    vkey = cache.make_key("vision", {"url": c.preview_url, "inc": inc_hash, "v": 2})  # v2: looks_older
    data = cache.get(vkey, ttl_s=None, ns="vision")
    if isinstance(data, dict):
        _apply_vision(c, data)
        return {"cached": True, "error": ""}
    try:
        data_b64, mt = _fetch_b64(c.preview_url)
        img = {"type": "image", "source": {"type": "base64", "media_type": mt, "data": data_b64}}
    except Exception as e:
        log.warning("image fetch failed for %s: %s", c.id, type(e).__name__)
        if active_provider() != "anthropic":  # Gemini needs bytes; it never fetches URLs itself
            c.flags.append("vision_failed")
            return {"error": f"image fetch failed: {type(e).__name__}"}
        img = {"type": "image", "source": {"type": "url", "url": c.preview_url}}
    system = VISION_SYSTEM.format(summary=inc.summary_en, places=", ".join(inc.places) or "-",
                                  objects=", ".join(inc.objects) or "-")
    content = [img, {"type": "text", "text": f"Title from source: {c.title[:120]}"}]
    data, meta = call_json(MODEL_FAST, system, content, max_tokens=1000, timeout_s=20, retries=1)
    if not isinstance(data, dict):
        c.flags.append("vision_failed")
        return meta
    cache.put(vkey, data, ns="vision")  # same image + same incident -> same verdict forever
    _apply_vision(c, data)
    return meta


def _apply_vision(c, data: dict) -> None:
    add_check(c, "vision")
    if data.get("looks_older"):
        c.vision_note = str(data.get("older_reason") or "details suggest an older or different event")[:100]
    try:
        c.relevance = float(data.get("relevance", 0))
    except Exception:
        c.relevance = 0.0
    if data.get("description"):
        c.description = str(data["description"])[:120]
    if data.get("category") in ("incident", "context") and c.source in ("commons", "openverse"):
        c.category = data["category"]
    if data.get("watermark"):
        c.flags.append("watermark")
        if data.get("watermark_text"):
            c.description += f" (watermark: {str(data['watermark_text'])[:30]})"
    if data.get("ai_suspected"):
        c.flags.append("ai_suspected")
        c.label_reason = str(data.get("ai_reason", ""))[:120]
    if c.relevance < 5:
        c.flags.append("low_relevance")
    elif c.relevance <= 6:
        c.flags.append("borderline_relevance")

"""Script (any language) -> Incident, via Claude. Sonnet first, Haiku fallback."""
import logging
import re

from . import cache
from .config import MODEL_FAST, MODEL_SMART, now_ist, today_ist
from .llm import call_json
from .models import Incident

log = logging.getLogger(__name__)

SYSTEM = """You extract structured facts from a short news script for a newsroom video tool.
Return ONLY one JSON object, no prose, no code fences. Schema:
{
 "is_news_incident": true/false. Be lenient: true for ANY event or announcement with a place or a time (accident, fire,
   protest, rally, weather alert, crime, announcement, inauguration, traffic, outage…). false ONLY for clearly non-news
   text: recipes, poems, song lyrics, code, ads, product copy, random chat.
 "event_type": "short noun, e.g. fire, flood, accident, protest, collapse",
 "summary_en": "one English sentence",
 "language": "language name of the script, e.g. English, Hindi, Kannada, Tamil, Hinglish",
 "location": {"place": "", "area": "", "city": "", "state": ""},
 "incident_date": "YYYY-MM-DD",
 "time_of_day": "morning|afternoon|evening|night|unknown",
 "people": ["named people or roles, e.g. fire officials"],
 "places": ["named places"],
 "objects": ["concrete visual objects, e.g. fire tenders, building"],
 "script_lines": ["each sentence of the script, original language and wording"],
 "queries_context": ["4-6 short ENGLISH image-search queries for the place/objects, NO event words"],
 "queries_incident": ["3-4 short queries for the event itself: English plus one in the script's language if not English"],
 "hashtags": ["max 3 lowercase, no '#', most specific first"]
}
Rules: context queries describe what the place/objects look like on any day (e.g. "KR Market Bengaluru",
"fire tender India"); never include words like fire/accident in context queries.
Always fill the queries even if is_news_incident is false (the editor may choose to run anyway).
If the date is not stated assume TODAY_DATE. If no location is stated leave fields empty, do not invent.
Write location fields and places in their standard English spelling as used on maps and in English news
(e.g. Tamil "சல்தான்" for a Surat road → "Chalthan", "ಬೆಂಗಳೂರು" → "Bengaluru"), never a letter-by-letter transliteration.
Fill state if you know it for the city. Keep queries short (2-5 words)."""


def _split_lines(script: str) -> list:
    parts = re.split(r"(?<=[.!?।])\s+|\n+", script.strip())
    return [p.strip() for p in parts if p.strip()]


def extract(script: str) -> tuple[Incident, list]:
    """Returns (Incident, trace_entries). Never raises.
    Cached per script for 6 h so re-runs reuse the same hashtags (Instagram quota) and queries."""
    trace = []
    ckey = cache.make_key("extract-v4", {"script": script.strip(), "day": today_ist()})  # v4: lenient news gate + standard English place spellings
    hit = cache.get(ckey, ttl_s=6 * 3600, ns="extract")
    if isinstance(hit, dict):
        trace.append({"step": "extract (cached)", "ms": 0, "count": 1, "note": "same script seen in last 6 h"})
        return Incident.from_dict(hit), trace
    system = SYSTEM.replace("TODAY_DATE", today_ist())
    content = f"Today in India (IST) is {now_ist():%A %d %B %Y, %H:%M}.\n\nSCRIPT:\n{script.strip()}"
    data, meta = call_json(MODEL_SMART, system, content, max_tokens=1500, timeout_s=30, retries=1)
    trace.append({"step": f"extract ({meta['model']})", "ms": meta["ms"], "count": 1 if data else 0,
                  "note": meta["error"] or f"{meta['attempts']} attempt(s), {meta['input_tokens']}+{meta['output_tokens']} tok"})
    if not isinstance(data, dict):
        log.warning("Smart-model extraction failed (%s); falling back to the fast model", meta["error"])
        data, meta = call_json(MODEL_FAST, system, content, max_tokens=1500, timeout_s=30, retries=1)
        trace.append({"step": f"extract fallback ({meta['model']})", "ms": meta["ms"], "count": 1 if data else 0,
                      "note": meta["error"] or f"smart model failed, used fast model; {meta['input_tokens']}+{meta['output_tokens']} tok"})
    if not isinstance(data, dict):
        inc = Incident(summary_en=script.strip()[:200], incident_date=today_ist(),
                       script_lines=_split_lines(script), language="unknown")
        trace.append({"step": "extract failed", "ms": 0, "count": 0, "note": "both models failed; no queries"})
        return inc, trace
    inc = Incident.from_dict(data)
    inc.incident_date = inc.incident_date or today_ist()
    if not inc.script_lines:
        inc.script_lines = _split_lines(script)
    inc.hashtags = [h.lower().lstrip("#").replace(" ", "") for h in inc.hashtags][:3]
    inc.queries_context = [q for q in inc.queries_context if q][:6]
    inc.queries_incident = [q for q in inc.queries_incident if q][:4]
    cache.put(ckey, inc.to_dict(), ns="extract")
    return inc, trace

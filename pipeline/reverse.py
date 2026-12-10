"""Reverse image "seen before?" check via SerpAPI Google Lens.

Only the top 5 incident images NOT hosted on Wikimedia (Lens cannot fetch upload.wikimedia.org) are sent:
YouTube thumbnails, official-page images, Openverse/Flickr. Social media is never sent.
Uses Lens EXACT matches (the same image elsewhere), not visually similar ones: similar images produced false
"seen before" hits (a different cold-wave story on a news site). An exact match on a blocklisted agency/news domain, or on a page dated before the incident, sets the
seen_before flag with evidence; rights.py then rejects the item. Results are cached per image URL.
"""
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from .config import env, has
from .net import get_json, parse_dt
from .rights import _domain_blocked, host

log = logging.getLogger(__name__)
LENS = "https://serpapi.com/search.json"
MAX_IMAGES = 5
NEVER_SEND = {"instagram", "exa_social"}
LENS_TTL = 10 ** 9  # same image URL -> same matches; saves SerpAPI credits


def eligible(c) -> bool:
    if c.category != "incident" or c.kind == "social_post" or c.source in NEVER_SEND or not c.preview_url:
        return False
    h = host(c.preview_url)
    return bool(h) and "wikimedia.org" not in h and "wikipedia.org" not in h


def pick(candidates: list) -> list:
    pool = [c for c in candidates if eligible(c) and "predates_incident" not in c.flags]
    return sorted(pool, key=lambda c: -(c.relevance or 0))[:MAX_IMAGES]


def match_date(s, today: str) -> str:
    """Lens dates: 'Today', '3 days ago', 'Feb 2, 2025' -> 'YYYY-MM-DD' or ''."""
    t = (s or "").strip().lower()
    if not t:
        return ""
    base = date.fromisoformat(today)
    if t in ("today", "just now") or "hour" in t or "minute" in t:
        return base.isoformat()
    m = re.match(r"(\d+)\s+(day|week|month|year)s?\s+ago", t)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        days = n * {"day": 1, "week": 7, "month": 30, "year": 365}[unit]
        return (base - timedelta(days=days)).isoformat()
    d = parse_dt(s)
    return d[:10] if d else ""


def _norm(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", (u or "").split("#")[0]).rstrip("/").lower()


def evaluate(c, matches: list, incident_date: str) -> dict:
    """First exact match that proves the image was seen before -> {domain, link, why}; else {}.
    Ignores the item's own page (same URL), not its whole site: the same thumbnail on ANOTHER YouTube video counts."""
    own = {_norm(c.landing_url), _norm(c.preview_url)}
    for m in matches or []:
        link = m.get("link") or ""
        h = host(link)
        if not h or _norm(link) in own:
            continue
        blocked = _domain_blocked(link)
        if blocked:
            return {"domain": h, "link": link, "why": f"agency/news site ({blocked})"}
        d = match_date(m.get("date"), incident_date) if incident_date else ""
        if d and d < incident_date:
            return {"domain": h, "link": link, "why": f"page dated {d}", "date": d}
    return {}


def lens_matches(url: str) -> list:
    data = get_json(LENS, {"engine": "google_lens", "type": "exact_matches", "url": url,
                           "api_key": env("SERPAPI_KEY")},
                    cache_params={"engine": "google_lens", "type": "exact_matches", "url": url},
                    ttl_s=LENS_TTL, timeout=20) or {}
    return data.get("exact_matches") or []


def check(candidates: list, incident_date: str) -> dict:
    """Mutates candidates (seen_before flag + evidence). Returns {checked, seen, error}."""
    todo = pick(candidates)
    if not todo:
        return {"checked": 0, "seen": 0, "error": "no eligible incident images (Wikimedia and social are skipped)"}
    if not has("SERPAPI_KEY"):
        return {"checked": 0, "seen": 0, "error": "SERPAPI_KEY missing"}
    seen = 0
    with ThreadPoolExecutor(max_workers=MAX_IMAGES) as ex:
        results = list(ex.map(lambda c: (c, _safe(c)), todo))
    for c, matches in results:
        from .verify import add_check, add_evidence
        add_check(c, "lens")
        ev = evaluate(c, matches, incident_date)
        if ev:
            if ev.get("date"):
                add_evidence(c, "lens", ev["date"], f"exact match at {ev['domain']}", ev.get("link", ""))
            c.seen_before = ev
            if "seen_before" not in c.flags:
                c.flags.append("seen_before")
            seen += 1
    return {"checked": len(todo), "seen": seen, "error": ""}


def _safe(c) -> list:
    try:
        return lens_matches(c.preview_url)
    except Exception as e:
        log.warning("Lens failed for %s: %s", c.id, type(e).__name__)
        return []

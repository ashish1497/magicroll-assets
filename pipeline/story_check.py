"""Story verification: is the incident being reported by news outlets today?

Exa search, no include-domain filter, published since 00:00 IST today. Social sites and video platforms are
excluded (they are not news reports). Each hit must mention the place AND the event (stricter than the
on_story rule for official pages: the SPECIFIC place, e.g. "KR Market" or "Chalthan", not just the city). Results are LINKS ONLY: never turned into candidates, never used as visuals.
"""
import logging

from . import cache
from .config import HTTP_TIMEOUT, has, today_start_ist
from .net import parse_dt
from .rights import host
from .sources.exa_search import _client
import re

log = logging.getLogger(__name__)
NOT_NEWS = ["x.com", "twitter.com", "instagram.com", "facebook.com", "threads.net", "youtube.com",
            "reddit.com", "linkedin.com", "wikipedia.org", "wikimedia.org"]
MAX_LINKS = 5
GENERIC = {"road", "market", "nagar", "street", "canal", "area", "city", "district", "main", "cross", "layout",
           "circle", "junction", "station", "near", "east", "west", "north", "south", "new", "old", "the",
           "highway", "bridge", "colony", "sector", "phase", "block", "village", "town"}
EVENT_SYNONYMS = {"fire": ["fire", "blaze", "flames", "gutted", "burnt"], "flood": ["flood", "waterlog", "inundat"],
                  "accident": ["accident", "crash", "collision", "hit"], "collapse": ["collapse", "caved"],
                  "protest": ["protest", "agitation", "dharna", "rally"]}


def place_markers(inc) -> list:
    """Most specific place first: the area/place phrase, and its distinctive words (e.g. 'chalthan')."""
    loc = inc.location
    phrases = [p for p in [loc.area, loc.place] + list(inc.places) if p and p.lower() != (loc.city or "").lower()]
    out = []
    for p in phrases:
        p = p.lower().strip()
        out.append(p)
        out += [w for w in re.findall(r"[^\W\d_]{4,}", p) if w not in GENERIC]
    if not out and loc.city:  # no area given: fall back to the city
        out.append(loc.city.lower())
    return list(dict.fromkeys(out))


def event_markers(inc) -> list:
    words = re.findall(r"[^\W\d_]{3,}", (inc.event_type or "").lower())
    out = []
    for w in words:
        out += EVENT_SYNONYMS.get(w, [w])
    return list(dict.fromkeys(out))


def about_this_story(text: str, inc) -> bool:
    t = (text or "").lower()
    places, events = place_markers(inc), event_markers(inc)
    return bool(places) and bool(events) and any(p in t for p in places) and any(e in t for e in events)
CONFIRMED = "Story confirmed by {n} report{s} today"
UNCONFIRMED = "Not yet confirmed by news outlets. Verify before publishing."


def _exa(query: str) -> list:
    since = today_start_ist()
    key = cache.make_key("exa-story", {"q": query, "since": since.date().isoformat()})
    hit = cache.get(key)  # default search TTL (30 min)
    if hit is not None:
        return hit
    kw = dict(num_results=10, exclude_domains=NOT_NEWS, start_published_date=since.isoformat(),
              contents={"text": {"max_characters": 400}}, timeout=HTTP_TIMEOUT * 2)
    try:
        r = _client().search(query, category="news", **kw)
    except Exception:
        r = _client().search(query, **kw)  # older API without category
    rows = [{"url": x.url, "title": x.title or "", "published_date": x.published_date,
             "text": (x.text or "")[:400]} for x in r.results or []]
    cache.put(key, rows)
    return rows


def queries(inc) -> list:
    qs = list(inc.queries_incident[:2])
    loc = inc.location
    if inc.event_type and (loc.area or loc.city):
        qs.insert(0, f"{inc.event_type} {loc.area or ''} {loc.city or ''}".strip())
    return list(dict.fromkeys(q for q in qs if q))[:2]


def check(inc) -> dict:
    """-> {confirmed, count, headline, links:[{title, outlet, url, published_at}], error}. Never raises."""
    out = {"confirmed": False, "count": 0, "headline": UNCONFIRMED, "links": [], "error": ""}
    if not has("EXA_API_KEY"):
        out["error"] = "EXA_API_KEY missing"
        return out
    seen, links = set(), []
    for q in queries(inc):
        try:
            rows = _exa(q)
        except Exception as e:
            out["error"] = f"{type(e).__name__}"
            log.warning("story check search failed: %s", type(e).__name__)
            continue
        for x in rows:
            u = x.get("url") or ""
            if not u or u in seen or any(d in host(u) for d in NOT_NEWS):
                continue
            if not about_this_story(f"{x.get('title', '')} {x.get('text', '')}", inc):
                continue
            seen.add(u)
            links.append({"title": (x.get("title") or u)[:140], "outlet": host(u), "url": u,
                          "published_at": parse_dt(x.get("published_date"))})
    links.sort(key=lambda l: l["published_at"] or "", reverse=True)
    n = len(links)
    out.update(count=n, confirmed=n > 0, links=links[:MAX_LINKS],
               headline=CONFIRMED.format(n=n, s="" if n == 1 else "s") if n else UNCONFIRMED)
    return out

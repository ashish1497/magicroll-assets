"""Exa search: official government releases (incident, maybe green) and social posts (yellow, link only)."""
import logging

from .. import cache
from ..config import HTTP_TIMEOUT, env, has, today_start_ist
from ..models import Candidate
from ..net import parse_dt
from ..rights import host, is_gov

log = logging.getLogger(__name__)

OFFICIAL_DOMAINS = ["pib.gov.in", "gov.in", "nic.in", "ksp.gov.in", "karnataka.gov.in"]
SOCIAL_DOMAINS = ["x.com", "twitter.com", "instagram.com", "facebook.com", "threads.net"]
_exa = None


def _client():
    global _exa
    if _exa is None:
        from exa_py import Exa
        _exa = Exa(env("EXA_API_KEY"))
    return _exa


def _search(query: str, domains: list, n: int = 8) -> list:
    params = {"q": query, "d": domains, "n": n, "since": today_start_ist().date().isoformat()}
    key = cache.make_key("exa", params)
    hit = cache.get(key)
    if hit is not None:
        return hit
    r = _client().search(query, num_results=n, include_domains=domains,
                         start_published_date=today_start_ist().isoformat(),
                         contents={"text": {"max_characters": 600}}, timeout=HTTP_TIMEOUT)
    rows = [{"url": x.url, "title": x.title or "", "published_date": x.published_date, "author": x.author,
             "image": getattr(x, "image", None), "text": (x.text or "")[:600]} for x in r.results or []]
    cache.put(key, rows)
    return rows


def official(query: str, category: str = "incident") -> list:
    if not has("EXA_API_KEY"):
        return []
    try:
        out = []
        for x in _search(query, OFFICIAL_DOMAINS):
            h = host(x["url"])
            img = x.get("image")
            same_domain_img = bool(img) and is_gov(img)
            out.append(Candidate(
                id=f"exa:{x['url']}", kind="image" if same_domain_img else "page", category=category,
                source="exa_official", platform=h, title=x["title"],
                preview_url=img if same_domain_img else None, landing_url=x["url"],
                owner=x.get("author") or h, owner_url=f"https://{h}",
                license_raw="Official government release" if same_domain_img else "Official page (link only)",
                posted_at=parse_dt(x.get("published_date")), description=x.get("text", "")[:300],
            ))
        return out
    except Exception as e:
        log.warning("exa official failed for %r: %s", query, type(e).__name__)
        return []


def social(query: str, category: str = "incident") -> list:
    if not has("EXA_API_KEY"):
        return []
    try:
        out = []
        for x in _search(query, SOCIAL_DOMAINS):
            h = host(x["url"])
            plat = {"x.com": "x", "twitter.com": "x", "instagram.com": "instagram",
                    "facebook.com": "facebook", "threads.net": "threads"}.get(h, h)
            out.append(Candidate(
                id=f"exa:{x['url']}", kind="social_post", category=category, source="exa_social",
                platform=plat, title=x["title"][:140], preview_url=None, landing_url=x["url"],
                owner=x.get("author") or "see post", license_raw="Social post (copyrighted)",
                posted_at=parse_dt(x.get("published_date")), description=x.get("text", "")[:300],
            ))
        return out
    except Exception as e:
        log.warning("exa social failed for %r: %s", query, type(e).__name__)
        return []

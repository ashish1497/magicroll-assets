"""Wikimedia Commons image search (no key). Context source."""
import logging
import re

from ..models import Candidate
from ..net import get_json, parse_dt, strip_html

log = logging.getLogger(__name__)
API = "https://commons.wikimedia.org/w/api.php"
OK_MIME = {"image/jpeg", "image/png", "image/webp", "image/tiff"}


def _to_candidate(p: dict, category: str):
    ii = (p.get("imageinfo") or [{}])[0]
    if ii.get("mime") not in OK_MIME:
        return None
    em = ii.get("extmetadata") or {}
    v = lambda k: (em.get(k) or {}).get("value", "")
    artist = strip_html(v("Artist")) or strip_html(v("Credit"))
    return Candidate(
        id=f"commons:{p.get('pageid')}", kind="image", category=category, source="commons",
        platform="Wikimedia Commons", title=p.get("title", "").replace("File:", ""),
        preview_url=ii.get("thumburl") or ii.get("url"), landing_url=ii.get("descriptionurl") or "",
        owner=artist[:120], owner_url="", license_raw=v("LicenseShortName"),
        license_code=v("License").lower(), license_url=v("LicenseUrl"),
        taken_at=parse_dt(v("DateTimeOriginal")), posted_at=parse_dt(ii.get("timestamp")),
        description=strip_html(v("ImageDescription"))[:200],
    )


def from_url(url: str, category: str = "incident", as_search_result: bool = False):
    """Debug 'inject image URL': a Commons file page or upload URL -> Candidate (planted as an incident visual)."""
    try:
        from urllib.parse import unquote
        name = unquote(url.strip().split("?")[0].rstrip("/").split("/")[-1])
        name = name.replace("File:", "")
        if re.match(r"^\d+px-", name):
            name = name.split("px-", 1)[1]
        params = {"action": "query", "format": "json", "origin": "*", "titles": f"File:{name}",
                  "prop": "imageinfo", "iiprop": "url|extmetadata|timestamp|mime", "iiurlwidth": 640}
        data = get_json(API, params) or {}
        for p in ((data.get("query") or {}).get("pages") or {}).values():
            c = _to_candidate(p, category)
            if c:
                if not as_search_result:
                    c.source = "injected"
                    c.id = "injected:" + c.id
                return c
    except Exception as e:
        log.warning("inject failed: %s", e)
    return None


def search(query: str, category: str = "context", limit: int = 10) -> list:
    try:
        params = {"action": "query", "format": "json", "origin": "*", "generator": "search",
                  "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": limit,
                  "prop": "imageinfo", "iiprop": "url|extmetadata|timestamp|mime", "iiurlwidth": 640}
        data = get_json(API, params) or {}
        out = []
        for p in ((data.get("query") or {}).get("pages") or {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            if ii.get("mime") not in OK_MIME:
                continue
            em = ii.get("extmetadata") or {}
            v = lambda k: (em.get(k) or {}).get("value", "")
            artist = strip_html(v("Artist")) or strip_html(v("Credit"))
            out.append(Candidate(
                id=f"commons:{p.get('pageid')}", kind="image", category=category, source="commons",
                platform="Wikimedia Commons", title=p.get("title", "").replace("File:", ""),
                preview_url=ii.get("thumburl") or ii.get("url"),
                landing_url=ii.get("descriptionurl") or "",
                owner=artist[:120], owner_url="",
                license_raw=v("LicenseShortName"), license_code=v("License").lower(),
                license_url=v("LicenseUrl"),
                taken_at=parse_dt(v("DateTimeOriginal")), posted_at=parse_dt(ii.get("timestamp")),
                description=strip_html(v("ImageDescription"))[:200],
            ))
        return out
    except Exception as e:
        log.warning("commons search failed for %r: %s", query, e)
        return []

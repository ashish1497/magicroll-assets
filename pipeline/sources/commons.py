"""Wikimedia Commons image search (no key). Context source."""
import logging

from ..models import Candidate
from ..net import get_json, parse_dt, strip_html

log = logging.getLogger(__name__)
API = "https://commons.wikimedia.org/w/api.php"
OK_MIME = {"image/jpeg", "image/png", "image/webp", "image/tiff"}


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

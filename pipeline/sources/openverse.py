"""Openverse image search (no key). Context source. No license pre-filter (NC/ND must reach Rejected)."""
import logging

from ..models import Candidate
from ..net import get_json, parse_dt

log = logging.getLogger(__name__)
API = "https://api.openverse.org/v1/images/"


def search(query: str, category: str = "context", limit: int = 15) -> list:
    try:
        data = get_json(API, {"q": query, "page_size": limit}) or {}
        out = []
        for x in data.get("results") or []:
            lic = (x.get("license") or "").lower()
            ver = x.get("license_version") or ""
            out.append(Candidate(
                id=f"openverse:{x.get('id')}", kind="image", category=category, source="openverse",
                platform=(x.get("source") or x.get("provider") or "openverse"),
                title=x.get("title") or "", preview_url=x.get("thumbnail") or x.get("url"),
                landing_url=x.get("foreign_landing_url") or "",
                owner=x.get("creator") or "", owner_url=x.get("creator_url") or "",
                license_raw=f"CC {lic.upper()} {ver}".strip() if lic not in ("cc0", "pdm") else lic.upper(),
                license_code=lic, license_url=x.get("license_url") or "",
                taken_at=None, posted_at=parse_dt(x.get("indexed_on")),
                width=x.get("width") or None, height=x.get("height") or None,
                description=(x.get("attribution") or "")[:300],
            ))
        return out
    except Exception as e:
        log.warning("openverse search failed for %r: %s", query, e)
        return []

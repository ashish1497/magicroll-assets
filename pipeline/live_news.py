"""Today's live India news headlines for the landing-page ticker (Exa news search, since 00:00 IST).

Links only: these are never used as visuals. Cached 15 minutes; never raises (returns [] on any failure).
"""
import logging

from . import story_check
from .config import has
from .net import parse_dt
from .rights import host

log = logging.getLogger(__name__)
QUERIES = ["India breaking news today", "fire accident incident India today"]
MAX_ITEMS = 12


def headlines() -> list:
    """-> [{title, outlet, url, published_at}], newest first."""
    if not has("EXA_API_KEY"):
        return []
    seen, out = set(), []
    for q in QUERIES:
        try:
            rows = story_check._exa(q)
        except Exception as e:
            log.warning("live news failed: %s", type(e).__name__)
            continue
        for x in rows:
            u, t = x.get("url") or "", (x.get("title") or "").strip()
            if not u or not t or u in seen or any(d in host(u) for d in story_check.NOT_NEWS):
                continue
            seen.add(u)
            out.append({"title": t[:140], "outlet": host(u).replace("www.", ""), "url": u,
                        "published_at": parse_dt(x.get("published_date")) or ""})
    out.sort(key=lambda r: r["published_at"], reverse=True)
    return out[:MAX_ITEMS]

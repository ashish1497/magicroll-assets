"""Shared HTTP GET with disk cache, timeout, never raises. Never logs query params (may hold keys)."""
import html
import logging
import re
from datetime import datetime
from typing import Optional

import requests
from dateutil import parser as dtparser

from . import cache
from .config import HTTP_TIMEOUT, IST, SEARCH_TTL_S, headers, now_ist

log = logging.getLogger(__name__)


def get_json(url: str, params: dict, cache_params: Optional[dict] = None, ttl_s: int = SEARCH_TTL_S,
             timeout: float = HTTP_TIMEOUT) -> Optional[dict]:
    """cache_params: params used for the cache key (exclude secrets). Returns dict or None."""
    key = cache.make_key(url, cache_params if cache_params is not None else params)
    hit = cache.get(key, ttl_s=ttl_s)
    if hit is not None:
        return hit
    try:
        r = requests.get(url, params=params, headers=headers(), timeout=timeout)
        if r.status_code != 200:
            log.warning("GET %s -> HTTP %s", url, r.status_code)
            return None
        data = r.json()
        cache.put(key, data)
        return data
    except Exception as e:
        log.warning("GET %s failed: %s", url, type(e).__name__)
        return None


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(html.unescape(s or "")))).strip()


def parse_dt(s) -> Optional[str]:
    """Best-effort -> ISO string in IST, or None."""
    if not s:
        return None
    try:
        d = dtparser.parse(strip_html(str(s)), fuzzy=True, default=datetime(1900, 1, 1))
        if d.year < 1850:
            return None
        if d.tzinfo is None:
            d = d.replace(tzinfo=IST)
        return d.astimezone(IST).isoformat()
    except Exception:
        return None


def time_tag(iso: Optional[str]) -> str:
    """'today 09:12 IST', 'yesterday 18:40 IST', '3 Dec 2026', or 'archival 2016'."""
    if not iso:
        return "date unknown"
    try:
        d = datetime.fromisoformat(iso).astimezone(IST)
    except Exception:
        return "date unknown"
    today = now_ist().date()
    if d.date() == today:
        return f"today {d:%H:%M} IST"
    days = (today - d.date()).days
    if days == 1:
        return f"yesterday {d:%H:%M} IST"
    if days < 365:
        return f"{d.day} {d:%b %Y}"
    return f"archival {d.year}"

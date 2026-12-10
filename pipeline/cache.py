"""Disk JSON cache in .cache/, keyed by sha1(url + params)."""
import hashlib
import json
import logging
import time
from typing import Any, Optional

from .config import CACHE_DIR, SEARCH_TTL_S

log = logging.getLogger(__name__)

FOREVER = None


def make_key(url: str, params: Optional[dict] = None) -> str:
    raw = url + json.dumps(params or {}, sort_keys=True, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _path(key: str, ns: str):
    d = CACHE_DIR / ns
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{key}.json"


def get(key: str, ttl_s: Optional[int] = SEARCH_TTL_S, ns: str = "search") -> Any:
    p = _path(key, ns)
    if not p.exists():
        return None
    try:
        blob = json.loads(p.read_text(encoding="utf-8"))
        if ttl_s is not None and time.time() - blob.get("ts", 0) > ttl_s:
            return None
        return blob.get("value")
    except Exception as e:  # corrupted cache file
        log.warning("cache read failed for %s: %s", key, e)
        return None


def put(key: str, value: Any, ns: str = "search") -> None:
    try:
        _path(key, ns).write_text(
            json.dumps({"ts": time.time(), "value": value}, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
    except Exception as e:
        log.warning("cache write failed for %s: %s", key, e)


# --- Hashtag IDs (forever) + quota tracking ---------------------------------

def hashtag_registry() -> dict:
    """{tag: {"id": str, "first_used": epoch}} persisted forever."""
    return get("hashtags", ttl_s=FOREVER, ns="meta") or {}


def save_hashtag(tag: str, hashtag_id: str) -> None:
    reg = hashtag_registry()
    if tag not in reg:
        reg[tag] = {"id": hashtag_id, "first_used": time.time()}
        put("hashtags", reg, ns="meta")


def hashtag_quota_used(window_s: int = 7 * 24 * 3600) -> list:
    now = time.time()
    return [t for t, v in hashtag_registry().items() if now - v.get("first_used", 0) < window_s]

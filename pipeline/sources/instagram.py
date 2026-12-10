"""Instagram Graph API hashtag recent_media. Social posts only: link/embed, NEVER media_url.
Quota: 30 unique hashtags / 7 days. IDs cached forever; at most 3 hashtags per run."""
import os
import logging
from datetime import datetime, timedelta

from .. import cache
from ..config import GRAPH_VERSION, IG_USER_ID, KNOWN_HASHTAG_IDS, IST, env, has, now_ist
from ..models import Candidate
from ..net import get_json, parse_dt

log = logging.getLogger(__name__)
import threading

QUOTA_HARD_STOP = 22  # at/after this many unique tags this week: cached tags only
MAX_NEW_PER_RUN = 2
_lock = threading.Lock()
RUN_STATE = {"new": 0, "blocked": []}
# eval sets True; INSTAGRAM_CACHED_ONLY=1 forces it for a whole process (weekly guard reached)
CACHED_ONLY = os.getenv("INSTAGRAM_CACHED_ONLY", "") == "1"


def start_run() -> None:
    with _lock:
        RUN_STATE["new"] = 0
        RUN_STATE["blocked"] = []


def quota_used() -> int:
    return len(cache.hashtag_quota_used())


def quota_protected() -> bool:
    return quota_used() >= QUOTA_HARD_STOP
BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"


def hashtag_id(tag: str) -> str:
    reg = cache.hashtag_registry()
    if tag in reg:
        return reg[tag]["id"]
    if tag in KNOWN_HASHTAG_IDS:
        cache.save_hashtag(tag, KNOWN_HASHTAG_IDS[tag])
        return KNOWN_HASHTAG_IDS[tag]
    with _lock:
        if CACHED_ONLY or quota_protected() or RUN_STATE["new"] >= MAX_NEW_PER_RUN:
            RUN_STATE["blocked"].append(tag)
            log.warning("Instagram quota protected; not searching new tag %s", tag)
            return ""
        RUN_STATE["new"] += 1
    data = get_json(f"{BASE}/ig_hashtag_search",
                    {"user_id": IG_USER_ID, "q": tag, "access_token": env("META_ACCESS_TOKEN")},
                    cache_params={"q": tag}, ttl_s=10 ** 9) or {}
    hid = ((data.get("data") or [{}])[0]).get("id", "")
    if hid:
        cache.save_hashtag(tag, hid)
    return hid


def embed(permalink: str) -> str:
    return (f'<blockquote class="instagram-media" data-instgrm-permalink="{permalink}" '
            f'data-instgrm-version="14" style="max-width:420px;width:100%"></blockquote>'
            f'<script async src="//www.instagram.com/embed.js"></script>')


def recent(tag: str, keywords_place: list, keywords_event: list, category: str = "incident") -> list:
    if not has("META_ACCESS_TOKEN"):
        return []
    try:
        hid = hashtag_id(tag)
        if not hid:
            return []
        data = get_json(f"{BASE}/{hid}/recent_media",
                        {"user_id": IG_USER_ID, "fields": "id,media_type,permalink,timestamp,caption",
                         "limit": 25, "access_token": env("META_ACCESS_TOKEN")},
                        cache_params={"hid": hid, "recent": True}) or {}
        cutoff = now_ist() - timedelta(hours=24)
        out = []
        for p in data.get("data") or []:
            ts = parse_dt(p.get("timestamp"))
            if not ts or datetime.fromisoformat(ts) < cutoff:
                continue
            cap = (p.get("caption") or "").lower()
            # keep only posts whose caption mentions the place AND the event
            if not (any(k in cap for k in keywords_place) and any(k in cap for k in keywords_event)):
                continue
            words = (p.get("caption") or "").split()
            out.append(Candidate(
                id=f"instagram:{p['id']}", kind="social_post", category=category, source="instagram",
                platform="instagram", title=" ".join(words[:15]), preview_url=None,
                landing_url=p.get("permalink", ""), embed_html=embed(p.get("permalink", "")),
                owner="see post (Instagram)", license_raw="Social post (copyrighted)",
                posted_at=ts, description=f"#{tag} post",
            ))
        return out
    except Exception as e:
        log.warning("instagram #%s failed: %s", tag, type(e).__name__)
        return []

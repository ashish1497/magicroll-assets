"""YouTube Data API v3: Creative Commons videos published today (IST). Incident source.
Quota: search.list = 100 units, videos.list = 1 unit. Results cached 30 min."""
import html
import logging

from ..config import env, has, today_start_utc_rfc3339
from ..models import Candidate
from ..net import get_json, parse_dt

log = logging.getLogger(__name__)
SEARCH = "https://www.googleapis.com/youtube/v3/search"
VIDEOS = "https://www.googleapis.com/youtube/v3/videos"


def search(query: str, category: str = "incident", limit: int = 10) -> list:
    if not has("YOUTUBE_API_KEY"):
        return []
    try:
        key = env("YOUTUBE_API_KEY")
        p = {"part": "snippet", "type": "video", "videoLicense": "creativeCommon",
             "publishedAfter": today_start_utc_rfc3339(), "order": "date", "regionCode": "IN",
             "maxResults": limit, "q": query}
        data = get_json(SEARCH, {**p, "key": key}, cache_params=p) or {}
        ids = [i["id"]["videoId"] for i in data.get("items") or [] if (i.get("id") or {}).get("videoId")]
        if not ids:
            return []
        vp = {"part": "status,snippet", "id": ",".join(ids)}
        vids = get_json(VIDEOS, {**vp, "key": key}, cache_params=vp) or {}
        out = []
        for v in vids.get("items") or []:
            sn, st = v.get("snippet") or {}, v.get("status") or {}
            vid = v.get("id")
            thumbs = sn.get("thumbnails") or {}
            best = next((thumbs[k] for k in ("maxres", "standard", "high", "medium", "default") if thumbs.get(k)), {})
            thumb = best.get("url")
            out.append(Candidate(
                id=f"youtube:{vid}", kind="video", category=category, source="youtube", platform="YouTube",
                title=html.unescape(sn.get("title", "")), preview_url=thumb,
                width=best.get("width") or None, height=best.get("height") or None,
                landing_url=f"https://www.youtube.com/watch?v={vid}",
                embed_html=f'<iframe width="100%" height="200" src="https://www.youtube.com/embed/{vid}" '
                           f'frameborder="0" allowfullscreen></iframe>',
                owner=sn.get("channelTitle", ""),
                owner_url=f"https://www.youtube.com/channel/{sn.get('channelId', '')}",
                license_raw="YouTube Creative Commons (CC BY 3.0)" if st.get("license") == "creativeCommon"
                else f"YouTube {st.get('license', 'unknown')}",
                license_code="cc-by-3.0" if st.get("license") == "creativeCommon" else (st.get("license") or ""),
                license_url="https://creativecommons.org/licenses/by/3.0/"
                if st.get("license") == "creativeCommon" else "",
                posted_at=parse_dt(sn.get("publishedAt")),
                description=html.unescape(sn.get("description", ""))[:200],
            ))
        return out
    except Exception as e:
        log.warning("youtube search failed for %r: %s", query, e)
        return []

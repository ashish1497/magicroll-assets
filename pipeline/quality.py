"""Image quality and type rules (deterministic; the LLM only reports type / clarity / crop fit).

Resolution: < 640 px wide rejected ("too small for video"), 640-1279 SD, 1280+ HD.
Type: photo and video_still kept; map only as a context visual; everything else rejected with a reason.
Clarity < 5/10 rejected. 9:16 crop fit gives a badge and a small trust boost.
Near-duplicates (perceptual hash of the in-memory thumbnail): keep the best-quality copy.
"""
MIN_WIDTH, HD_WIDTH, MIN_CLARITY = 640, 1280, 5
DUP_DISTANCE = 6  # max Hamming distance between 64-bit pHashes to call two images the same picture
KEEP_TYPES = {"photo", "video_still"}
TYPE_REASONS = {
    "illustration": "Illustration, not a photo of the scene.",
    "logo_or_icon": "Logo, not a scene.",
    "screenshot": "Screenshot of another channel, app or website.",
    "document_or_scan": "Document or scan, not a scene.",
    "infographic": "Infographic, not a scene.",
    "meme": "Meme, not news footage.",
    "ai_art": "AI-generated art.",
}
TYPES = ["photo", "video_still", "map", *TYPE_REASONS]


def has_media(c) -> bool:
    return c.kind != "social_post" and c.source not in ("instagram", "exa_social") and bool(c.preview_url)


def tier(c) -> str:
    w = getattr(c, "width", None)
    if not w:
        return ""
    return "too_small" if w < MIN_WIDTH else ("SD" if w < HD_WIDTH else "HD")


def quality_line(c) -> str:
    """'1920×1080 · HD · photo · 9:16 OK' (only the parts we know)."""
    parts = []
    if getattr(c, "width", None) and getattr(c, "height", None):
        parts.append(f"{c.width}×{c.height}")
    t = tier(c)
    if t:
        parts.append("too small" if t == "too_small" else t)
    if getattr(c, "image_type", ""):
        parts.append(c.image_type.replace("_", " "))
    if getattr(c, "crop_9x16_ok", None):
        parts.append("9:16 OK")
    return " · ".join(parts)


def reject_reason(c):
    """Quality/type reason to reject, or None. Social posts are never judged here (no media read)."""
    if not has_media(c):
        return None
    if tier(c) == "too_small":
        return f"Too small for video ({c.width}×{c.height}, under {MIN_WIDTH} px wide)."
    t = getattr(c, "image_type", "") or ""
    if t in TYPE_REASONS:
        return TYPE_REASONS[t]
    if t == "map" and c.category == "incident":
        return None  # handled by apply_type(): a map becomes a context visual, never an incident visual
    cl = getattr(c, "clarity", None)
    if cl is not None and cl < MIN_CLARITY:
        return f"Blurry or too dark (clarity {cl:g}/10)."
    if getattr(c, "duplicate_of", ""):
        return f"Duplicate of “{c.duplicate_of[:60]}” (kept the better copy)."
    return None


def apply_type(c) -> None:
    if getattr(c, "image_type", "") == "map":
        c.category = "context"


def _hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def _quality_key(c):
    return ((c.width or 0) * (c.height or 0), c.clarity or 0, c.relevance or 0)


def mark_duplicates(cands: list) -> int:
    """Group near-identical images by pHash; mark all but the best copy. Returns how many were marked."""
    pool = [c for c in cands if getattr(c, "phash", "") and not c.duplicate_of]
    pool.sort(key=_quality_key, reverse=True)
    kept, marked = [], 0
    for c in pool:
        twin = next((k for k in kept if _hamming(k.phash, c.phash) <= DUP_DISTANCE), None)
        if twin:
            c.duplicate_of = twin.title or twin.id
            if "duplicate" not in c.flags:
                c.flags.append("duplicate")
            marked += 1
        else:
            kept.append(c)
    return marked


def measure(c) -> None:
    """Fill width/height for an older saved candidate (audit only): look the image up at its source."""
    from .net import get_json
    from .config import env
    try:
        if c.source in ("commons", "injected") and c.landing_url:
            title = c.landing_url.rstrip("/").split("/")[-1]
            from urllib.parse import unquote
            d = get_json("https://commons.wikimedia.org/w/api.php",
                         {"action": "query", "format": "json", "titles": unquote(title), "prop": "imageinfo",
                          "iiprop": "size"}) or {}
            for p in ((d.get("query") or {}).get("pages") or {}).values():
                ii = (p.get("imageinfo") or [{}])[0]
                c.width, c.height = ii.get("width"), ii.get("height")
        elif c.source == "openverse":
            d = get_json(f"https://api.openverse.org/v1/images/{c.id.split(':', 1)[1]}/", {}) or {}
            c.width, c.height = d.get("width"), d.get("height")
        elif c.source == "youtube" and env("YOUTUBE_API_KEY"):
            vid = c.id.split(":", 1)[1]
            p = {"part": "snippet", "id": vid}
            d = get_json("https://www.googleapis.com/youtube/v3/videos", {**p, "key": env("YOUTUBE_API_KEY")},
                         cache_params=p) or {}
            th = ((d.get("items") or [{}])[0].get("snippet") or {}).get("thumbnails") or {}
            best = next((th[k] for k in ("maxres", "standard", "high", "medium", "default") if th.get(k)), {})
            c.width, c.height = best.get("width"), best.get("height")
    except Exception:
        pass

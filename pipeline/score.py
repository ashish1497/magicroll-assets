"""Trust score (spec 5.7): 0.35*relevance + 0.25*recency + 0.20*authenticity + 0.20*rights_confidence → 0–100,
with a one-line explanation. Deterministic; it ranks visuals and never changes a rights label."""
from datetime import date

from .config import today_ist

W = {"relevance": 0.35, "recency": 0.25, "authenticity": 0.20, "rights": 0.20}
RIGHTS_CONF = {"green": 1.0, "blue": 0.85, "yellow": 0.4}
AUTH_PENALTY = {"predates_incident": 1.0, "seen_before": 0.5, "ai_suspected": 0.6, "watermark": 0.5,
                "vision_failed": 0.2}


def _relevance(c) -> tuple[float, str]:
    if c.relevance is None:
        return 0.5, "relevance not vision-checked"
    return max(0.0, min(1.0, c.relevance / 10)), f"relevance {c.relevance:.0f}/10"


def _recency(c, today: str) -> tuple[float, str]:
    ts = (c.posted_at or c.taken_at or "")[:10]
    if not ts:
        return 0.4, "date unknown"
    try:
        days = (date.fromisoformat(today) - date.fromisoformat(ts)).days
    except ValueError:
        return 0.4, "date unknown"
    if days <= 0:
        return 1.0, "posted today"
    if days <= 7:
        return 0.7, f"{days} day{'s' if days > 1 else ''} old"
    if days <= 365:
        return 0.5, f"from {ts[:7]}"
    return 0.3, f"archival {ts[:4]}"


def _authenticity(c) -> tuple[float, str]:
    hits = [f for f in AUTH_PENALTY if f in c.flags]
    if not hits:
        return 1.0, "no authenticity flags"
    return max(0.0, 1.0 - sum(AUTH_PENALTY[f] for f in hits)), "flags: " + ", ".join(f.replace("_", " ") for f in hits)


def _rights(c) -> tuple[float, str]:
    conf = RIGHTS_CONF.get(c.label, 0.0)
    word = {"green": "free to use", "blue": "credit required", "yellow": "needs review"}.get(c.label, "rejected")
    return conf, word


SOCIAL_CAP = 50


def is_unverified_social(c) -> bool:
    return (c.kind == "social_post" or c.source in ("instagram", "exa_social")) and c.relevance is None


CROP_BOOST = 3  # small: a vertical-crop fit helps an editor, it does not make a visual more true


def trust(c, today: str = "") -> tuple[int, str]:
    today = today or today_ist()
    parts = {"relevance": _relevance(c), "recency": _recency(c, today),
             "authenticity": _authenticity(c), "rights": _rights(c)}
    score = round(100 * sum(W[k] * v for k, (v, _) in parts.items()))
    texts = [txt for _, txt in parts.values()]
    if getattr(c, "crop_9x16_ok", None) and c.label != "rejected":
        score = min(100, score + CROP_BOOST)
        texts.append(f"+{CROP_BOOST} fits 9:16")
    if is_unverified_social(c):
        # never image-checked (we never download social media): cap, even after permission is granted
        score = min(score, SOCIAL_CAP)
        texts[0] = "unverified social post (not image-checked)"
        if ((getattr(c, "permission", None) or {}).get("status")) == "granted":
            texts.append("permission on file")
    return score, " · ".join(texts)


def apply(c, today: str = "") -> None:
    c.trust_score, c.trust_note = trust(c, today)

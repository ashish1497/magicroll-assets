"""Storyboard: each script line -> best CLEARED visual (+ up to 2 alternates), duration, credit.
Only cleared visuals are ever used: 🟢, 🔵, or 🟡 with an editor approval. Never uncleared 🟡 or ❌."""
from .rights import is_cleared

WORDS_PER_SECOND = 2.5
LABEL_RANK = {"green": 0, "blue": 1, "yellow": 2}


def duration_s(text: str) -> float:
    return round(max(1.0, len((text or "").split()) / WORDS_PER_SECOND), 1)


def _rank(c, preferred_id=None):
    return (0 if c.category == "incident" else 1,          # incident preferred over context
            LABEL_RANK.get(c.label, 3),                     # then safest label
            0 if c.id == preferred_id else 1,               # then the matcher's pick
            -(c.trust_score or 0))                         # then trust score (spec 5.7)


def _visual(c) -> dict:
    return {"id": c.id, "category": c.category, "label": c.label, "kind": c.kind,
            "visual_url": c.preview_url if c.kind in ("image", "page") and c.preview_url else None,
            "embed_link": c.landing_url if c.kind in ("video", "social_post") else None,
            "source_link": c.landing_url, "credit_line": c.credit_line,
            "description": (c.description or c.title)[:120]}


TEXT_CARD_WORDS = ("say", "said", "says", "according", "official", "reported", "casualt", "injur", "died",
                   "dead", "killed", "toll", "police", "minister", "cause", "investigat", "%")
MAP_WORDS = ("traffic", "divert", "road", "route", "junction", "highway", "area", "near", "located")


def suggested_fill(text: str, inc) -> str:
    """Deterministic suggestion for a gap line: 'text card', 'map of <place>', or 'anchor shot'."""
    t = (text or "").lower()
    loc = inc.location
    place = loc.area or loc.place or loc.city or (inc.places[0] if inc.places else "")
    names = [p.lower() for p in [loc.area, loc.place, loc.city] + list(inc.places) if p]
    if any(ch.isdigit() for ch in t) or any(w in t for w in TEXT_CARD_WORDS):
        return "text card"
    if place and (any(n in t for n in names) or any(w in t for w in MAP_WORDS)):
        return f"map of {place}"
    return "anchor shot"


def build(result, overrides: dict | None = None) -> list:
    """overrides: {line_idx: candidate_id} chosen by the editor (only honoured if that item is cleared)."""
    inc = result.incident
    overrides = overrides or {}
    cleared = [c for c in result.final if is_cleared(c)]
    by_id = {c.id: c for c in cleared}
    picks = {}
    for e in (result.coverage or {}).get("storyboard") or []:
        try:
            picks[int(e.get("line"))] = e.get("id")
        except Exception:
            pass
    lines = []
    for i, text in enumerate(inc.script_lines):
        matched = sorted([c for c in cleared if c.script_line_idx == i], key=lambda c: _rank(c, picks.get(i)))
        best = by_id.get(overrides.get(i)) or (matched[0] if matched else None)
        alts = [c for c in matched if best is None or c.id != best.id][:2]
        lines.append({"idx": i, "text": text, "duration_s": duration_s(text), "best": best, "alternates": alts,
                      "override": i in overrides and overrides[i] in by_id, "context_fill": False})
    _fill_gaps_with_context(lines, cleared)
    return lines


def _fill_gaps_with_context(lines: list, cleared: list) -> None:
    """Fill remaining gaps with unused 🟢/🔵 context images (best relevance first). 🟡-approved items are
    never auto-used here; the editor can still pick them. Each image fills at most one line."""
    used = {l["best"].id for l in lines if l["best"]}
    pool = sorted([c for c in cleared if c.category == "context" and c.label in ("green", "blue")
                   and c.kind == "image" and c.id not in used],
                  key=lambda c: (LABEL_RANK.get(c.label, 9), -(c.trust_score or 0)))
    for ln in lines:
        if ln["best"] is None and pool:
            ln["best"] = pool.pop(0)
            ln["context_fill"] = True


def validate(lines: list, result) -> list:
    """Problems that block sending: any line using an item that is not (or no longer) cleared."""
    current = {c.id: c for c in result.final}
    problems = []
    for ln in lines:
        b = ln["best"]
        if b is None:
            continue
        live = current.get(b.id)
        if live is None or not is_cleared(live):
            problems.append(f"Line {ln['idx'] + 1} uses an item that is not cleared ({(b.description or b.title)[:40]}).")
    return problems


def payload(lines: list, result, newsroom: str = "") -> dict:
    inc = result.incident
    return {
        "target": "MagicRoll editor (mock)",
        "newsroom": newsroom, "story": inc.summary_en, "language": inc.language,
        "incident_date": inc.incident_date,
        "total_duration_s": round(sum(l["duration_s"] for l in lines), 1),
        "lines": [{"line": l["idx"] + 1, "text": l["text"], "duration_s": l["duration_s"],
                   "gap": l["best"] is None, "visual": _visual(l["best"]) if l["best"] else None,
                   "context_fill": bool(l.get("context_fill")),
                   **({"suggested_fill": suggested_fill(l["text"], inc)} if l["best"] is None else {})}
                  for l in lines],
    }

"""Match each final visual to the script line it supports (Sonnet, one call). Never raises."""
import logging

from .config import MODEL_SMART
from .llm import call_json

log = logging.getLogger(__name__)

SYSTEM = """You match news visuals to the script lines they best illustrate.
Return ONLY JSON: {"matches": [{"id": "<visual id>", "line": <0-based line index>}],
"storyboard": [{"line": <index>, "id": "<best visual id for that line or null>"}]}
Every visual gets exactly one line. Incident visuals fit lines about the event; context visuals fit lines about
the place, objects, traffic or response. Storyboard has one entry per script line."""


def match(inc, items: list) -> dict:
    """Sets c.script_line_idx on items. Returns {"storyboard": [...], "ms": int, "error": str}."""
    if not items or not inc.script_lines:
        return {"storyboard": [], "ms": 0, "error": "nothing to match"}
    lines = "\n".join(f"{i}: {l}" for i, l in enumerate(inc.script_lines))
    vis = "\n".join(f"{c.id} | {c.category} | {(c.description or c.title)[:100]}" for c in items)
    data, meta = call_json(MODEL_SMART, SYSTEM, f"SCRIPT LINES:\n{lines}\n\nVISUALS:\n{vis}",
                           max_tokens=2000, timeout_s=20, retries=0)
    if not isinstance(data, dict):
        return {"storyboard": [], "ms": meta["ms"], "error": meta["error"] or "bad output"}
    by_id = {c.id: c for c in items}
    n = len(inc.script_lines)
    for m in data.get("matches") or []:
        c = by_id.get(m.get("id"))
        try:
            idx = int(m.get("line"))
        except Exception:
            continue
        if c and 0 <= idx < n:
            c.script_line_idx = idx
    return {"storyboard": data.get("storyboard") or [], "ms": meta["ms"], "error": ""}

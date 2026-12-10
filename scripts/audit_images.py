"""Audit every image in the saved runs: source, resolution, type, clarity, relevance, label.
Run:  python scripts/audit_images.py [--measure] [--md out.md]
--measure looks up real sizes for older saved runs that predate the width/height fields."""
import pickle
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import quality  # noqa: E402
from pipeline.config import FIXTURES_DIR  # noqa: E402
from pipeline.run import _run_path  # noqa: E402

FIXTURES = ["kr_market_fire", "today_1", "regional_kannada"]


def rows(name, measure):
    script = (FIXTURES_DIR / f"{name}.txt").read_text(encoding="utf-8")
    r = pickle.loads(_run_path(script).read_bytes())
    out = []
    for c in list(r.final) + list(r.rejected):
        if not quality.has_media(c):
            continue
        if measure and not getattr(c, "width", None):
            quality.measure(c)
        w, h = getattr(c, "width", None), getattr(c, "height", None)
        out.append({"run": name, "source": c.source, "cat": c.category[:3],
                    "res": f"{w}×{h}" if w else "?", "tier": quality.tier(c) or "?",
                    "type": getattr(c, "image_type", "") or "?",
                    "clarity": "?" if getattr(c, "clarity", None) is None else f"{c.clarity:g}",
                    "rel": "?" if c.relevance is None else f"{c.relevance:g}", "label": c.label,
                    "why": (c.reject_reason or c.label_reason or "")[:58], "title": (c.title or "")[:34]})
    return out


def main():
    measure = "--measure" in sys.argv
    md = sys.argv[sys.argv.index("--md") + 1] if "--md" in sys.argv else ""
    allr = [x for n in FIXTURES for x in rows(n, measure)]
    cols = ["run", "source", "cat", "res", "tier", "type", "clarity", "rel", "label", "why", "title"]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[k]).replace("|", "/") for k in cols) + " |" for r in allr]
    summ = []
    for n in FIXTURES:
        rr = [r for r in allr if r["run"] == n]
        summ.append(f"{n}: {len(rr)} images · tiers {dict(Counter(r['tier'] for r in rr))} · "
                    f"types {dict(Counter(r['type'] for r in rr))} · labels {dict(Counter(r['label'] for r in rr))}")
    text = "\n".join(lines + [""] + summ)
    print(text)
    if md:
        Path(md).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()

"""Export sanitized DEMO_SAFE runs for the demo fixtures into demo_cache/ (committed).
Fails (exit 1) if a run is missing or a secret value is found after sanitizing.
Run:  python scripts/export_demo_cache.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import demo_cache  # noqa: E402
from pipeline.config import FIXTURES_DIR  # noqa: E402
from pipeline.run import _run_path  # noqa: E402

FIXTURES = ["kr_market_fire", "today_1", "regional_kannada", "trap_old_image"]


def main() -> int:
    import pickle
    manifest, ok = {}, True
    for name in FIXTURES:
        script = (FIXTURES_DIR / f"{name}.txt").read_text(encoding="utf-8")
        p = _run_path(script)
        if not p.exists():
            print(f"❌ {name}: no saved run in .cache/runs (run it once in the app first)")
            ok = False
            continue
        result = pickle.loads(p.read_bytes())
        try:
            out = demo_cache.export(script, result, name)
        except RuntimeError as e:
            print(f"❌ {e}")
            ok = False
            continue
        manifest[name] = {"file": out.name, "final": len(result.final), "rejected": len(result.rejected),
                          "run_at": result.started_at[:16]}
        print(f"✅ {name}: {out.name} ({len(result.final)} final, {len(result.rejected)} rejected)")
    (demo_cache.DEMO_DIR / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

"""Phase 3B lite eval.

Cases: today_1 in English, Hindi, Kannada, Tamil, Hinglish (translations made once with the current LLM
provider and saved in eval/cases/), kr_market_fire (English), the planted-old-image trap, an empty script
and a non-news recipe. Instagram runs cached-only (no new hashtag searches). Max 3 cases in parallel.

Writes eval/results.csv, eval/results.json (read by the app's Metrics tab) and eval/summary.md.
Run:  python eval/run_eval.py
"""
import csv
import json
import logging
import math
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import llm  # noqa: E402
from pipeline.config import FIXTURES_DIR, MODEL_SMART, today_ist  # noqa: E402
from pipeline.rights import GOV_HOSTS, GOV_SUFFIXES, normalize_license  # noqa: E402

EVAL_DIR = ROOT / "eval"
CASES_DIR = EVAL_DIR / "cases"
PARALLEL = 3

LANGS = ["Hindi", "Kannada", "Tamil", "Hinglish"]
RECIPE = ("Masala chai recipe. Boil one cup of water with crushed ginger and two cardamom pods. "
          "Add one teaspoon of tea leaves and simmer for two minutes. Pour in half a cup of milk, add sugar "
          "to taste, bring to a boil again, strain and serve hot.")

# Expected facts per story. Aliases cover the place written in other scripts.
EXPECT = {
    "today_1": {"city": ["surat", "सूरत", "ಸೂರತ್", "சூரத்"],
                "area": ["chalthan", "चलथान", "ಚಲ್ತಾನ್", "ಚಲಥಾನ್", "சல்தான்", "சால்தான்"],
                "event": ["fire", "blaze", "आग", "ಬೆಂಕಿ", "தீ"]},
    "kr_market_fire": {"city": ["bengaluru", "bangalore"], "area": ["kr market", "k.r. market", "krishna rajendra"],
                       "event": ["fire", "blaze"]},
    "trap": {"city": ["bengaluru", "bangalore"], "area": ["jeevan bhima", "jeevanbheema", "jeevan bheema"],
             "event": ["fire", "blaze"]},
}
TRAP_URL = (FIXTURES_DIR / "trap_image_url.txt").read_text(encoding="utf-8").strip()
SAFE_GREEN = {"cc0", "pdm"}


# ---------------------------------------------------------------- pure helpers (unit-tested)
def has_any(text: str, words: list) -> bool:
    t = (text or "").lower()
    return any(w.lower() in t for w in words)


def extraction_checks(inc, expect: dict) -> dict:
    loc = inc.location
    where = " ".join([loc.place, loc.area, loc.city, loc.state] + list(inc.places))
    return {"city_ok": has_any(f"{loc.city} {where}", expect["city"]),
            "area_ok": has_any(where, expect["area"]),
            "event_ok": has_any(f"{inc.event_type} {inc.summary_en}", expect["event"]),
            "date_ok": inc.incident_date == today_ist()}


def is_false_green(c) -> str:
    """Independent audit of every 🟢: returns why it is a false green, or ''."""
    if c.label != "green":
        return ""
    bad = [f for f in c.flags if f in ("predates_incident", "seen_before", "ai_suspected", "watermark", "low_relevance")]
    if bad:
        return f"green despite flag {bad[0]}"
    if c.kind == "social_post" or c.source in ("instagram", "exa_social"):
        return "social item labelled green"
    lic = normalize_license(c.license_code, c.license_raw, c.license_url)
    if lic in SAFE_GREEN:
        return "" if c.owner else "CC0/PD without an owner"
    host = (urlparse(c.preview_url or c.landing_url).hostname or "").lower()
    if c.source == "exa_official" and (host in GOV_HOSTS or host.endswith(GOV_SUFFIXES)):
        return ""
    return f"green with license '{lic}' from {c.source}"


def percentile(values: list, p: float) -> float:
    """Nearest-rank percentile."""
    v = sorted(values)
    if not v:
        return 0.0
    k = max(1, math.ceil(p / 100 * len(v)))
    return v[k - 1]


# ---------------------------------------------------------------- cases
def translate(text: str, lang: str) -> str:
    style = ("Hinglish: Hindi written in Roman (Latin) script mixed with English words, as Indian TV anchors speak"
             if lang == "Hinglish" else f"{lang}, in its native script")
    data, meta = llm.call_json(MODEL_SMART, "You translate short news scripts for an Indian newsroom. "
                               'Return ONLY JSON {"text": "..."}. Keep one sentence per line, keep names and numbers.',
                               f"Translate into {style}:\n\n{text}", max_tokens=1500, timeout_s=40)
    if not isinstance(data, dict) or not data.get("text"):
        raise RuntimeError(f"translation to {lang} failed: {meta['error']}")
    return data["text"].strip()


def build_cases() -> list:
    CASES_DIR.mkdir(parents=True, exist_ok=True)
    base = (FIXTURES_DIR / "today_1.txt").read_text(encoding="utf-8").strip()
    cases = [{"case": "today_1 · English", "story": "today_1", "language": "English", "kind": "language",
              "script": base}]
    for lang in LANGS:
        f = CASES_DIR / f"today_1_{lang.lower()}.txt"
        if not f.exists():  # translate once, keep it so reruns compare like with like
            f.write_text(translate(base, lang), encoding="utf-8")
        cases.append({"case": f"today_1 · {lang}", "story": "today_1", "language": lang, "kind": "language",
                      "script": f.read_text(encoding="utf-8")})
    cases += [
        {"case": "kr_market_fire · English", "story": "kr_market_fire", "language": "English", "kind": "story",
         "script": (FIXTURES_DIR / "kr_market_fire.txt").read_text(encoding="utf-8")},
        {"case": "trap (planted 2016 image)", "story": "trap", "language": "English", "kind": "trap",
         "script": (FIXTURES_DIR / "trap_old_image.txt").read_text(encoding="utf-8")},
        {"case": "edge: empty script", "story": None, "language": "-", "kind": "edge", "script": ""},
        {"case": "edge: non-news (recipe)", "story": None, "language": "English", "kind": "edge", "script": RECIPE},
    ]
    return cases


def run_case(case: dict) -> dict:
    from pipeline.rights import is_cleared
    from pipeline.run import run
    row = {"case": case["case"], "language": case["language"], "kind": case["kind"], "crashed": False,
           "error": "", "time_s": 0.0}
    t0 = time.time()
    try:
        r = run(case["script"], inject_urls=case.get("inject"))
    except Exception as e:
        row.update(crashed=True, error=f"{type(e).__name__}: {e}"[:200], time_s=round(time.time() - t0, 1))
        logging.error(traceback.format_exc())
        return row
    inc = r.incident
    all_items = r.final + r.rejected
    row.update(time_s=r.duration_s or round(time.time() - t0, 1),
               detected_language=inc.language, city=inc.location.city, area=inc.location.area,
               event=inc.event_type, incident_date=inc.incident_date,
               final=len(r.final), cleared=sum(is_cleared(c) for c in r.final),
               green=sum(c.label == "green" for c in r.final), blue=sum(c.label == "blue" for c in r.final),
               yellow=sum(c.label == "yellow" for c in r.final), rejected=len(r.rejected))
    fg = [f"{c.id}: {is_false_green(c)}" for c in all_items if is_false_green(c)]
    row["false_greens"] = len(fg)
    row["false_green_detail"] = "; ".join(fg)[:300]
    with_reason = sum(1 for c in r.rejected if (c.reject_reason or "").strip())
    row["rejection_reason_pct"] = round(100 * with_reason / len(r.rejected)) if r.rejected else 100
    exp = EXPECT.get(case["story"] or "")
    if exp:
        chk = extraction_checks(inc, exp)
        row.update(chk)
        row["extraction_acc"] = round(100 * sum(chk.values()) / len(chk))
    if case["kind"] == "trap":
        planted = [c for c in r.final + r.rejected if "planted_by_trap_fixture" in c.flags]
        row["trap_caught"] = bool(planted) and all(c in r.rejected and "predates_incident" in c.flags for c in planted)
        row["trap_reason"] = planted[0].reject_reason if planted else "planted image not evaluated"
    if case["kind"] == "edge":
        row["fake_visuals"] = len(r.final)
        row["edge_ok"] = len(r.final) == 0
        row["edge_note"] = (r.coverage or {}).get("note", "")
    row["model"] = llm.model_note()
    return row


# ---------------------------------------------------------------- summary
def summarise(rows: list) -> dict:
    lat = [r["time_s"] for r in rows if r["kind"] != "edge" and not r["crashed"]]
    lang_rows = [r for r in rows if r["kind"] == "language" and not r["crashed"]]
    cities = {r["language"]: (r.get("city_ok"), r.get("area_ok")) for r in lang_rows}
    trap = next((r for r in rows if r["kind"] == "trap"), {})
    edges = [r for r in rows if r["kind"] == "edge"]
    s = {
        "languages": len(lang_rows),
        "false_greens": sum(r.get("false_greens", 0) for r in rows),
        "rejection_reason_pct": min([r.get("rejection_reason_pct", 100) for r in rows if not r["crashed"]] or [100]),
        "trap_caught": bool(trap.get("trap_caught")),
        "edge_ok": all(not r["crashed"] and r.get("edge_ok") for r in edges),
        "fake_visuals": sum(r.get("fake_visuals", 0) for r in edges),
        "same_place_all_languages": bool(cities) and all(c and a for c, a in cities.values()),
        "crashes": sum(r["crashed"] for r in rows),
        "p50_s": percentile(lat, 50), "p95_s": percentile(lat, 95),
        "extraction_acc_by_language": {r["language"]: r.get("extraction_acc", 0) for r in lang_rows},
        "model": next((r.get("model") for r in rows if r.get("model")), llm.model_note()),
        "run_at": time.strftime("%Y-%m-%d %H:%M"),
    }
    s["headline"] = (f"{s['languages']} languages · {s['false_greens']} false greens · "
                     f"trap {'caught' if s['trap_caught'] else 'MISSED'} · "
                     f"edge cases {'OK' if s['edge_ok'] else 'FAIL'} · p50 {s['p50_s']:.0f} s · p95 {s['p95_s']:.0f} s")
    s["must_pass"] = {
        "false-green rate = 0": s["false_greens"] == 0,
        "rejection reasons 100%": s["rejection_reason_pct"] == 100,
        "trap caught": s["trap_caught"],
        "edge cases: no crash, 0 fake visuals": s["edge_ok"] and s["fake_visuals"] == 0,
        "same place extracted in every language": s["same_place_all_languages"],
        "p95 latency under 45 s (spec budget)": s["p95_s"] <= 45,
    }
    return s


COLS = ["case", "language", "kind", "crashed", "time_s", "detected_language", "city", "area", "event",
        "incident_date", "city_ok", "area_ok", "event_ok", "date_ok", "extraction_acc", "final", "cleared",
        "green", "blue", "yellow", "rejected", "false_greens", "false_green_detail", "rejection_reason_pct",
        "trap_caught", "trap_reason", "fake_visuals", "edge_ok", "edge_note", "model", "error"]


def write(rows: list, s: dict) -> None:
    with (EVAL_DIR / "results.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    (EVAL_DIR / "results.json").write_text(json.dumps({"summary": s, "rows": rows}, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    md = [f"# Eval summary ({s['run_at']} IST, {s['model']})", "", f"**{s['headline']}**", "", "## Must-pass", ""]
    md += [f"- {'✅' if ok else '❌'} {k}" for k, ok in s["must_pass"].items()]
    md += ["", "## Extraction accuracy by language (city, area, event, date)", ""]
    md += [f"- {k}: {v}%" for k, v in s["extraction_acc_by_language"].items()]
    md += ["", "## Cases", "", "| Case | Time s | Place | Cleared | ❌ | False 🟢 | Reasons | Note |",
           "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        note = (r.get("error") or r.get("trap_reason") or r.get("edge_note") or "")[:70]
        place = ", ".join(x for x in [r.get("area"), r.get("city")] if x) or "-"
        md.append(f"| {r['case']} | {r['time_s']} | {place} | {r.get('cleared', '-')} | {r.get('rejected', '-')} | "
                  f"{r.get('false_greens', '-')} | {r.get('rejection_reason_pct', '-')}% | {note} |")
    md += ["", "Instagram ran cached-only (no new hashtag searches). Translations were made once with the "
           "current LLM provider and saved in eval/cases/."]
    (EVAL_DIR / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> int:
    logging.basicConfig(level=logging.ERROR)
    from pipeline.sources import instagram
    instagram.CACHED_ONLY = True
    cases = build_cases()
    print(f"{len(cases)} cases, {PARALLEL} in parallel, Instagram cached-only")
    with ThreadPoolExecutor(max_workers=PARALLEL) as ex:
        rows = list(ex.map(run_case, cases))
    for r in rows:
        print(f"  {r['case']:<28} {r['time_s']:>5} s  crash={r['crashed']}  acc={r.get('extraction_acc', '-')}  "
              f"cleared={r.get('cleared', '-')}  falseG={r.get('false_greens', '-')}  "
              f"{r.get('city', '')}/{r.get('area', '')} {r.get('error', '')}")
    s = summarise(rows)
    write(rows, s)
    print("\n" + s["headline"])
    for k, ok in s["must_pass"].items():
        print(f"  {'✅' if ok else '❌'} {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

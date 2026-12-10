"""Orchestrates the pipeline:
extract -> all sources in parallel -> keyword pre-filter (top 8/source) -> dedupe -> date check
-> vision check (max 16, parallel) -> deterministic rights labels -> RunResult + trace. Never raises."""
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FutTimeout
from typing import Callable, Optional

from . import permissions, reverse, rights, story_check
from .config import MAX_WORKERS, now_ist
from .extract import extract
from .match import match
from .config import MODEL_FAST, MODEL_SMART
from .llm import USAGE, model_note, resolve_model
from .models import Incident, RunResult
from .sources import commons, exa_search, instagram, openverse, youtube
from .verify import date_check, keyword_score, keywords, on_story, vision_check

log = logging.getLogger(__name__)

SOURCE_DEADLINE_S = 20
VISION_DEADLINE_S = 20
TOP_PER_SOURCE = 8
VISION_CAP = 20  # 24 tried; fully cold run was 33.5 s, user rule: >30 s -> 20
MAX_HASHTAGS = 3

SOURCE_LABELS = {
    "commons": "Wikimedia Commons", "openverse": "Openverse", "youtube": "YouTube (CC, today)",
    "exa_official": "Exa official (gov)", "exa_social": "Exa social", "instagram": "Instagram hashtags",
}
DEFAULT_SOURCES = list(SOURCE_LABELS)


def _youtube_queries(inc: Incident) -> list:
    """First incident query + the local-language query (if any) + the city name alone. Max 3 (100 units each)."""
    qs = []
    if inc.queries_incident:
        qs.append(inc.queries_incident[0])
    local = [q for q in inc.queries_incident if re.search(r"[^\x00-\x7f]", q)]
    if local:
        qs.append(local[0])
    if inc.location.city:
        qs.append(inc.location.city)
    for q in inc.queries_incident[1:]:
        if len(qs) >= 3:
            break
        if q not in qs:
            qs.append(q)
    return list(dict.fromkeys(qs))[:3]


PLACE_NOUNS = {"market": "market street", "road": "road", "station": "railway station", "lake": "lake",
               "bridge": "bridge", "canal": "canal", "nagar": "street", "layout": "street", "circle": "junction",
               "junction": "junction", "flyover": "flyover", "hospital": "hospital", "temple": "temple",
               "bazaar": "market street", "chowk": "market street", "port": "port", "airport": "airport"}


# objects that make a useful generic shot for an incident story (preferred over e.g. "commercial building")
EVENT_OBJECTS = ("tender", "fire engine", "firefight", "ambulance", "police", "rescue", "smoke", "crane",
                 "bus", "train", "truck", "boat", "helicopter", "barricade", "hospital", "flood", "debris")


def extra_context_queries(inc: Incident) -> list:
    """Two deterministic context queries added every run: a landmark/street view of the city and a
    generic object shot (e.g. "Bengaluru market street", "fire tender India"). Skips duplicates."""
    loc = inc.location
    city = loc.city or loc.state or ""
    out = []
    if city:
        words = re.findall(r"[a-z]+", f"{loc.area} {loc.place}".lower())
        noun = next((PLACE_NOUNS[w] for w in reversed(words) if w in PLACE_NOUNS), "city street")
        out.append(f"{city} {noun}")
    objs = [o for o in inc.objects if o and len(o) < 40]
    obj = next((o for o in objs if any(w in o.lower() for w in EVENT_OBJECTS)), objs[0] if objs else "")
    if obj:
        obj = re.sub(r"s$", "", obj.strip().lower()) if not obj.lower().endswith("ss") else obj.lower()
        out.append(f"{obj} India")
    have = {q.lower() for q in inc.queries_context}
    return [q for q in dict.fromkeys(out) if q.lower() not in have]


NEWS_EVENT_WORDS = ("fire", "blaze", "accident", "crash", "collision", "protest", "rally", "strike", "march",
                    "weather", "alert", "rain", "flood", "cyclone", "storm", "heat", "earthquake", "landslide",
                    "crime", "murder", "theft", "robbery", "arrest", "police", "attack", "explosion", "blast",
                    "collapse", "announcement", "inauguration", "launch", "election", "outage", "traffic", "stampede")


def gate_blocks(inc: Incident) -> bool:
    """Lenient news gate: block only when the model says 'not news' AND nothing in the extraction looks like an
    event with a place or time. Any location or a recognised event word lets it through."""
    if str(inc.is_news_incident).lower() != "false":
        return False
    loc = inc.location
    if any([loc.place, loc.area, loc.city, loc.state]) or inc.places:
        return False
    text = f"{inc.event_type} {inc.summary_en}".lower()
    return not any(w in text for w in NEWS_EVENT_WORDS)


def trap_url_for(script: str) -> str:
    """The trap image URL when the script is fixtures/trap_old_image.txt (whitespace-insensitive), else ''."""
    from .config import FIXTURES_DIR
    try:
        trap_script = (FIXTURES_DIR / "trap_old_image.txt").read_text(encoding="utf-8")
        url = (FIXTURES_DIR / "trap_image_url.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    norm = lambda s: " ".join((s or "").split())  # noqa: E731
    return url if norm(script) == norm(trap_script) else ""


def _jobs(inc: Incident, sources: list) -> list:
    """(source_name, label_for_trace, callable)"""
    jobs = []
    place_kw, event_kw = keywords(inc)
    if inc.event_type:
        event_kw |= {w for w in re.findall(r"[^\W\d_]{3,}", inc.event_type.lower())}
    ctx_q = list(inc.queries_context) + extra_context_queries(inc)
    for q in ctx_q if "commons" in sources else []:
        jobs.append(("commons", q, lambda q=q: commons.search(q, "context")))
    for q in ctx_q if "openverse" in sources else []:
        jobs.append(("openverse", q, lambda q=q: openverse.search(q, "context")))
    for q in _youtube_queries(inc) if "youtube" in sources else []:
        jobs.append(("youtube", q, lambda q=q: youtube.search(q, "incident")))
    for q in inc.queries_incident[:2] if "exa_official" in sources else []:
        jobs.append(("exa_official", q, lambda q=q: exa_search.official(q, "incident")))
    for q in inc.queries_incident[:2] if "exa_social" in sources else []:
        jobs.append(("exa_social", q, lambda q=q: exa_search.social(q, "incident")))
    for tag in inc.hashtags[:MAX_HASHTAGS] if "instagram" in sources else []:
        jobs.append(("instagram", f"#{tag}",
                     lambda t=tag: instagram.recent(t, sorted(place_kw), sorted(event_kw), "incident")))
    return jobs


def run(script: str, sources: Optional[list] = None,
        on_step: Optional[Callable[[dict], None]] = None, inject_urls: Optional[list] = None,
        force: bool = False) -> RunResult:
    """force=True skips the news gate (the editor clicked "Run anyway")."""
    on_step = on_step or (lambda e: None)
    sources = [s for s in (sources or DEFAULT_SOURCES) if s in SOURCE_LABELS]
    t0 = time.time()
    usage0 = dict(USAGE)
    trace = []

    def emit(entry):
        trace.append(entry)
        try:
            on_step(entry)
        except Exception:
            pass

    started = now_ist().isoformat()
    if not (script or "").strip():
        emit({"step": "input", "ms": 0, "count": 0, "note": "empty script, nothing to search"})
        return RunResult(incident=Incident(), trace=trace, started_at=started,
                         coverage={"status": "None", "note": "Paste a script to begin."})

    # 1. extract
    inc, ex_trace = extract(script)
    for e in ex_trace:
        emit(e)
    if not force and gate_blocks(inc):
        emit({"step": "news gate", "ms": 0, "count": 0, "note": "blocked: clearly not a news incident (Run anyway to override)"})
        return RunResult(incident=inc, trace=trace, started_at=started, duration_s=round(time.time() - t0, 1),
                         coverage={"status": "None", "gated": True, "note": "This doesn't look like a news incident."})
    if not (inc.queries_context or inc.queries_incident):
        emit({"step": "stop", "ms": 0, "count": 0, "note": "no search queries could be made from the script"})
        return RunResult(incident=inc, trace=trace, started_at=started, duration_s=round(time.time() - t0, 1),
                         coverage={"status": "None", "note": "No searchable details found in the script."})
    if force and gate_blocks(inc):
        emit({"step": "news gate", "ms": 0, "count": 1, "note": "overridden by editor (Run anyway)"})

    # story verification runs alongside everything else (links only, never visuals)
    t_sc = time.time()
    sc_ex = ThreadPoolExecutor(max_workers=1)
    sc_fut = sc_ex.submit(story_check.check, inc)

    # 2. sources in parallel
    instagram.start_run()
    jobs = _jobs(inc, sources)
    per = {n: {"ms": 0, "count": 0, "queries": 0, "hits": 0, "done": 0} for n in sources}
    for n, _, _ in jobs:
        per[n]["queries"] += 1
    by_source = {n: [] for n in sources}
    t_src = time.time()
    ex = ThreadPoolExecutor(max_workers=MAX_WORKERS)
    futs = {ex.submit(fn): (n, q) for n, q, fn in jobs}
    try:
        for f in as_completed(futs, timeout=SOURCE_DEADLINE_S):
            n, q = futs[f]
            try:
                res = f.result() or []
            except Exception as e:
                log.warning("%s %r crashed: %s", n, q, e)
                res = []
            p = per[n]
            p["done"] += 1
            p["ms"] = max(p["ms"], int((time.time() - t_src) * 1000))
            p["count"] += len(res)
            p["hits"] += 1 if res else 0
            by_source[n].extend(res)
    except FutTimeout:
        log.warning("source deadline hit; partial results")
    ex.shutdown(wait=False, cancel_futures=True)
    for n in sources:
        p = per[n]
        note = f"{p['hits']}/{p['queries']} queries returned results" if p["queries"] else "no queries"
        if p["queries"] - p["done"]:
            note += f"; {p['queries'] - p['done']} abandoned after {SOURCE_DEADLINE_S}s"
        if n == "instagram":
            st = instagram.RUN_STATE
            note += f"; {st['new']} new hashtag(s), quota {instagram.quota_used()}/30"
            if st["blocked"]:
                note += f"; Instagram quota protected, skipped #{', #'.join(st['blocked'])}"
        emit({"step": f"source: {n}", "ms": p["ms"], "count": p["count"], "note": note,
              "queries": p["queries"], "hits": p["hits"]})

    # 3. noise control: dedupe, keyword rank, top N per source. Cut items are dropped silently (never evaluated).
    t_f = time.time()
    seen, kept, raw_total = set(), [], 0
    for n in sources:
        uniq = []
        for c in by_source[n]:
            raw_total += 1
            k = c.landing_url or c.preview_url or c.id
            if k in seen:
                continue
            seen.add(k)
            uniq.append(c)
        scored = sorted(uniq, key=lambda c: keyword_score(c, inc), reverse=True)
        if n in ("exa_official", "exa_social"):
            # search-engine hits must mention the place at all, or they are off-story
            scored = [c for c in scored if on_story(c, inc)]
        kept.extend(scored[:TOP_PER_SOURCE])
    emit({"step": "pre-filter", "ms": int((time.time() - t_f) * 1000), "count": len(kept),
          "note": f"{raw_total} raw → {len(kept)} kept (dedupe + top {TOP_PER_SOURCE}/source by keyword overlap)"})

    # 3a. trap fixture: the known 2016 photo joins the pool AS IF found by search; automatic checks must catch it
    trap = trap_url_for(script)
    if trap:
        t_p = time.time()
        from .config import FIXTURES_DIR
        pc = commons.from_url(trap, "incident", as_search_result=True,
                              fallback_json=FIXTURES_DIR / "trap_image_commons.json")
        if pc:
            pc.flags.append("planted_by_trap_fixture")  # informational only, never a reject reason
            kept = [pc] + [c for c in kept if c.landing_url != pc.landing_url]
        emit({"step": "trap fixture", "ms": int((time.time() - t_p) * 1000), "count": 1 if pc else 0,
              "note": "test image planted by trap fixture" if pc else "trap image could not be loaded"})

    # 3b. API/eval only (no UI field): planted images treated as incident visuals
    if inject_urls:
        t_i = time.time()
        planted = [c for c in (commons.from_url(u, "incident") for u in inject_urls if u.strip()) if c]
        urls = {c.landing_url for c in planted}
        kept = planted + [c for c in kept if c.landing_url not in urls]
        emit({"step": "inject (debug)", "ms": int((time.time() - t_i) * 1000), "count": len(planted),
              "note": f"{len(planted)} planted image(s) added as incident candidates"})

    # 4. date check (deterministic) before spending vision calls
    for c in kept:
        date_check(c, inc)
    caught = [c for c in kept if "predates_incident" in c.flags]
    meta_n = sum(1 for c in kept if "metadata" in (getattr(c, "checks", None) or []))
    emit({"step": "backdate check: metadata", "ms": 0, "count": len(caught),
          "note": f"{meta_n} image(s) checked (Commons DateTimeOriginal + upload, YouTube publishedAt, page dates); "
                  + (f"{len(caught)} incident visual(s) dated before {inc.incident_date}" if caught
                     else "no incident visual predates the incident")})

    # 5. vision check: incident images first, then context round-robin across sources, cap VISION_CAP
    imgs = [c for c in kept if c.preview_url and c.kind != "social_post" and "predates_incident" not in c.flags]
    inc_imgs = [c for c in imgs if c.category == "incident"]
    ctx_by = {}
    for c in imgs:
        if c.category != "incident":
            ctx_by.setdefault(c.source, []).append(c)
    ctx_rr = []
    while any(ctx_by.values()):
        for s in list(ctx_by):
            if ctx_by[s]:
                ctx_rr.append(ctx_by[s].pop(0))
    to_check = (inc_imgs + ctx_rr)[:VISION_CAP]
    unchecked = [c for c in imgs if c not in to_check]
    t_v = time.time()
    vex = ThreadPoolExecutor(max_workers=MAX_WORKERS)
    vfuts = {vex.submit(vision_check, c, inc): c for c in to_check}
    vdone = vfail = 0
    try:
        for f in as_completed(vfuts, timeout=VISION_DEADLINE_S):
            vdone += 1
            try:
                if (f.result() or {}).get("error"):
                    vfail += 1
            except Exception:
                vfail += 1
    except FutTimeout:
        log.warning("vision deadline hit")
    vex.shutdown(wait=False, cancel_futures=True)
    timed_out = [c for c in to_check if c.relevance is None]
    for c in timed_out:
        if "vision_failed" not in c.flags:
            c.flags.append("vision_failed")
    emit({"step": f"vision check ({resolve_model(MODEL_FAST)})", "ms": int((time.time() - t_v) * 1000), "count": len(to_check),
          "note": f"{vdone} done, {vfail} failed, {len(timed_out)} unchecked at deadline; "
                  f"{len(unchecked)} lower-ranked images skipped (cap {VISION_CAP})"})

    # 5a. near-duplicates (pHash of the in-memory thumbnails): keep the best-quality copy
    from . import quality
    dups = quality.mark_duplicates(kept)
    q_small = sum(1 for c in kept if quality.tier(c) == "too_small")
    emit({"step": "quality check (rules)", "ms": 0, "count": dups + q_small,
          "note": f"{dups} near-duplicate(s) marked, {q_small} image(s) under {quality.MIN_WIDTH} px wide"})

    # 5b. reverse image "seen before?" on top incident images not on Wikimedia (never social)
    t_r = time.time()
    rv = reverse.check([c for c in kept if c not in unchecked], inc.incident_date)
    emit({"step": "seen-before check (SerpAPI Lens)", "ms": int((time.time() - t_r) * 1000), "count": rv["checked"],
          "note": rv["error"] or f"Seen-before check: {rv['checked']} images checked, {rv['seen']} seen before"})

    # 6. rights labels. Evaluated = vision-checked images + social/page items + date-flagged.
    evaluated = [c for c in kept if c not in unchecked]
    final, rejected = [], []
    for c in evaluated:
        if "vision_failed" in c.flags and "predates_incident" not in c.flags:
            continue  # could not verify; not shown, not rejected (honest: we didn't evaluate it)
        permissions.attach(c)
        rights.apply(c, inc)
        (rejected if c.label == rights.REJECTED else final).append(c)
    # put caught/planted first, then by relevance
    rejected.sort(key=lambda c: (0 if "predates_incident" in c.flags else 1, -(c.trust_score or 0)))
    order = {"green": 0, "blue": 1, "yellow": 2}
    final.sort(key=lambda c: (order.get(c.label, 3), -(c.trust_score or 0)))
    counts = {k: sum(1 for c in final if c.label == k) for k in ("green", "blue", "yellow")}
    emit({"step": "rights labels (rules, not LLM)", "ms": 0, "count": len(final),
          "note": f"🟢 {counts['green']} · 🔵 {counts['blue']} · 🟡 {counts['yellow']} · ❌ {len(rejected)}"})

    # 7. script-line matching (one Sonnet call over final items)
    mres = match(inc, final)
    matched = sum(1 for c in final if c.script_line_idx is not None)
    covered = len({c.script_line_idx for c in final if c.script_line_idx is not None})
    emit({"step": f"script-line match ({resolve_model(MODEL_SMART)})", "ms": mres["ms"], "count": matched,
          "note": mres["error"] or f"{covered}/{len(inc.script_lines)} script lines have a visual"})

    try:
        sc = sc_fut.result(timeout=max(1.0, 15 - (time.time() - t_sc)))
    except Exception as e:
        sc = {"confirmed": False, "count": 0, "headline": story_check.UNCONFIRMED, "links": [],
              "error": f"timeout or error: {type(e).__name__}"}
    sc_ex.shutdown(wait=False, cancel_futures=True)
    emit({"step": "story check (Exa news, links only)", "ms": int((time.time() - t_sc) * 1000), "count": sc["count"],
          "note": sc["error"] or sc["headline"]})

    dur = round(time.time() - t0, 1)
    tok_in = USAGE["input_tokens"] - usage0["input_tokens"]
    tok_out = USAGE["output_tokens"] - usage0["output_tokens"]
    emit({"step": model_note(), "ms": 0, "count": USAGE["calls"] - usage0["calls"],
          "note": "LLM calls this run" + (" · Anthropic unavailable, switched to Gemini" if "fallback" in model_note() else "")})
    emit({"step": "total", "ms": int(dur * 1000), "count": len(final),
          "note": f"{'under' if dur <= 45 else 'OVER'} 45 s budget; LLM tokens {tok_in} in / {tok_out} out"})

    inc_safe = [c for c in final if c.category == "incident" and c.label in ("green", "blue")]
    inc_rev = [c for c in final if c.category == "incident" and c.label == "yellow"]
    ctx = [c for c in final if c.category == "context"]
    status = "Full" if inc_safe and ctx else ("Partial" if (inc_rev or ctx or inc_safe) else "None")
    missing = []
    if not inc_safe:
        missing.append("No rights-safe incident photo yet.")
    n_social = sum(1 for c in final if c.label == "yellow" and c.kind == "social_post")
    n_border = sum(1 for c in final if c.label == "yellow" and c.kind != "social_post")
    if n_social:
        missing.append(f"{n_social} social post(s) need review.")
    if n_border:
        missing.append(f"{n_border} borderline visual(s) need an editor check.")
    if not ctx:
        missing.append("No safe context visuals found.")
    if not inc_safe:
        missing.append("Official releases usually appear within 1–3 hours. Re-check later.")
    cov = {"status": status, "incident_safe": len(inc_safe), "incident_review": len(inc_rev),
           "context": len(ctx), "rejected": len(rejected), **counts, "missing": " ".join(missing),
           "tokens_in": tok_in, "tokens_out": tok_out,
           "lines_covered": covered, "lines_total": len(inc.script_lines), "storyboard": mres["storyboard"]}
    return RunResult(incident=inc, final=final, rejected=rejected, coverage=cov, trace=trace, story_check=sc,
                     started_at=started, duration_s=dur)


# ---------------------------------------------------------------- DEMO_SAFE replay
def _run_path(script: str):
    import hashlib
    from .config import CACHE_DIR
    d = CACHE_DIR / "runs"
    d.mkdir(parents=True, exist_ok=True)
    return d / (hashlib.sha1(script.strip().encode("utf-8")).hexdigest() + ".pkl")


def save_good_run(script: str, result: RunResult) -> None:
    """Persist a successful run (has final items) for DEMO_SAFE replay."""
    import pickle
    if not result.final:
        return
    try:
        _run_path(script).write_bytes(pickle.dumps(result))
    except Exception as e:
        log.warning("could not save run: %s", e)


def load_good_run(script: str) -> Optional[RunResult]:
    """Local .cache/runs first; if none, the committed sanitized demo_cache/ (fresh deploys)."""
    import pickle
    p = _run_path(script)
    try:
        if p.exists():
            return pickle.loads(p.read_bytes())
    except Exception:
        pass
    from . import demo_cache
    return demo_cache.load(script)


def relabel(result: RunResult) -> RunResult:
    """Re-apply stored permissions + rights to an existing result (after grant/decline). No network."""
    items = list(result.final) + list(result.rejected)
    final, rejected = [], []
    for c in items:
        permissions.attach(c)
        rights.apply(c, result.incident)
        (rejected if c.label == rights.REJECTED else final).append(c)
    rejected.sort(key=lambda c: (0 if "predates_incident" in c.flags else 1, -(c.trust_score or 0)))
    order = {"green": 0, "blue": 1, "yellow": 2}
    final.sort(key=lambda c: (order.get(c.label, 3), -(c.trust_score or 0)))
    result.final, result.rejected = final, rejected
    for k in ("green", "blue", "yellow"):
        result.coverage[k] = sum(1 for c in final if c.label == k)
    result.coverage["rejected"] = len(rejected)
    return result

"""Orchestrates the pipeline: extract -> all source queries in parallel -> RunResult + trace.
Never raises. Slow sources are abandoned at SOURCE_DEADLINE_S; partial results are returned."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FutTimeout
from typing import Callable, Optional

from .config import MAX_WORKERS, now_ist
from .extract import extract
from .llm import USAGE
from .models import Incident, RunResult
from .sources import commons, openverse, youtube

log = logging.getLogger(__name__)

SOURCE_DEADLINE_S = 20
YOUTUBE_MAX_QUERIES = 2  # search.list costs 100 quota units each

# name -> (search fn, which queries, category)
SOURCES = {
    "commons": (commons.search, "context", "context"),
    "openverse": (openverse.search, "context", "context"),
    "youtube": (youtube.search, "incident", "incident"),
}
DEFAULT_SOURCES = list(SOURCES)


def _queries(inc: Incident, which: str, name: str) -> list:
    qs = inc.queries_context if which == "context" else inc.queries_incident
    return qs[:YOUTUBE_MAX_QUERIES] if name == "youtube" else qs


def run(script: str, sources: Optional[list] = None,
        on_step: Optional[Callable[[dict], None]] = None) -> RunResult:
    on_step = on_step or (lambda e: None)
    sources = [s for s in (sources or DEFAULT_SOURCES) if s in SOURCES]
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
        return RunResult(incident=Incident(), trace=trace, started_at=started, duration_s=0.0,
                         coverage={"status": "None", "note": "Paste a script to begin."})

    inc, ex_trace = extract(script)
    for e in ex_trace:
        emit(e)

    jobs = [(name, q) for name in sources for q in _queries(inc, SOURCES[name][1], name)]
    per_source = {n: {"ms": 0, "count": 0, "queries": 0, "hits": 0, "failed": 0} for n in sources}
    found = []
    t_src = time.time()
    ex = ThreadPoolExecutor(max_workers=MAX_WORKERS)
    futs = {}
    for name, q in jobs:
        fn, _, cat = SOURCES[name]
        futs[ex.submit(lambda fn=fn, q=q, cat=cat: (time.time(), fn(q, category=cat)))] = (name, q, time.time())
    try:
        for f in as_completed(futs, timeout=SOURCE_DEADLINE_S):
            name, q, ts = futs[f]
            ps = per_source[name]
            ps["queries"] += 1
            try:
                _, res = f.result()
            except Exception as e:
                log.warning("%s %r crashed: %s", name, q, e)
                res = []
                ps["failed"] += 1
            ps["ms"] = max(ps["ms"], int((time.time() - t_src) * 1000))
            ps["count"] += len(res)
            ps["hits"] += 1 if res else 0
            found.extend(res)
    except FutTimeout:
        log.warning("source deadline %ss hit; returning partial results", SOURCE_DEADLINE_S)
    ex.shutdown(wait=False, cancel_futures=True)

    for name in sources:
        ps = per_source[name]
        total_q = sum(1 for n, _ in jobs if n == name)
        missing = total_q - ps["queries"]
        note = f"{ps['hits']}/{total_q} queries returned results"
        if missing:
            note += f"; {missing} abandoned after {SOURCE_DEADLINE_S}s"
        if not total_q:
            note = "no queries for this source"
        emit({"step": f"source: {name}", "ms": ps["ms"], "count": ps["count"], "note": note,
              "queries": total_q, "hits": ps["hits"]})

    # dedupe (same file can match several queries)
    seen, final = set(), []
    for c in found:
        k = c.landing_url or c.preview_url or c.id
        if k in seen:
            continue
        seen.add(k)
        final.append(c)
    emit({"step": "dedupe", "ms": 0, "count": len(final), "note": f"{len(found) - len(final)} duplicates removed"})

    dur = round(time.time() - t0, 1)
    tok_in = USAGE["input_tokens"] - usage0["input_tokens"]
    tok_out = USAGE["output_tokens"] - usage0["output_tokens"]
    emit({"step": "total", "ms": int(dur * 1000), "count": len(final),
          "note": f"sources wall {int((time.time() - t_src) * 1000)} ms; LLM tokens {tok_in} in / {tok_out} out"})
    n_inc = sum(1 for c in final if c.category == "incident")
    n_ctx = len(final) - n_inc
    cov = {"incident": n_inc, "context": n_ctx,
           "status": "Full" if n_inc and n_ctx else ("Partial" if (n_inc or n_ctx) else "None")}
    return RunResult(incident=inc, final=final, rejected=[], coverage=cov, trace=trace,
                     started_at=started, duration_s=dur)

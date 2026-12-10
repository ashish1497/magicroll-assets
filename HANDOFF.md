# HANDOFF: MagicRoll Internet Assets Agent
Last updated: 2026-12-10 15:52 IST  ·  Last commit: b48e4e2 "Phase 1 done"

## Current status
Phase: 1  ·  State: done, waiting for approval
L1 Fetch works end to end: script → Claude extraction → Commons + Openverse + YouTube in parallel → card grid UI with preview, source, owner, date, license. Runs in 4–7 s. No rights labels or filtering yet (Phase 2).

## Done (cumulative)
- [x] Phase 0: setup + smoke test (✅ Anthropic, ✅ Commons, ✅ Openverse, ✅ YouTube, ✅ Exa, ✅ SerpAPI Lens, ⚠️ Instagram not verified)
- [x] Phase 1: llm.py (JSON calls, timeout, retry, token usage), extract.py (Sonnet 30 s + 1 retry → Haiku fallback), net.py (cached GET, date parsing, time tags), sources commons/openverse/youtube, run.py (parallel, 20 s source deadline, per-step trace), app.py (fixture loader, source toggles, progress, top strip, incident card, Final list grid, How it works trace)
- [x] tests/test_dates.py (7 pass)
- [x] fixtures/today_1.txt written by Claude (teammate's file was empty): Surat CNG car fire on Chalthan Canal Road, 10 Dec 2026, paraphrased from today's news

## In progress
- Nothing half-built.

## Next step (exact)
1. User must SAVE META_APP_SECRET + META_ACCESS_TOKEN in magicroll-assets/.env (still blank on disk). Then: `python exchange_token.py` once, then Instagram check only: `python -c "import smoke_test as s; print(s.check_instagram())"`.
2. On "approved", Phase 2: pipeline/rights.py + tests/test_rights.py (≥10 cases), Exa official + social sources (use `exa.search(..., contents=...)`, not deprecated search_and_contents), Instagram source with embeds, vision check (Haiku, image by URL, max 24, 20 s timeout), incident/context split, credit lines, Final list with label pills, Rejected tab.
3. Phase 2 must filter context noise: e.g. KR Market queries return unrelated Openverse CC0 fruit/garland photos; today_1 returned "Fire incident at SIDCO factory" (an incident photo from another event, Indian Army license) as context.

## How to run
pip install -r requirements.txt · python smoke_test.py · streamlit run app.py · pytest -q · python eval/run_eval.py
(Windows: set PYTHONIOENCODING=utf-8 for emoji console output.)

## Environment
Keys present: ANTHROPIC ✅ YOUTUBE ✅ EXA ✅ SERPAPI ✅ META (app id ✅, IG user ✅, secret ❌, token ❌) GEMINI ✅ (no values here)
Meta: App ID 1157495643724838 · IG user 17841479687722903 · Graph v27.0 · token type <not exchanged> · expires <unknown>
Instagram hashtag quota used this week: 1/30 → bengaluru (17841563905095300, verified before this build; no Instagram calls made by this build yet)

## Key decisions and deviations from BUILD_SPEC
- Python 3.12.10 instead of 3.11 (only version installed).
- No `.env` existed initially; blank one created from `.env.example`, user filled it.
- Anthropic SDK 2.19 removed `temperature`; dropped everywhere. Determinism relies on strict JSON prompts + defensive parsing.
- LLM timeouts exceed spec's 8 s: extraction 30 s + 1 retry per model, Sonnet → Haiku fallback (logged in trace). Observed Sonnet extraction latency 3.4–3.6 s (the 14 s Phase 0 call was a cold start).
- HTTP calls keep 8 s timeout; whole source fan-out has a 20 s deadline, after which slow queries are abandoned and partial results returned.
- Added pipeline/llm.py (shared Claude wrapper) and pipeline/net.py (shared cached GET, date helpers); not in the spec layout but keeps sources simple.
- YouTube limited to first 2 incident queries per run (search.list = 100 quota units; 10k/day).
- Commons search adds `filetype:bitmap` and keeps only jpeg/png/webp/tiff.
- Openverse has no upload date; `posted_at` = `indexed_on` (index date, approximate). Date checks only apply to incident visuals, and Openverse is a context source.
- SerpAPI Lens cannot fetch upload.wikimedia.org URLs; smoke test uses a YouTube thumbnail. Phase 4 reverse image must account for this.
- Phase 1 "description" = raw title; vision descriptions come in Phase 2.
- UI shows at most 30 context cards (Phase 1 has no relevance filter yet).

## Known issues / risks
- Instagram unverified (Meta secret/token blank on disk) → Instagram source stays off until fixed.
- No incident visuals for either fixture: no CC YouTube uploads matched today. Expected; Exa official/social + Instagram (Phase 2) are the incident sources.
- Context results are noisy until the Phase 2 vision relevance filter.
- Openverse anonymous rate limits: cache (30 min) mitigates; heavy eval runs may hit 429 → logged as warning, returns [].

## Test status
pytest: 7 passed · fixtures: kr_market_fire ✅ 4.0–6.2 s (115 context, 0 incident) · today_1 (Surat car fire) ✅ 7.1 s (32 context, 0 incident) · UI AppTest: 0 exceptions · eval: not run

## Files map
- app.py: Streamlit UI (Phase 1: fetch view)
- exchange_token.py: Meta short → long-lived token, rewrites .env, prints only expiry
- smoke_test.py: per-service ✅/❌/⚠️ checks
- pipeline/config.py: env, model names, IST helpers, User-Agent, known hashtag IDs
- pipeline/cache.py: disk JSON cache + hashtag registry/quota
- pipeline/models.py: Incident, Location, Candidate, RunResult
- pipeline/llm.py: Claude JSON call wrapper (timeout, retry, bad-JSON retry, token usage)
- pipeline/extract.py: script → Incident (Sonnet, Haiku fallback)
- pipeline/net.py: cached GET, HTML strip, date parsing, time tags
- pipeline/sources/commons.py, openverse.py (context), youtube.py (incident, CC + today)
- pipeline/run.py: orchestration, parallel fan-out, trace, coverage
- tests/test_dates.py: date/time-tag/JSON parsing tests
- fixtures/: kr_market_fire.txt, today_1.txt (Surat), others empty for teammates

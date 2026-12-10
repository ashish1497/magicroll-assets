# HANDOFF: MagicRoll Internet Assets Agent
Last updated: 2026-12-10 15:15 IST  ·  Last commit: 0a26530 "Phase 0 done: 6/7 smoke checks pass"

## Current status
Phase: 1  ·  State: in progress
Phase 0 built. Keys added: Commons, Openverse, YouTube, Exa, SerpAPI Lens ✅. Anthropic ✅ (new key). Instagram ⚠️ skipped: META_APP_SECRET and META_ACCESS_TOKEN still blank, so exchange_token.py has not run.

## Done (cumulative)
- [x] Phase 0: repo layout, requirements, .env.example, .gitignore, CLAUDE.md (spec §1–4, 6A, 11), config.py, cache.py, models.py, exchange_token.py, smoke_test.py, placeholder app.py, git init
- [x] Smoke test: ✅ Commons, ✅ Openverse, ✅ YouTube (10 CC videos today), ✅ Exa (5 today), ✅ SerpAPI Lens (60 matches), ✅ Anthropic (Haiku 'OK', 14 s) · ⚠️ Instagram (no token)
- [x] Placeholder app loads with 0 exceptions (Streamlit AppTest)

## In progress
- Nothing half-built. Phase 0 approved. Starting Phase 1. Instagram still unverified: user reported adding Meta secret/token at ~15:20 but .env on disk (saved 14:58) still has them blank; exchange + IG check skipped again.

## Next step (exact)
1. Build Phase 1: pipeline/llm.py, extract.py, sources/commons.py, openverse.py, youtube.py, run.py, basic UI. Test on kr_market_fire + today_1.
2. User must SAVE META_APP_SECRET + META_ACCESS_TOKEN in magicroll-assets/.env; then run exchange_token.py once + Instagram check only (before Phase 2).
2. Run `python exchange_token.py` ONCE (converts META_ACCESS_TOKEN to long-lived, rewrites .env; prints only expiry days).
3. Run `python smoke_test.py`; record ✅/❌ per service here. Fix any ❌ before Phase 1.
4. On "approved": start Phase 1 (extract.py, sources/commons.py, openverse.py, youtube.py, run.py, basic UI).

## How to run
pip install -r requirements.txt · python smoke_test.py · streamlit run app.py · pytest -q · python eval/run_eval.py
(On Windows, set `PYTHONIOENCODING=utf-8` if emoji output errors in the console.)

## Environment
Keys present: ANTHROPIC ✅ YOUTUBE ✅ EXA ✅ SERPAPI ✅ META (app id ✅, IG user ✅, secret ❌, token ❌) GEMINI ✅ (no values here)
Meta: App ID 1157495643724838 · IG user 17841479687722903 · Graph v27.0 · token type <unknown, not yet exchanged> · expires <unknown>
Instagram hashtag quota used this week: 1/30 → bengaluru (17841563905095300, verified before this build; stored in config.KNOWN_HASHTAG_IDS, registered in .cache on first Instagram call)

## Key decisions and deviations from BUILD_SPEC
- Python 3.12.10 used instead of 3.11 (only version installed; all deps install and import fine).
- No `.env` was found in the chosen folder (`GTM Hackathon/`) or Downloads, so a blank one was created from `.env.example`. The spec's "already here" assumption did not hold.
- Project folder is `C:\Users\varun\GTM Hackathon\magicroll-assets\`; BUILD_SPEC.md copied from Downloads/Hackathon_gtm.md.
- Smoke-test YouTube/Exa count "API OK, 0 results today" as ✅ (zero results is a data condition, not a failure).
- SerpAPI Lens smoke check uses a public Commons image (Eiffel Tower thumb).
- Anthropic SDK 2.19 removed the `temperature` parameter from messages.create; spec's temperature=0 is dropped everywhere (rely on strict JSON prompts + defensive parsing instead).
- SerpAPI Google Lens cannot fetch upload.wikimedia.org URLs (returns 'no results'); Flickr/YouTube images work. Smoke test uses a YouTube thumbnail. Phase 4 reverse-image: skip or note Commons-hosted images.
- LLM call timeouts exceed the spec's 8 s (see Known issues).
- Exa `search_and_contents` is deprecated (still works); switch to `search(..., contents={...})` in Phase 2.
- Hashtag quota is tracked in `.cache/meta/hashtags.json` (first-use timestamp per tag, 7-day window).

## Known issues / risks
- Anthropic latency: a 10-token Haiku call took 14 s. Spec says 8 s timeout per external call; LLM calls will use a longer timeout (30 s extraction, 20 s vision) or nothing would finish → logged deviation, revisit if latency stays high.
- Instagram unverified (no Meta secret/token) → Instagram source can be disabled; pipeline degrades gracefully.
- Console emoji on Windows needs PYTHONIOENCODING=utf-8.

## Test status
pytest: no tests yet (tests arrive in Phase 2) · fixtures: kr_market_fire.txt created; today_1/today_2/regional_kannada/trap_old_image empty for teammates · eval: not run

## Files map
- app.py: Streamlit placeholder (title, key status, disclaimer, disabled Find visuals)
- exchange_token.py: Meta short → long-lived token, rewrites .env, prints only expiry
- smoke_test.py: per-service ✅/❌/⚠️ checks
- pipeline/config.py: env loading, models, IST time helpers, User-Agent, known hashtag IDs
- pipeline/cache.py: disk JSON cache (sha1 keys, TTL) + hashtag registry/quota
- pipeline/models.py: Incident, Location, Candidate, RunResult dataclasses
- fixtures/: kr_market_fire.txt + empty placeholders

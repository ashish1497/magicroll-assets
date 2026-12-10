# HANDOFF: MagicRoll Internet Assets Agent
Last updated: 2026-12-10 15:20 IST (real clock)  ·  Last commit: c9693be "Phase 2 done"

## Current status
Phase: 2  ·  State: done, waiting for approval
L2 Filter works: 6 sources in parallel → keyword pre-filter (top 8/source) → date check → Haiku vision (max 16, parallel) → deterministic rights labels → Final list (incident/context, pills, reasons, copyable credit lines), Needs review tab, Rejected tab. Runs 15–22 s (budget 45 s).

## Done (cumulative)
- [x] Phase 0: setup + smoke test (✅ Anthropic, Commons, Openverse, YouTube, Exa, SerpAPI Lens, Instagram)
- [x] Meta token exchanged to long-lived (expires in 60 days, ~2027-02-08); Instagram check ✅ (#bengaluru 25 recent posts)
- [x] Phase 1: extract (Sonnet → Haiku fallback), Commons/Openverse/YouTube, parallel run.py, basic UI
- [x] Phase 2: rights.py + tests/test_rights.py (18 cases), exa_search.py (official gov + social), instagram.py (hashtag IDs cached, max 3/run, quota guard at 27, embed-only), wider YouTube (first incident query + local-language query + city alone, max 3), verify.py (keyword pre-filter, on_story check for Exa pages, date check, Haiku vision), run.py pipeline, app.py tabs: Final list / Needs review / Rejected / How it works
- [x] pytest 25 pass

## In progress
- Nothing half-built.

## Next step (exact)
1. On "approved", Phase 3: "Caught: old image reused" badge already renders for predates_incident/seen_before; add inject-URL debug field (expander) that plants an old Commons image as an incident candidate → must land in Rejected with predates_incident.
2. Surface AI-suspected flag (already a reject reason; show ai_reason in Rejected row).
3. Regional language end-to-end: fill fixtures/regional_kannada.txt (write a Kannada script of today's incident if teammates haven't), check extraction + local-language YouTube query.
4. match.py script-line matching (Sonnet, one call) and show matched line on cards.
5. Coverage meter: already computed in run.py coverage{} (status + missing); polish tiles.
6. DEMO_SAFE replay: save last successful RunResult per script hash in .cache/runs/, sidebar toggle replays it if live run returns 0 final.
7. Consider lowering run-to-run variance: vision relevance is nondeterministic (no temperature in SDK 2.19); borderline 6/10 context items flip between runs.

## How to run
pip install -r requirements.txt · python smoke_test.py · streamlit run app.py · pytest -q · python eval/run_eval.py
(Windows: set PYTHONIOENCODING=utf-8 for emoji console output.)

## Environment
Keys present: ANTHROPIC ✅ YOUTUBE ✅ EXA ✅ SERPAPI ✅ META ✅ (long-lived token) GEMINI ✅ (no values here)
Meta: App ID 1157495643724838 · IG user 17841479687722903 · Graph v27.0 · token type long-lived · expires ~2027-02-08
Instagram hashtag quota used this week: see sidebar / `python -c "from pipeline import cache; print(cache.hashtag_quota_used())"`. Started at 1/30 (bengaluru); KR Market + Surat runs searched up to 6 new tags (≤3 per run).

## Key decisions and deviations from BUILD_SPEC
- Python 3.12.10 instead of 3.11.
- Anthropic SDK 2.19 removed `temperature`; dropped everywhere. Consequence: vision relevance varies between runs.
- Haiku 5.5 spends part of max_tokens on internal reasoning: vision needs max_tokens=1000 (300 truncated JSON).
- LLM timeouts > spec's 8 s: extraction 30 s + 1 retry, vision 20 s + 1 retry; whole vision stage 20 s deadline; source fan-out 20 s deadline.
- Images for vision are downloaded by our code (with User-Agent), resized to 640 px and sent as base64 (Wikimedia blocks some fetchers). Never done for social posts.
- Noise control: per source top 8 by keyword overlap (place words ×2, event/object words ×1), dedupe by landing URL, vision cap 16 (incident images first, then context round-robin across sources). Items cut by the cap are dropped, not Rejected. Items whose vision call failed are also dropped (not evaluated).
- Exa page hits must mention a place word (not the state) AND an event/object word, else dropped (gov search returned weather/ATS pages).
- Instagram caption filter: keyword match only (place AND event word), no LLM caption check (time).
- Exa official: gov page with og:image on a gov domain → 🟢 candidate (vision-checked); otherwise 🟡 link-only page card.
- Vision may re-categorise Commons/Openverse images as incident; incident images dated before today are then rejected as predates_incident.
- Final list shows only 🟢/🔵/🟡; Needs review tab repeats the 🟡 items (approvals in Phase 4).
- st.components.v1.html is deprecated (warning) but still works; used for Instagram + YouTube embeds.
- Phase 0/1 HANDOFF/PROGRESS timestamps (15:15–15:52) were estimates ahead of the real clock; real time at Phase 2 end is ~15:20 IST.

## Known issues / risks
- Few final items: KR Market (fictional story) 2–5 final; Surat 2–3 final. No rights-safe incident photo yet for either (expected for same-day news).
- Exa social returns 0 results for today on both stories (index lag); Instagram is the live social source.
- Run-to-run variance in vision relevance (see above).
- Openverse anonymous rate limit; cache 30 min.
- Hashtag quota: 10/30 used by 15:24 (extraction produced new tags each run). Fixed: extraction cached per script for 6 h. Eval (3B) must reuse cached extractions and skip Instagram for translations.

## Test status
pytest: 25 passed · fixtures: kr_market_fire ✅ 17.6 s (🔵2 ❌14) / UI run 15 s (1 incident, 4 context, 1 review, 12 rejected) · today_1 Surat ✅ 16–22 s (run A: 🟢1 🔵1 ❌12; run B: 🟡3 IG reels ❌16) · UI AppTest 0 exceptions · eval: not run

## Files map
- app.py: Streamlit UI (Final list, Needs review, Rejected, How it works)
- exchange_token.py, smoke_test.py
- pipeline/config.py, cache.py (+ hashtag registry/quota), models.py, llm.py, net.py
- pipeline/extract.py: script → Incident (Sonnet, Haiku fallback)
- pipeline/sources/: commons.py, openverse.py (context); youtube.py, exa_search.py (official, social), instagram.py (incident)
- pipeline/verify.py: keywords, keyword_score, on_story, date_check, vision_check
- pipeline/rights.py: deterministic labels + credit lines + blocklist
- pipeline/run.py: orchestration, pre-filter, vision cap, labels, coverage, trace
- tests/: test_dates.py, test_rights.py
- fixtures/: kr_market_fire.txt, today_1.txt (Surat), others empty

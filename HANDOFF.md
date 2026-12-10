# HANDOFF: MagicRoll Internet Assets Agent
Last updated: 2026-12-10 15:28 IST  ·  Last commit: see PROGRESS.log last line, "Phase 3 done"

## Current status
Phase: 3  ·  State: done, waiting for approval (demo build for the 16:15 checkpoint)
L3 Verify works: date check catches planted/old images ("Caught: old image reused" badge + inject-URL debug field + trap image), AI-suspected reason shown in Rejected, Kannada end to end, script-line matching on every card, coverage meter + "what's missing", DEMO_SAFE replay. All 4 fixtures pass in 5–21 s.

## Done (cumulative)
- [x] Phase 0: setup + smoke test (all 7 services ✅; Meta long-lived token, expires ~2027-02-08)
- [x] Phase 1: extract (Sonnet → Haiku fallback, cached per script 6 h), Commons/Openverse/YouTube, parallel run.py, basic UI
- [x] Phase 2: rights.py, Exa official/social, Instagram (embed only), wider YouTube, pre-filter, Haiku vision, Final/Review/Rejected tabs
- [x] Phase 3 fixes: credit lines name the actual license (CC0 / Public domain / official release + release URL); vision verdicts cached per image URL + incident (deterministic); relevance 5–6 → 🟡 "borderline relevance, editor check", <5 → ❌; Instagram max 2 new hashtags/run, hard stop at 22/30 (cached-only + "Instagram quota protected" note); sidebar "Hashtags used: n/30"; metric strip Time · 🟢 · 🔵 · 🟡 · ❌ · Coverage
- [x] Phase 3: date check trace step + dated reject reason; commons.from_url inject; fixtures/trap_image_url.txt (2016 Jeevanbheemanagar fire, CC BY-SA 4.0, only catchable by date); fixtures/trap_old_image.txt; fixtures/regional_kannada.txt (Claude translation of kr_market_fire); match.py (one Sonnet call); coverage missing text; DEMO_SAFE (.cache/runs/<sha1>.pkl)
- [x] pytest 29 pass

## In progress
- Nothing half-built.

## Next step (exact)
1. WAIT for "approved" (checkpoint 16:15 IST). Then Phase 3B: eval/ per BUILD_SPEC §10 (test_cases.csv, translate.py into 8 languages from today_1, run_eval.py max 3 parallel, results.csv, summary.md, Metrics tab). Translations must NOT call Instagram (pass sources without "instagram"); quota is 12/30, hard stop 22.
2. Then Phase 4 in order: Storyboard tab (coverage["storyboard"] already returned by match.py), trust score, approvals + receipt, reverse image (Lens can't fetch upload.wikimedia.org; use Flickr/YouTube or skip Commons), story verification, re-check, voice, README.

## How to run
pip install -r requirements.txt · python smoke_test.py · streamlit run app.py · pytest -q · python eval/run_eval.py
(Windows: set PYTHONIOENCODING=utf-8 for emoji console output.)

## Environment
Keys present: ANTHROPIC ✅ YOUTUBE ✅ EXA ✅ SERPAPI ✅ META ✅ (long-lived token) GEMINI ✅ (no values here)
Meta: App ID 1157495643724838 · IG user 17841479687722903 · Graph v27.0 · token type long-lived · expires ~2027-02-08
Instagram hashtag quota used this week: see sidebar / `python -c "from pipeline import cache; print(cache.hashtag_quota_used())"`. Started at 1/30 (bengaluru); KR Market + Surat runs searched up to 6 new tags (≤3 per run).

## Key decisions and deviations from BUILD_SPEC
- Official-release credit line uses the release page URL as proof, not a separate "PIB policy link" (no verified policy URL; avoided inventing one).
- Borderline band: relevance 5–6 inclusive → 🟡 (keeps the underlying license credit line); <5 → ❌ "Not related to this story (relevance below 5/10)". Spec said <6 reject; changed per user.
- Vision cache key = preview URL + (event_type|city|area|incident_date); stored forever in .cache/vision/.
- Injected (planted) images bypass the pre-filter and are always evaluated as incident visuals.
- GODL-India (Government Open Data License) is treated as unknown → ❌ (stricter); could map to 🔵 later.
- DEMO_SAFE replays only when a live run returns 0 final items; it saves every run with ≥1 final item.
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
pytest: 29 passed · fixtures (15:25 IST): kr_market_fire PASS 17.3 s (🔵1 🟡3 ❌13, lines 4/4) · today_1 Surat PASS 13.6 s (🟡1 ❌14, lines 1/4) · regional_kannada PASS 20.8 s (detected Kannada, KR Market/Bengaluru, 🔵1 🟡1 ❌14, Kannada incident query generated) · trap_old_image + injected 2016 photo PASS 4.9 s (caught: predates_incident, dated 2016-02-01) · UI AppTest trap flow: 0 exceptions, Caught badge shown, 10 "Supports line" captions · eval: not run

## Files map
- app.py: Streamlit UI (Final list, Needs review, Rejected, How it works)
- exchange_token.py, smoke_test.py
- pipeline/config.py, cache.py (+ hashtag registry/quota), models.py, llm.py, net.py
- pipeline/extract.py: script → Incident (Sonnet, Haiku fallback)
- pipeline/sources/: commons.py, openverse.py (context); youtube.py, exa_search.py (official, social), instagram.py (incident)
- pipeline/verify.py: keywords, keyword_score, on_story, date_check, vision_check
- pipeline/rights.py: deterministic labels + credit lines + blocklist + borderline downgrade
- pipeline/match.py: script-line matching (Sonnet)
- pipeline/run.py: orchestration, pre-filter, vision cap, labels, coverage, trace
- tests/: test_dates.py, test_rights.py
- fixtures/: kr_market_fire.txt, today_1.txt (Surat), others empty

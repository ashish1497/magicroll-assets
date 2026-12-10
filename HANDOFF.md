# HANDOFF: MagicRoll Internet Assets Agent
Last updated: 2026-12-10 15:52 IST  ·  Last commit: see PROGRESS.log last line, "Storyboard: done"

## Current status
Phase: 4 work list, item 3 (Storyboard)  ·  State: done, waiting for approval
Item 3 done: Storyboard tab (first tab) maps each script line → best cleared visual (incident before context, then 🟢>🔵>approved 🟡), duration (words ÷ 2.5 s), credit line, up to 2 alternates; gap cards offer "use a context visual" and an inline permission request; "Send to MagicRoll editor" is a mock (toast + JSON payload) and is blocked if any line uses an item that is not cleared.

## Done (cumulative)
- [x] Phase 0: setup + smoke test (all 7 services ✅; Meta long-lived token, expires ~2027-02-08)
- [x] Phase 1: extract (Sonnet → Haiku fallback, cached per script 6 h), Commons/Openverse/YouTube, parallel run.py, basic UI
- [x] Phase 2: rights.py, Exa official/social, Instagram (embed only), wider YouTube, pre-filter, Haiku vision, Final/Review/Rejected tabs
- [x] Phase 3 fixes: credit lines name the actual license (CC0 / Public domain / official release + release URL); vision verdicts cached per image URL + incident (deterministic); relevance 5–6 → 🟡 "borderline relevance, editor check", <5 → ❌; Instagram max 2 new hashtags/run, hard stop at 22/30 (cached-only + "Instagram quota protected" note); sidebar "Hashtags used: n/30"; metric strip Time · 🟢 · 🔵 · 🟡 · ❌ · Coverage
- [x] Phase 3: date check trace step + dated reject reason; commons.from_url inject; fixtures/trap_image_url.txt (2016 Jeevanbheemanagar fire, CC BY-SA 4.0, only catchable by date); fixtures/trap_old_image.txt; fixtures/regional_kannada.txt (Claude translation of kr_market_fire); match.py (one Sonnet call); coverage missing text; DEMO_SAFE (.cache/runs/<sha1>.pkl)
- [x] Work item 1 UGC permission flow: pipeline/permissions.py (draft_request via Sonnet translation + English template, grant/decline store in .cache/permissions/records.json, event log .cache/permissions/log.jsonl), Candidate.permission field, rights.py social branch (granted → 🔵 + "Courtesy: <name> on <Platform>, used with permission (<permalink>)"; declined → ❌), run.relabel(), Needs review tab panels + Permission log table
- [x] Work item 2 approvals + receipt: permissions.approve/reject (+grant proof, newsroom param), rights.assign_label editor-decision layer (approved borderline → original 🟢/🔵 "Editor confirmed relevance"; approved other 🟡 → stays 🟡 "Approved for limited news use", counts as cleared; rejected → ❌ "Rejected by editor"; hard rejects never overridable), rights.is_cleared, pipeline/export.py (receipt_rows, to_csv, to_json), app: sidebar Newsroom/Editor, approval_panel, permission_panel with proof + stale-draft guard, Rights receipt tab with 2 download buttons, Decision log table
- [x] Work item 3 Storyboard: pipeline/storyboard.py (build with editor overrides honoured only for cleared items, duration_s, validate, payload), tests/test_storyboard.py (8), app Storyboard tab with alternates "Use", "Reset to automatic pick", gap cards (context picker + permission_panel(prefix)), mock send + payload expander; overrides reset on each new run
- [x] pytest 45 pass

## In progress
- Nothing half-built.

## Next step (exact)
1. WAIT for "approved" on item 3.
2. Then work item 4: GODL-India → 🔵 with credit "Photo: <owner>, GODL-India (<license url or https://data.gov.in/government-open-data-license-india>), via <domain>"; normalize_license returns "godl"; add test(s). Check Commons GODL items (e.g. "INS Surat firing rocket.png" from Government of India) move from ❌ to 🔵.
3. Remaining order: 5 README.md · 6 scripts/target_channels.py → gtm/target_channels.csv · 7 Phase 3B lite eval + Metrics tab · 8 Trust score · 9 Reverse image (SerpAPI, top 5 incident images not on Wikimedia) · 10 Story verification panel (links only).
4. Rules: one item at a time; after each: pytest + kr_market_fire run, HANDOFF + PROGRESS, commit "<item>: done", short report, STOP. Never send messages automatically; new hashtags only via the quota guard. Delete test decisions from .cache/permissions after UI tests.

## How to run
pip install -r requirements.txt · python smoke_test.py · streamlit run app.py · pytest -q · python eval/run_eval.py
(Windows: set PYTHONIOENCODING=utf-8 for emoji console output.)

## Environment
Keys present: ANTHROPIC ✅ YOUTUBE ✅ EXA ✅ SERPAPI ✅ META ✅ (long-lived token) GEMINI ✅ (no values here)
Meta: App ID 1157495643724838 · IG user 17841479687722903 · Graph v27.0 · token type long-lived · expires ~2027-02-08
Instagram hashtag quota used this week: see sidebar / `python -c "from pipeline import cache; print(cache.hashtag_quota_used())"`. Started at 1/30 (bengaluru); KR Market + Surat runs searched up to 6 new tags (≤3 per run).

## Key decisions and deviations from BUILD_SPEC
- Storyboard uses only cleared items (rights.is_cleared). Lines with no cleared visual are sent as explicit gaps (gap: true, visual: null) with a warning; sending is blocked only when a chosen item is not (or no longer) cleared, per user rule.
- Storyboard ranking: incident > context, then 🟢 > 🔵 > approved 🟡, then the matcher's pick for that line, then relevance. The same visual may be reused on several lines if the editor chooses it.
- Payload: visual_url = preview image for images; embed_link = landing URL for videos and social posts.
- Editor decisions share one store (.cache/permissions/records.json keyed by post/landing URL) with statuses granted / declined (social) and approved / rejected (other 🟡). Event log: .cache/permissions/log.jsonl.
- An approved news-channel / link-only 🟡 stays 🟡 (never upgraded on a risky item, spec hard rule 2) but is "cleared" and appears in the receipt as "Needs review (approved)".
- Rights receipt = all cleared visuals: 🟢/🔵 by license (approver "auto (license rule)", proof = license URL) + permission grants (proof = editor's Proof field or post link) + editor-approved 🟡.
- Editor name moved to the sidebar (one field for all decisions); default newsroom name "Our newsroom".
- Permission requests are drafted only; the editor copies and sends them. Granting needs the editor name AND the creator's name/handle for the credit. Permission records are keyed by post permalink and persist across runs (.cache, not committed).
- Permission credit format: "Courtesy: <name> on <Platform>, used with permission (<permalink>)".
- Test grant/decline records created during verification were deleted so the demo starts clean.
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
pytest: 45 passed (8 new storyboard tests) · kr_market_fire 11 s (🔵1 🟡3 ❌13); storyboard 4 lines ≈16 s, 3 gaps → "use context visual" fills a gap (2 gaps left), mock send payload OK · trap fixture UI: 4 gap cards each with a permission quick action; grant from the gap card fills line 1 with the 🔵 permission credit; payload marks 3 gaps; 0 exceptions (test decisions deleted) · eval: not run

## Files map
- app.py: Streamlit UI (Final list, Needs review, Rejected, How it works)
- exchange_token.py, smoke_test.py
- pipeline/config.py, cache.py (+ hashtag registry/quota), models.py, llm.py, net.py
- pipeline/extract.py: script → Incident (Sonnet, Haiku fallback)
- pipeline/sources/: commons.py, openverse.py (context); youtube.py, exa_search.py (official, social), instagram.py (incident)
- pipeline/verify.py: keywords, keyword_score, on_story, date_check, vision_check
- pipeline/rights.py: deterministic labels + credit lines + blocklist + borderline downgrade
- pipeline/match.py: script-line matching (Sonnet)
- pipeline/permissions.py: permission drafts + editor decisions (grant/decline/approve/reject) + log
- pipeline/export.py: rights receipt rows, CSV, JSON
- pipeline/storyboard.py: per-line best cleared visual, alternates, validation, mock payload
- pipeline/run.py: orchestration, pre-filter, vision cap, labels, coverage, trace
- tests/: test_dates.py, test_rights.py
- fixtures/: kr_market_fire.txt, today_1.txt (Surat), others empty

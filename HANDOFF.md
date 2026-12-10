# HANDOFF: MagicRoll Internet Assets Agent
Last updated: 2026-12-10 IST  ·  Branch ui-v2 (worktree ../magicroll-ui-v2, port 8503). NOT merged, NOT pushed

## Current status
Mentor checkpoint, 2026-12-10 19:40 IST. Demo-ready: themed UI (ui_theme.py + .streamlit/config.toml), cache warm for kr_market_fire, today_1, regional_kannada, trap (each ~3 s warm). App runs with `streamlit run app.py` (http://localhost:8501). Gemini fallback active (Anthropic key 401).
Next: deploy prep (step 3 of the mentor message), then items 11–14 (11 Re-check, 12 voice, 13 polish, 14 deploy — partly done in deploy prep).

## Done (cumulative)
- [x] Phase 0: setup + smoke test (all 7 services ✅; Meta long-lived token, expires ~2027-02-08)
- [x] Phase 1: extract (Sonnet → Haiku fallback, cached per script 6 h), Commons/Openverse/YouTube, parallel run.py, basic UI
- [x] Phase 2: rights.py, Exa official/social, Instagram (embed only), wider YouTube, pre-filter, Haiku vision, Final/Review/Rejected tabs
- [x] Phase 3 fixes: credit lines name the actual license (CC0 / Public domain / official release + release URL); vision verdicts cached per image URL + incident (deterministic); relevance 5–6 → 🟡 "borderline relevance, editor check", <5 → ❌; Instagram max 2 new hashtags/run, hard stop at 22/30 (cached-only + "Instagram quota protected" note); sidebar "Hashtags used: n/30"; metric strip Time · 🟢 · 🔵 · 🟡 · ❌ · Coverage
- [x] Phase 3: date check trace step + dated reject reason; commons.from_url inject; fixtures/trap_image_url.txt (2016 Jeevanbheemanagar fire, CC BY-SA 4.0, only catchable by date); fixtures/trap_old_image.txt; fixtures/regional_kannada.txt (Claude translation of kr_market_fire); match.py (one Sonnet call); coverage missing text; DEMO_SAFE (.cache/runs/<sha1>.pkl)
- [x] Work item 1 UGC permission flow: pipeline/permissions.py (draft_request via Sonnet translation + English template, grant/decline store in .cache/permissions/records.json, event log .cache/permissions/log.jsonl), Candidate.permission field, rights.py social branch (granted → 🔵 + "Courtesy: <name> on <Platform>, used with permission (<permalink>)"; declined → ❌), run.relabel(), Needs review tab panels + Permission log table
- [x] Work item 2 approvals + receipt: permissions.approve/reject (+grant proof, newsroom param), rights.assign_label editor-decision layer (approved borderline → original 🟢/🔵 "Editor confirmed relevance"; approved other 🟡 → stays 🟡 "Approved for limited news use", counts as cleared; rejected → ❌ "Rejected by editor"; hard rejects never overridable), rights.is_cleared, pipeline/export.py (receipt_rows, to_csv, to_json), app: sidebar Newsroom/Editor, approval_panel, permission_panel with proof + stale-draft guard, Rights receipt tab with 2 download buttons, Decision log table
- [x] Work item 3 Storyboard: pipeline/storyboard.py (build with editor overrides honoured only for cleared items, duration_s, validate, payload), tests/test_storyboard.py (8), app Storyboard tab with alternates "Use", "Reset to automatic pick", gap cards (context picker + permission_panel(prefix)), mock send + payload expander; overrides reset on each new run
- [x] Storyboard gap suggestions: storyboard.suggested_fill (rules: digits/attribution/casualty words → text card; place name or traffic/road words → map of <place>; else anchor shot), in payload + gap card
- [x] Work item 4 GODL-India → 🔵: normalize_license returns "godl"; credit "Photo: <owner>, GODL-India (<license url, default data.gov.in gazette PDF>), via <source>"; owner still required; never 🟢
- [x] Work item 5 README.md: what it does, 2-minute walkthrough, sources and tools, level reached (L3 + power-ups), run steps, known limits
- [x] Work item 6 GTM targets: scripts/target_channels.py (6 native-language news searches for Shorts in last 7 days → channels.list → uploads playlist paging (≤4 pages) → videos.list durations ≤180 s = Shorts; excludes NDTV/Aaj Tak/India Today/ABP*/Zee*/Republic* + TV9 Bharatvarsh/News18 India/CNN-News18; excludes non-Indian channels by channel country (or description hints if country blank) and entertainment/tech/sports "news"; icp_fit_score graded; why_target), gtm/target_channels.csv (20 rows), gtm/outreach_drafts.csv (10 drafts, status "draft, not sent"), tests/test_targets.py (9)
- [x] Item 6 fixes: excluded Doordarshan/DD/Akashvani, Times Network (Times Now, Mirror Now, ET Now, Zoom), weather-only channels, India TV, political-party channels; word-boundary matching ("ADD News" no longer hits "dd news"); Hindi scored 25 if name/description names an Indian state/city (regional), 15 if generic national; 1 extra search "यूपी बिहार न्यूज़"; refilled to 20 (2 regional Hindi: Prabhat Khabar Jharkhand, Prabhat Khabar Bihar); outreach drafts regenerated for new top 10. Extra quota: 138 units.
- [x] Item 13 code: VISION_CAP 16 → 24; run.extra_context_queries adds 2 context queries per run (city landmark/street from the area noun, e.g. "Bengaluru market street"; generic object, e.g. "commercial building India") to Commons + Openverse; storyboard._fill_gaps_with_context fills remaining gaps with unused 🟢/🔵 context images (never 🟡, one line per image), flagged context_fill in payload and captioned in the UI.
- [x] LLM fallback: pipeline/llm.py is the single interface (extract, vision, match, translate, permission drafts all use call_json). LLM_PROVIDER auto|anthropic|gemini; auto switches to Gemini once on 401/403/credit errors and stays there for the process (logged once). Gemini models discovered via the models list: latest stable gemini-X.Y-flash (now gemini-3.8-flash) for vision/match; extraction uses the latest stable Pro only if at least as new, else the same Flash. JSON mode, thinkingLevel "low" (dropped automatically if a model rejects it), key in x-goog-api-key header. Vision only fetches commons/openverse/youtube/exa_official/injected previews into memory (verify.can_fetch); social never fetched; Gemini never gets a URL. Vision cache key unchanged (image URL + incident), so verdicts are shared across providers. Model note in run trace + sidebar. smoke_test has a Gemini check.
- [x] Item 13 measured (Gemini): see Test status. Vision cap lowered 24 → 20 after a fully cold run took 33.5 s. Object query now prefers event objects (fire tender, ambulance, police…).
- [x] Item 7 eval: eval/run_eval.py (9 cases: today_1 in English/Hindi/Kannada/Tamil/Hinglish, kr_market_fire, trap with injected 2016 image, empty, non-news recipe; translations made once with the current provider and saved in eval/cases/; Instagram CACHED_ONLY; 3 cases in parallel) → eval/results.csv, eval/results.json, eval/summary.md. Independent false-green audit (is_false_green), rejection-reason coverage, trap check, edge checks, per-language extraction checks (city, area, event, date; native-script aliases), p50/p95 nearest rank.
- [x] Non-news gate: extraction returns is_news_incident; false → run stops before any search (recipe previously produced 3 visuals). Extraction cache key bumped to extract-v2.
- [x] Metrics tab (headline, p50/p95, false greens, reasons %, must-pass list, extraction accuracy bar chart, scoreboard, latency per case) + same panel in an expander on the start screen.
- [x] Lenient news gate: prompt says true for any event/announcement with a place or time, false only for recipes, poems, lyrics, code, ads, chat; queries always filled. run.gate_blocks blocks only if the model says not-news AND there is no location and no event word. Blocked runs show "This doesn't look like a news incident" + a "Run anyway" button (run(force=True), traced "overridden by editor"). Live check: protest and IMD weather alert pass; recipe and poem blocked.
- [x] Extraction writes place names in standard English map spelling (Tamil eval had given "Salthan" for Chalthan). Extraction cache key now extract-v4.
- [x] Item 8 trust score: pipeline/score.py (spec 5.7: 0.35 relevance + 0.25 recency + 0.20 authenticity + 0.20 rights confidence; one-line note), computed inside rights.apply so it updates with every label change; shown on every card with a tooltip; sorts Final list sections, Needs review, Rejected (trap stays first) and run/relabel order; storyboard tie-break and context gap fill use trust. Never changes a label.
- [x] Fix A: unverified social posts (never image-checked) capped at trust 50, note starts "unverified social post (not image-checked)"; after Permission granted the cap stays and the note adds "permission on file".
- [x] Item 9 reverse image: pipeline/reverse.py. SerpAPI Google Lens type=exact_matches on the top 5 incident images (by relevance) not hosted on Wikimedia/Wikipedia; never instagram/exa_social/social_post. An exact match on a BLOCK_DOMAINS site, or on a page dated before the incident (Lens dates like "Today", "3 days ago", "Feb 2, 2025" parsed), sets seen_before + evidence {domain, link, why}; rights rejects with "Seen before: appeared earlier at <domain> (<why>). Evidence: <link>". The item's own page is ignored (same URL), but the same thumbnail on another YouTube video counts. Cached per image URL forever. Trace: "Seen-before check: N images checked, M seen before".
- [x] Item 10 story verification: pipeline/story_check.py, Exa news search (category news, no include-domain filter, social/video/wiki excluded) since 00:00 IST, run in a background thread alongside the pipeline (15 s cap). A hit counts only if it names the SPECIFIC place (area/place phrase or its distinctive words, e.g. "chalthan"; generic words like road/market/canal ignored; city only if no area) AND the event (with synonyms). Panel under the incident card: "Story confirmed by N reports today" + up to 5 links (title, outlet, time, newest first), or "Not yet confirmed by news outlets. Verify before publishing." Stored in RunResult.story_check; links only, never visuals. Trace step "story check (Exa news, links only)".
- [x] UI theme: ui_theme.py (apply_editorial_theme, render_visual_card, coverage_strip) + .streamlit/config.toml. All cards (Final list, Needs review, Rejected, Storyboard) use render_visual_card via app.card_item(); label "caught" for predates_incident / seen_before; social posts are link cards only (is_social, media never rendered; the old Instagram iframe embed is no longer shown). Credit line st.code + buttons kept under each card. Coverage strip under the metric tiles. Old app.py saved in scratchpad before the change (not in repo; git history has it).
- [x] Deploy prep: config.env() reads st.secrets first, then .env; .gitignore adds .streamlit/secrets.toml, *.token, *token*.json, *.pem, *.key; requirements.txt pinned (streamlit 1.68.0 …); runtime.txt python-3.12 + .python-version; DEPLOY.md (private repo → share.streamlit.io → secrets TOML, names only); scripts/scan_secrets.py. Scan: 0 secret values in 65 tracked files and 45 commits; only public identifiers (META_APP_ID, META_IG_USER_ID, from BUILD_SPEC) appear; blanked in .env.example and removed as a code default. Pushed (user approved) to PRIVATE repo github.com/varunagarwal-hub/magicroll-assets, branch master + tag mentor-checkpoint.
- [x] demo_cache/: sanitized JSON copies of the DEMO_SAFE runs for kr_market_fire, today_1, regional_kannada, trap_old_image (+ manifest.json), via scripts/export_demo_cache.py → pipeline/demo_cache.py. Strips access_token/key/signature-style URL params (also inside embed HTML), drops social-CDN URLs and editor permission records; refuses to write if scripts/scan_secrets.find_secrets() finds any .env or environment secret value or key pattern. run.load_good_run() uses .cache/runs first, else demo_cache/. JSON, not pickle (no code execution on load, scannable). scan_secrets.py now also scans demo_cache/*.json and environment values. Committed, NOT pushed (user asked to be told first).
- [x] pytest 110 pass

## In progress
- Nothing half-built.

## Next step (exact)
1. WAIT for "approved".
2. Item 11 "Re-check" button: re-run the same script bypassing the search cache (Commons/Openverse/YouTube/Exa/Instagram responses and story check), keeping the vision and Lens caches; "New" badge on items not in the previous run (compare candidate ids); line "N new visuals since HH:MM" or "No new visuals since HH:MM" (time = previous run start, IST).
3. Item 12 voice input: st.audio_input → Gemini transcription (GEMINI_API_KEY) into the script box; Hindi/Kannada/Tamil; hide the mic without a key; graceful errors.
4. Item 13 polish: friendly empty states, consistent copy (sentence case, verb-first buttons, no exclamation marks), faster repeat runs, no debug text outside the "Debug" expander.
5. Item 14 deploy prep: config reads st.secrets when present else .env; .env/.cache/tokens git-ignored; scan repo AND git history for leaked keys and report; pinned requirements, Python 3.12 runtime, .streamlit/config.toml theme; DEPLOY.md for Streamlit Community Cloud (PRIVATE repo, secrets in TOML, names only); give exact git commands for remote + push; DO NOT push without approval.
6. Rules: one item at a time; after each: pytest + kr_market_fire run, HANDOFF + PROGRESS, commit, short report, STOP. Never send messages automatically; new hashtags only via the quota guard; never send social media to Lens.

## How to run
pip install -r requirements.txt · python smoke_test.py · streamlit run app.py · pytest -q · python eval/run_eval.py
(Windows: set PYTHONIOENCODING=utf-8 for emoji console output.)

## Environment
Keys present: ANTHROPIC ✅ YOUTUBE ✅ EXA ✅ SERPAPI ✅ META ✅ (long-lived token) GEMINI ✅ (no values here)
Meta: App ID 1157495643724838 · IG user 17841479687722903 · Graph v27.0 · token type long-lived · expires ~2027-02-08
Instagram hashtag quota used this week: see sidebar / `python -c "from pipeline import cache; print(cache.hashtag_quota_used())"`. Started at 1/30 (bengaluru); KR Market + Surat runs searched up to 6 new tags (≤3 per run).

## Key decisions and deviations from BUILD_SPEC
- ui-v2 STEP 3 (voice input): pipeline/voice.py transcribes st.audio_input recordings with Gemini audio (REST, inline audio, JSON mode, temperature 0) in the spoken language's own script, punctuated, one sentence per line, never translated. Language selector Auto/English/Hindi/Kannada/Telugu/Tamil/Hinglish (Roman script). The transcript fills the editable script box, with a "Detected: <language>" badge, and "Find visuals" sits right below; "Auto-run after recording" toggle (default off). Each recording is transcribed once (session hash) and the transcript cached 24 h by audio hash; audio stays in memory. Friendly messages for no audio, < 2 s (WAV length), no speech, failure (one retry). Mic hidden without GEMINI_API_KEY. Real round trips verified: English (Windows TTS, word for word), Hindi and Kannada (Gemini TTS: 93% / 86% match to the source text, own scripts kept). The browser mic itself still needs a live try on :8503.
- ui-v2 STEP 2 (image quality/type): real sizes from Commons (iiprop=size, original), Openverse width/height, YouTube best still (maxres > standard > high); official pages use the fetched file's size. Rules in pipeline/quality.py (deterministic): < 640 px wide rejected "Too small for video", 640-1279 SD, 1280+ HD; vision now returns image_type (photo, video_still kept; map forced to context; illustration/logo_or_icon/screenshot/document_or_scan/infographic/meme/ai_art rejected with a reason), clarity < 5 rejected, crop_9x16_ok → "9:16 OK" + 3 trust points. Near-duplicates: imagehash pHash of the in-memory 640 px thumbnail (stored in the vision cache, key v3), Hamming ≤ 6, keep the largest/clearest copy. Reason order: Caught (old image) > quality/type > AI/watermark/low relevance > licence. Cards show "Quality: 1920×1080 · HD · photo · 9:16 OK". Audit: python scripts/audit_images.py [--measure] → eval/audit/before.md / after.md. New dependency imagehash==4.3.2 (pulls scipy, PyWavelets).
- Trap demo no longer depends on Commons being up: the trap file lookup is cached permanently, retried once, then falls back to fixtures/trap_image_commons.json (public Commons API response). Added after an eval run missed the trap during Commons HTTP 429 rate limiting.
- ui-v2 STEP 1 (automatic backdate check): the manual "inject image URL" field is gone. Every image candidate (not social posts) gets checks: metadata (Commons DateTimeOriginal + upload timestamp, Openverse dates, YouTube publishedAt, official page publish date), Lens exact-match earliest date (top 5 incident images), and a vision "looks older/different event" hint (vision cache key v2). Any incident visual whose earliest dated evidence predates the incident → "Caught: old image reused. Earliest evidence: <date> (<source>)". The vision hint is a reason line only, on incident visuals only, and never rejects by itself. Running fixtures/trap_old_image.txt plants the 2016 Commons photo as a normal search result (trace: "test image planted by trap fixture"); eval's trap check uses that. run(inject_urls=...) stays as a code-only API.
- Worktree setup: MAGICROLL_ENV_FILE points at the main checkout's .env (no key copies); INSTAGRAM_CACHED_ONLY=1 forces Instagram cached-only for the whole process; the worktree .cache is a copy with access tokens stripped.
- Instagram hashtag quota reached the 22/30 hard stop during the 2026-12-10 local UI test (a pasted trap script differed slightly from the fixture, so it was re-extracted). Instagram is cached-only until older hashtags age out of the 7-day window. Use the sidebar fixture loader for demos.
- Theme cards show social posts as link cards only (user instruction "media never rendered"), replacing the Instagram oEmbed iframe; the post stays embed-or-link per spec.
- Story check excludes social, YouTube, Reddit, LinkedIn and Wikipedia (not news reports) even though the user asked for "no domain filter": there is no include filter, only these exclusions. Matching is stricter than on_story: the first version "confirmed" the fictional KR Market story with a Bengaluru bus accident and a Pune market fire.
- Reverse image uses Lens exact_matches, not visual_matches: visual matches gave 3/5 false "seen before" on KR (e.g. a different cold-wave story on news18); exact matches gave 1 real catch (thumbnail reused from a Feb 2025 YouTube video).
- An exact match on a news/agency domain rejects even if dated today (it may be their footage); conservative by design.
- Trust recency follows spec 5.7 literally (1.0 today, then 0.7 ≤7 days, 0.5 ≤1 year, 0.3 older, 0.4 unknown), so archival context photos score lower than same-day posts; relevance not vision-checked (social posts) counts as 0.5. Within each section items sort by trust; Final list across labels still orders green → blue → yellow in run results, the app sections sort by trust only.
- "Run anyway" bypasses only the news gate; rights, date and vision checks still apply.
- Eval latency is measured with 3 cases in parallel (shared Gemini/API rate), so single-run latency is a little lower. Edge cases are excluded from p50/p95.
- False green = any 🟢 that is not (CC0/PD with an owner) or (official gov image on a gov.in/nic.in host), or any 🟢 with a reject flag or on a social item; checked independently of rights.py.
- Vision rubric kept strict (user decision): context yield stays low by design.
- Deviation: Gemini fallback added because the Anthropic key was revoked; switch back by setting LLM_PROVIDER=anthropic once a new key is in .env.
- Gemini Pro not used for extraction: the only stable Pro available (gemini-2.5-pro) is older than gemini-3.8-flash, so the rule picks Flash. Previews (-preview) are never auto-selected.
- Trace label for vision shows the model that would be used; when every verdict comes from cache and no call was made yet in the session, it can still name Claude (no call was made).
- Item 6: also excluded India TV (national Hindi network, same class as the user's list) and political-party channels (BJP, Congress, AIMIM, AAP, TMC, DMK…): not newsrooms.
- Item 13: gap fill uses only 🟢/🔵 context IMAGES that are not already on another line; 🟡 approved items are never auto-placed (the editor can still pick them). The extra queries are deterministic (no prompt change, so cached extractions still get them).
- Target channels: "ABP" and "Zee" excluded in all forms (user listed them without "national"); TV9 and News18 only their national channels (TV9 Bharatvarsh, News18 India, CNN-News18), so regional arms like News18 Tamil Nadu remain eligible.
- Shorts = uploads ≤ 180 s (YouTube Shorts limit is 3 min). Upload counts page up to 200 per channel; "200+" / "28.6+" marks the cap.
- ICP score: language (25 regional / 15 Hindi) + news (25 title, 18 description-only, 5 none) + daily Shorts (25 at ≥7 in 7 days, scaled below) + size (25 for 50k–1M, 18 for 10k–50k or 1M–2M, 10 for 2k–10k or 2M–10M, 5 hidden). Hindi channels rank lower by design, so none made the top 20.
- YouTube quota for item 6 across all runs today ≈ 910 units (first run 683, paging fix 185, reruns from cache ≈ 42). Responses cached 6 h.
- Storyboard uses only cleared items (rights.is_cleared). Gaps never block sending (user confirmed); they are sent as gap: true, visual: null, suggested_fill. Sending is blocked only when a chosen item is not (or no longer) cleared.
- GODL-India is 🔵 (attribution required), using the license URL from Commons metadata; credit names the source platform (e.g. Wikimedia Commons) for consistency with other credit lines.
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
pytest: 103 passed · warm runs: kr_market_fire 3.0 s (🔵1 🟡2 ❌17), today_1 3.6 s (🟡5, story confirmed by 10 reports), regional_kannada 2.8 s (🔵1 🟡2), trap 3.4 s (caught 1) · UI AppTest with theme: KR 7 cards + strip, trap with injected image 24 cards / 2 "Caught", 0 exceptions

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
- scripts/target_channels.py: GTM target list + outreach drafts → gtm/
- fixtures/: kr_market_fire.txt, today_1.txt (Surat), others empty

# CLAUDE.md — MagicRoll Internet Assets Agent

Copied from BUILD_SPEC.md sections 1–4, 6A, 11. BUILD_SPEC.md is the source of truth.
If HANDOFF.md exists, read it first and resume from its "Next step". Build one phase at a time; after each phase update HANDOFF.md + PROGRESS.log, commit, STOP and wait for "approved".
Never print, log or write any key or token.

## 1. The brief (do not drift from this)

**The gap:** Video engines only work with the assets a user uploads. When breaking news hits, a newsroom may not have its own visuals yet, while photos and clips are already appearing online. Grabbing them directly risks copyright strikes, takedowns and legal trouble.

**The mission:** Build an "Internet Assets" agent inside a video engine (MagicRoll.ai). The user pastes a script about a **real incident from today**. The agent searches the web live, checks each visual's rights, and returns a final list: *"These are the visuals I will use to create the video for this story."*

**The flow:**
1. **Add the script.** A story about an incident from today.
2. **Understand the incident.** What happened, where, when, people, places, objects.
3. **Search two kinds of visuals:**
   - **INCIDENT** visuals show the event itself (e.g. fire-service photos).
   - **CONTEXT** visuals show the place, people or objects (e.g. the market area, fire tenders).
4. **Filter.** Keep only visuals that are relevant, recent, **real** (not AI-made, edited, or reused from an old event), clear, and rights-safe.
5. **Final list.** Each visual has: preview, source link + owner, posted time, one-line description, rights label with reason, ready-to-use credit line.

**Example test script:** "A massive fire broke out at a commercial building in Bengaluru's KR Market area this morning. Fire officials say 8 fire tenders were sent to the spot. No casualties have been reported so far. Traffic in the area has been diverted."

**Levels (judged):**
- **L1 Fetch:** script → key details → search → visual list with preview, source, date, description. A complete L1 is a valid submission.
- **L2 Filter:** separate incident vs context visuals, add rights labels and credit lines, remove old or unrelated visuals.
- **L3 Verify:** a "Rejected visuals" list with reasons, AI-generated image detection, regional-language scripts.
- **Power-ups:** scripts in Indian regional languages; match each visual to a specific script line; catch a fake or old planted image and explain why it was rejected.

**Deliverables:** a working demo (paste a script about today's incident → final visual list with rights labels); a 2-minute walkthrough of how the agent works and checks rights; a short note on sources, tools and the level reached.

**Judging (out of 100):** It Works Live 30 · Fit With Problem 25 · GTM Thinking 20 · Real Proof 15 · Clear Demo 10. **Judges paste FRESH scripts about incidents from today.** The app must survive new input.

---


## 2. Rights labels: the only three allowed in the final list

| Label | When | Credit line format |
|---|---|---|
| 🟢 **Free to use** | Public domain, CC0, PDM, or an official government public release (e.g. PIB, `*.gov.in` / `*.nic.in` press-release pages, where the image is hosted on that official domain). | `Photo: {owner} (public domain / official release), via {source}` |
| 🔵 **Free with credit** | CC BY, CC BY-SA (any version), YouTube Creative Commons (CC BY 3.0). The creator must be credited. | `Photo: {owner}, {license} ({license_url}), via {source}` |
| 🟡 **Possible fair use: needs review** | Copyrighted, may qualify for limited news use; a human must approve. **All social posts (Instagram, X, Facebook, Threads) are always 🟡**, shown as **link/embed + credit only**. | `Via {platform}: {owner or "see post"} ({permalink}). Embed only, do not download.` |

**❌ REJECT** (never in the final list; goes to the **Rejected** tab with a human-readable reason):
- Licenses: NC (NonCommercial: newsrooms are commercial), ND (NoDerivatives: video use crops/edits), "All rights reserved", unknown or missing license.
- Agency / stock / other channels: any domain or credit matching the blocklist in section 5.4.
- Watermark visible (agency/stock/channel logo).
- No clear owner (except social posts, which show the owner inside the embed; label 🟡 with "owner visible in post, editor must confirm").
- Dated before the incident date (taken or uploaded earlier) → reason: "Old image, predates the incident, likely reused or planted."
- Relevance below threshold (< 6/10).
- Suspected AI-generated or manipulated.
- Reverse-image check shows the image appeared earlier elsewhere or on an agency site.

---


## 3. Hard rules

1. **Never download, store or re-host social media media.** Instagram/X/Facebook items are shown as an official embed or a link card (caption snippet + permalink + time). Do **not** render Instagram `media_url` in the UI.
2. **Never assume fair use. Never label a risky visual 🟢.** When unsure, go one level stricter (🟢→🔵→🟡→❌).
3. **Rights labels are decided by deterministic Python code (`pipeline/rights.py`) from license metadata and source rules, NOT by the LLM.** The LLM may only: extract incident details, write queries, judge relevance, describe images, detect watermark/AI signs, match visuals to script lines.
4. Every decision (keep, label, reject) carries a one-line **reason** a newsroom editor understands.
5. Must work on **fresh scripts about today's incidents**, anywhere in India (do not hard-code Bengaluru), in English or any Indian language.
6. Never crash the UI. Every external call has an 8s timeout, try/except, and returns `[]` plus a logged warning on failure. Partial results are fine.
7. Show this disclaimer in the UI: *"Rights labels are indicative, not legal advice. A human editor reviews every visual before publishing."*
8. Secrets only in `.env`. Never print or log a key or token.
9. Instagram hashtag quota: **max 30 unique hashtags per 7 days.** Already used: `bengaluru` (hashtag ID `17841563905095300`). Cache hashtag IDs and results on disk; use at most **3 hashtags per run**; reuse cached IDs.
10. Rewrites, descriptions and credit lines are our own words. Never copy article text beyond a short caption snippet (≤ 15 words).

---


## 4. Stack and configuration

- **Python 3.11**, **Streamlit** (wide layout). `requirements.txt`: `streamlit>=1.40, anthropic, requests, python-dotenv, exa-py, pillow, pandas, python-dateutil, pytest`.
- **LLM:** Anthropic API only.
  - `MODEL_SMART = "claude-sonnet-5-5"` for extraction, script-line matching, final summaries.
  - `MODEL_FAST = "claude-haiku-5-5"` for per-image vision checks (relevance, description, watermark, AI-signs). Images are sent by URL: `{"type":"image","source":{"type":"url","url": <image_url>}}`.
  - Ask for **JSON only**, parse defensively (strip code fences, retry once on bad JSON), `temperature=0`.
- **Concurrency:** `concurrent.futures.ThreadPoolExecutor` for all searches and per-image checks (max 8 workers).
- **Cache:** `pipeline/cache.py`, a disk JSON cache in `.cache/` keyed by sha1(url + params). TTL 30 min for searches, forever for hashtag IDs. A `DEMO_SAFE` toggle in the sidebar replays the last successful run for the same script if live sources fail.
- **Time:** all "today" logic in **IST (Asia/Kolkata)**. `publishedAfter` = today 00:00 IST converted to UTC RFC3339.
- **User-Agent** on every HTTP call: `MagicRollAssetsAgent/0.1 (Mesa buildathon demo)` (Wikimedia and Openverse require one).

**`.env` keys:**
```
ANTHROPIC_API_KEY=
YOUTUBE_API_KEY=
EXA_API_KEY=
SERPAPI_KEY=
META_APP_ID=1157495643724838
META_APP_SECRET=
META_ACCESS_TOKEN=
META_IG_USER_ID=17841479687722903
META_GRAPH_VERSION=v27.0
GEMINI_API_KEY=            # optional, only for voice transcription in Phase 4
```

**Repo layout:**
```
magicroll-assets/
  app.py                      # Streamlit UI
  BUILD_SPEC.md  CLAUDE.md  README.md  .env.example  .gitignore (.env, .cache/)
  requirements.txt  smoke_test.py  exchange_token.py
  pipeline/
    __init__.py  config.py  cache.py  models.py
    extract.py                # script -> Incident (Claude)
    sources/
      commons.py  openverse.py  youtube.py  exa_search.py  instagram.py  serp_lens.py
    verify.py                 # date check, vision check, reverse image
    rights.py                 # deterministic labels + credit lines
    match.py                  # visual <-> script line matching
    score.py                  # trust score + coverage meter
    run.py                    # orchestrates the whole pipeline, returns RunResult + trace
    export.py                 # rights receipt CSV/JSON
  fixtures/  kr_market_fire.txt  today_1.txt  today_2.txt  regional_kannada.txt  trap_old_image.txt
  tests/  test_rights.py  test_dates.py
```

---


## 6A. Design language (output-driven)

**Principles**
1. **Verdict first.** Every card starts with its rights label pill. An editor decides in one glance.
2. **Proof one click away.** Owner, license, source link and evidence are on the card, never hidden.
3. **No silent drops.** Everything the agent saw is either in the final list or in Rejected with a reason.
4. **Time and coverage are the hero metrics.** The top strip always shows: Time · Incident count · Context count · Needs review · Rejected · Coverage (Full / Partial / None).
5. **Honest emptiness.** When nothing safe exists yet, say so and say what to do next. Never pad with weak visuals.

**Colour = meaning only.** Everything else stays neutral grey/white.
| Meaning | Colour | Streamlit hint |
|---|---|---|
| 🟢 Free to use | green | `:green-background[Free to use]` |
| 🔵 Free with credit | blue | `:blue-background[Free with credit]` |
| 🟡 Needs review | amber/orange | `:orange-background[Needs review]` |
| ❌ Rejected / Caught | red | `:red-background[Rejected]` |
| Coverage Partial | orange text | |

**Typography and copy:** system sans; sentence case everywhere; numbers big (metric tiles), labels small; times always as "today 09:12 IST" or "archival 2016"; button labels are verbs ("Find visuals", "Approve", "Export receipt", "Send to MagicRoll editor"); no exclamation marks; no "successfully".

**Layout (results screen wireframe)**
```
┌──────────────────────────────────────────────────────────────────────┐
│ MagicRoll · Internet assets agent         sources on: ● ● ● ● ●      │
├──────────────────────────────────────────────────────────────────────┤
│ [ script text area (any language) .................. ] [🎤] [Find visuals] │
├──────┬──────────┬─────────┬────────┬──────────┬──────────────────────┤
│ Time │ Incident │ Context │ Review │ Rejected │ Coverage             │
│ 52s  │    3     │    8    │   2    │    14    │ Partial              │
├──────┴──────────┴─────────┴────────┴──────────┴──────────────────────┤
│ Incident understood: Fire · KR Market, Bengaluru · today · Kannada   │
│ Objects: fire tenders, building · Missing: no safe incident photo yet│
├──────────────────────────────────────────────────────────────────────┤
│ [Storyboard] [Final list] [Needs review 2] [Rejected 14] [Receipt] [How it works] │
│ Incident visuals                                                     │
│ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐                      │
│ │🟢 Free to use│ │🔵 With credit│ │🟡 Needs review│                     │
│ │ [preview]   │ │ [yt embed]  │ │ [ig embed]  │                      │
│ │ title       │ │ title       │ │ title       │                      │
│ │ owner·time·line│ owner·time·line│ owner·time·line│                   │
│ │ reason·trust│ │ reason·trust│ │ reason·trust│                      │
│ │ `credit line`│ │ `credit line`│ │ `credit line`│                     │
│ └─────────────┘ └─────────────┘ └─────────────┘                      │
│ Context visuals  (same cards, "archival 2016" time tag)              │
│ Rejected: [Caught] old image reused, taken 2019 · evidence ↗         │
└──────────────────────────────────────────────────────────────────────┘
```
Card anatomy (top → bottom): label pill · preview/embed · one-line description · owner (link) · time tag · matched script line · label reason · trust score · copyable credit line · source link.

---


## 11. Handoff protocol (account switch / crash safety)

**Why:** if Claude Code credits run out, we open the same folder in another account and continue with zero loss.

**Rules**
1. The whole project stays inside `magicroll-assets/`. No files elsewhere.
2. `HANDOFF.md` is **rewritten** (not appended) after every meaningful step and at every phase end. `PROGRESS.log` is **appended** with one line per step: `YYYY-MM-DD HH:MM IST | phase | step | result | commit`.
3. Commit after every HANDOFF update: `git add -A && git commit -m "<phase>: <step>"` (`.env` and `.cache/` stay ignored).
4. Never put secret values in HANDOFF.md. List only which keys are present/missing.
5. **Resume instruction for any new session:** "Read HANDOFF.md, then BUILD_SPEC.md, then continue from 'Next step'. Do not redo completed items. Run `python smoke_test.py` first to confirm keys work in this environment."

**`HANDOFF.md` template (keep these headings exactly)**
```
# HANDOFF: MagicRoll Internet Assets Agent
Last updated: <YYYY-MM-DD HH:MM IST>  ·  Last commit: <short hash> "<message>"

## Current status
Phase: <0 | 1 | 2 | 3 | 3B | 4.n>  ·  State: <in progress | done, waiting for approval>
One-line summary of where we are.

## Done (cumulative)
- [x] Phase 0: setup + smoke test (✅ Anthropic, ✅ Commons, ...)
- [x] ...

## In progress
- What is half-built, which file, what works and what doesn't yet.

## Next step (exact)
1. <the very next action, specific enough to execute without context>
2. ...

## How to run
pip install -r requirements.txt · python smoke_test.py · streamlit run app.py · pytest -q · python eval/run_eval.py

## Environment
Keys present: ANTHROPIC ✅ YOUTUBE ✅ EXA ✅ SERPAPI ✅/❌ META ✅ GEMINI ✅/❌ (no values here)
Meta: App ID 1157495643724838 · IG user 17841479687722903 · Graph v27.0 · token type <short/long-lived> · expires <date>
Instagram hashtag quota used this week: <n>/30 → <list of hashtags>

## Key decisions and deviations from BUILD_SPEC
- <decision> (why)

## Known issues / risks
- <issue> → <workaround>

## Test status
pytest: <pass/fail counts> · fixtures: <name: pass/fail, time> · eval: <summary line if run>

## Files map
- app.py: UI
- pipeline/...: <one line each for files that exist>
```

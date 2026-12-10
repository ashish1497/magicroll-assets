# BUILD_SPEC.md — MagicRoll "Internet Assets" Agent
Mesa GTM Buildathon · Quest 1 · 10 Dec 2026 · Team build with Claude Code

> **How to use this file (Claude Code):** Read this whole file first. **If `HANDOFF.md` exists in this folder, read it FIRST and resume exactly from its "Next step"**; do not redo finished work. Otherwise save this file in the repo root as `BUILD_SPEC.md`, and copy sections 1–4 + 6A + 11 into `CLAUDE.md` so they apply to every step. Then build **one phase at a time** (section 8). At the end of every phase: run it, show the results, **update `HANDOFF.md` (section 11)**, commit to git, **STOP and wait for the user to say "approved"** before starting the next phase. Never skip ahead. Speed matters: simple, working code beats clever code.
>
> **Everything lives inside the single project folder `magicroll-assets/`**: code, `.env`, `.cache/`, fixtures, eval results, `HANDOFF.md`, `PROGRESS.log`. Nothing outside it. If credits run out, another Claude Code account can open this folder and continue from `HANDOFF.md`.

---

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

## 5. Pipeline design

### 5.1 Data models (`pipeline/models.py`, dataclasses)

```python
Incident: event_type, summary_en, language, location{place, area, city, state},
          incident_date (YYYY-MM-DD, IST; default today), time_of_day,
          people[], places[], objects[], script_lines[] (sentences, original language),
          queries_context[] (EN), queries_incident[] (EN + original language), hashtags[] (max 3, lowercase, no '#')

Candidate: id, kind (image|video|social_post|page), category (incident|context),
           source (commons|openverse|youtube|exa|instagram), platform,
           title, preview_url (None for social), landing_url, embed_html (social/youtube),
           owner, owner_url, license_raw, license_code, license_url,
           taken_at, posted_at, description, script_line_idx, relevance (0-10),
           flags[] (watermark, ai_suspected, predates_incident, seen_before, agency_domain, no_owner, nc, nd, low_relevance),
           label (green|blue|yellow|rejected), label_reason, credit_line, trust_score (0-100), reject_reason

RunResult: incident, final[] (green/blue/yellow), rejected[], coverage{}, trace[] (step, ms, count, note), started_at, duration_s
```

### 5.2 Extraction (`extract.py`, MODEL_SMART)
Input: the raw script (any language). Output: an `Incident` JSON. Rules for the prompt:
- Detect the language; produce `summary_en`; split the script into `script_lines` (keep the original text).
- `queries_context`: 4–6 short English queries for place/objects (e.g. "KR Market Bengaluru", "fire tender India", "Bengaluru traffic police"). No event words in context queries.
- `queries_incident`: 3–4 queries for the event itself, today (e.g. "KR Market fire", "ಕೆ.ಆರ್. ಮಾರುಕಟ್ಟೆ ಬೆಂಕಿ").
- `hashtags`: max 3, the most specific first (e.g. `krmarketfire`, `krmarket`, `bengalurufire`).
- If the date isn't stated, assume today (IST).

### 5.3 Sources (`pipeline/sources/*.py`). Each returns `list[Candidate]` and never raises.

**Context sources**
- **Wikimedia Commons** (no key): `https://commons.wikimedia.org/w/api.php?action=query&format=json&origin=*&generator=search&gsrsearch={q}&gsrnamespace=6&gsrlimit=10&prop=imageinfo&iiprop=url|extmetadata|timestamp&iiurlwidth=640`. Use `thumburl` as the preview, the file page as the landing URL, `extmetadata.LicenseShortName`, `LicenseUrl`, `Artist` (strip HTML), `DateTimeOriginal` → taken_at, `timestamp` → posted_at. Skip non-image files (svg icons, pdf).
- **Openverse** (no key): `https://api.openverse.org/v1/images/?q={q}&page_size=15`. Map `license` (+ `license_version`), `creator`, `creator_url`, `foreign_landing_url`, `thumbnail` or `url`, `source` (e.g. flickr), and `attribution` if present (use it to cross-check the credit line). Don't pre-filter licenses, so NC/ND show up in Rejected (that proves the filter works).

**Incident sources**
- **YouTube Data API v3**: `search.list` with `part=snippet&type=video&videoLicense=creativeCommon&publishedAfter={today_00_IST_utc}&order=date&regionCode=IN&maxResults=10&q={q}`. Then `videos.list part=status,snippet` to confirm `status.license == "creativeCommon"`. Preview = the high thumbnail; embed = an iframe. Owner = channel title + channel URL. If the channel name looks like a news channel or brand (TV9, NDTV, Aaj Tak, ABP, Zee, Republic, India Today, Times Now, News18, Suvarna, Public TV, Asianet, etc.), downgrade to 🟡 with the reason "news-channel upload, may contain third-party footage".
- **Exa** (`exa_py`): `search_and_contents(query, num_results=8, start_published_date=today_00_IST_iso, text={"max_characters": 600})`, run in two modes:
  1. **Official releases:** `include_domains=["pib.gov.in","gov.in","nic.in","ksp.gov.in","karnataka.gov.in"]`. If a result has an `image` (og:image) hosted on the same official domain → 🟢 candidate (kind=page/image). Otherwise a link-only 🟡 page card.
  2. **Social posts:** `include_domains=["x.com","twitter.com","instagram.com","facebook.com","threads.net"]` → `social_post` (🟡, link/embed only).
  3. (Phase 4) **Story verification:** news from today (no domain filter) → links only, used to confirm the incident is real and get the time. Never used as visuals.
- **Instagram Graph API** (already verified working): `GET https://graph.facebook.com/{v}/ig_hashtag_search?user_id={IG_USER_ID}&q={tag}` (cache the ID forever) → `GET /{hashtag_id}/recent_media?user_id={IG_USER_ID}&fields=id,media_type,permalink,timestamp,caption&limit=25` (last 24h only). Keep only posts whose caption mentions the place or event (quick keyword check, then the LLM relevance check on the caption text). Output `social_post` with `embed_html` = the standard Instagram blockquote embed of the permalink (rendered with `streamlit.components.v1.html` + `//www.instagram.com/embed.js`). Owner = "see post (Instagram)". **Never request or render `media_url`.**

### 5.4 Blocklist (`rights.py`)
Domains/credits to reject: `gettyimages, shutterstock, alamy, istockphoto, adobestock, dreamstime, depositphotos, 123rf, reuters, apnews, afp, ani, ptinews, pti, ndtv, timesofindia, indiatimes, hindustantimes, thehindu, indianexpress, news18, aajtak, indiatoday, republicworld, zeenews, abplive, tv9, deccanherald, newindianexpress, thequint, scroll, firstpost` + any credit text containing "©", "All rights reserved", "Getty", "Reuters", "PTI", "ANI", "AFP".

### 5.5 Verification (`verify.py`)
1. **Date check (deterministic):** if `taken_at` or `posted_at` < incident_date (IST) **and** the candidate is an *incident* visual → flag `predates_incident` → reject. Context visuals may be old (a market photo from 2016 is fine as context), but label them clearly "Context · archival photo (2016)".
2. **Vision check (MODEL_FAST, parallel, only on candidates with a preview image, max 24 per run):** given the incident summary + places/objects, return JSON `{relevance 0-10, category incident|context, description ≤ 15 words, watermark bool, watermark_text, ai_suspected bool, ai_reason, clarity 0-10}`.
3. **Reverse image "seen before?" (SerpAPI Google Lens, Phase 4, top 5 incident images only):** `https://serpapi.com/search.json?engine=google_lens&url={image_url}&api_key=...`. If `visual_matches` include a blocklisted domain or a page clearly older than today → flag `seen_before` → reject, with the matching page as evidence.

### 5.6 Rights engine (`rights.py`, pure functions, unit-tested)
`assign_label(c: Candidate, incident) -> (label, reason, credit_line)`. Order: hard rejects (flags, blocklist, NC/ND, ARR, no license, low relevance) → social → official gov → CC0/PD → CC BY/BY-SA/YouTube CC → else reject "unknown license". Normalise licenses: `cc0, pdm, publicdomain, by, by-sa, by-nc*, by-nd*, cc-by-3.0 (youtube)`. Write `tests/test_rights.py` with at least 10 cases (CC0→🟢, by-sa→🔵, by-nc→❌, Getty→❌, instagram→🟡, PIB→🟢, predates→❌, watermark→❌, news-channel YouTube→🟡, unknown→❌).

### 5.7 Matching + scoring
- `match.py` (MODEL_SMART, one call): given `script_lines` + compact candidate list (id, category, description), return the best `script_line_idx` per candidate, plus the single best visual per line for the **Storyboard**.
- `score.py`: `trust = 0.35*relevance_norm + 0.25*recency + 0.20*authenticity + 0.20*rights_confidence` → 0–100, each with a one-line explanation (recency 1.0 if today; authenticity drops with watermark/ai flags; rights_confidence: 🟢 1.0, 🔵 0.85, 🟡 0.4).
- **Coverage meter:** counts of incident 🟢/🔵/🟡, context 🟢/🔵, rejected; plus plain-English "what's missing", e.g. "No rights-safe incident photo yet. 2 social posts need review. Official releases usually appear within 1–3 hours. Re-check later."

---

## 6. UI (`app.py`)

**Header:** "MagicRoll · Internet Assets Agent". Subtitle: "Paste today's script → verified, rights-labelled visuals in about a minute."

**Sidebar:**
- Load fixture (dropdown of `fixtures/`)
- Source toggles (Commons, Openverse, YouTube, Exa official, Exa social, Instagram, Reverse image)
- `DEMO_SAFE` toggle
- Hashtag quota used (read from cache)
- The disclaimer

**Main:**
- Script text area, then **Find visuals** button. Show a live progress list of pipeline steps (st.status), each with time and count.
- After a run, a top strip:
  - ⏱ total time
  - Coverage meter (metric tiles)
  - "Incident understood" card: what / where / when / language / people / places / objects
- Tabs:
  1. **Storyboard** (Phase 4): each script line → best visual card → "Send to MagicRoll editor" button (mock: success toast + JSON payload in an expander).
  2. **Final list**, two sections: *Incident visuals* and *Context visuals*. Card grid (3 per row). Each card has: preview (or embed/link card for social), label pill (🟢/🔵/🟡) + reason, owner (linked), posted time ("today 09:12 IST" / "archival 2016"), description, matched script line, trust score with tooltip, a credit line in `st.code` (one-click copy), and a source link.
  3. **Needs review (🟡)**: approve/reject buttons per item (Phase 4), with the approver name stored in session.
  4. **Rejected**: a table with thumbnail (not for social), source, reason, evidence link. Planted/old images go at the top with a red "Caught: old image reused" badge.
  5. **Rights receipt** (Phase 4): a table of approved items, with download CSV + JSON.
  6. **How it works**: the pipeline trace (step, ms, count, note) + sources used + level reached.

Style: clean, newsroom-like, minimal custom CSS. No crashes on empty results: show friendly empty states that explain why.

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

## 7. Fixtures and tests
- `fixtures/kr_market_fire.txt`: the example script from section 1.
- `today_1.txt`, `today_2.txt`, `regional_kannada.txt`: **leave empty; teammates paste real scripts about today's incidents.**
- `trap_old_image.txt`: a script whose details match a well-known older event, to demo the date check; teammates fill it. Also support a hidden debug field "inject image URL" in an expander, to plant an old Commons image and show it get caught.
- `pytest` must pass before each phase is approved.

---

## 8. Phases. After EACH phase: run it, show results, update HANDOFF.md + PROGRESS.log (section 11), git commit, STOP, wait for "approved".
Also update `HANDOFF.md` after **every meaningful step inside a phase** (each new file or module working, each fix), not only at phase end, so a crash or account switch mid-phase loses almost nothing.

### Phase 0: Setup and smoke test (target 15 min)
1. Create the repo layout, requirements, `.env.example`, `.gitignore`, `CLAUDE.md` (sections 1–4 of this file), `config.py`, `cache.py`, `models.py`.
2. `exchange_token.py`: read `META_APP_ID`, `META_APP_SECRET`, `META_ACCESS_TOKEN`; call `GET https://graph.facebook.com/{v}/oauth/access_token?grant_type=fb_exchange_token&client_id=..&client_secret=..&fb_exchange_token=..`; overwrite `META_ACCESS_TOKEN` in `.env` with the long-lived token. **Print only** "✅ long-lived token saved, expires in N days". Run it once.
3. `smoke_test.py`: independent checks, each printing ✅/❌/⚠️ (skip if key missing) with a one-line result:
   - Anthropic (Haiku "reply OK")
   - Commons ("KR Market Bengaluru")
   - Openverse ("Bangalore market")
   - YouTube (CC + today, q="fire")
   - Exa (today, "fire India")
   - SerpAPI Lens (on a public Commons image URL)
   - Instagram (**reuse cached hashtag ID 17841563905095300 for "bengaluru"; do NOT search new hashtags**; recent_media fields id,media_type,permalink,timestamp)
4. Placeholder `app.py` that loads.
5. `git init` inside `magicroll-assets/`; create `HANDOFF.md` and `PROGRESS.log` from the templates in section 11.
6. Output: the ✅/❌ table + missing keys. Update HANDOFF.md. **STOP.**

### Phase 1: Level 1, Fetch (target 40 min)
- `extract.py` + Commons + Openverse + YouTube sources + `run.py` orchestration (parallel) + basic UI: Incident card + a list/grid with preview, source, owner, date, description (raw title for now).
- Test on `kr_market_fire.txt` and one real `today_*.txt`. Show counts per source and total time. **STOP.**

### Phase 2: Level 2, Filter (target 40 min)
- `rights.py` + `tests/test_rights.py`, Exa (official + social), Instagram source with embeds, incident vs context split, credit lines, vision check (relevance/description/watermark/AI), remove old/unrelated, the Final list UI with label pills + reasons + copyable credit lines, and the Rejected tab.
- Show: a label breakdown, 3 example cards, 3 example rejections. **STOP.**

### Phase 3: Level 3, Verify + power-ups (target 30 min)
- Date check with the "Caught: old image reused" badge + the inject-URL debug field.
- AI-suspected flag surfaced.
- Regional language end to end (test `regional_kannada.txt`; the UI shows the detected language + English summary).
- `match.py` script-line matching shown on every card.
- Coverage meter + "what's missing".
- `DEMO_SAFE` replay.
- Run all fixtures; report pass/fail and time per fixture. **STOP.** (This is the build we demo at the 4:15 PM checkpoint.)

### Phase 3B: Multilingual eval harness (target 20 min, section 10)
- Build `eval/` exactly as in section 10: test cases CSV, auto-translation of one real script into 8 languages, `run_eval.py`, `results.csv`, `summary.md`, and a **Metrics** tab in the app showing the scoreboard.
- Run it once on all cases (use the cache; skip Instagram for translated duplicates to save hashtag quota). Show the summary table. **STOP.**

### Phase 4: Standout features (cut from the bottom if time runs out)
1. **Storyboard** tab + "Send to MagicRoll editor" mock.
2. **Trust score** per visual with explanation.
3. **Needs-review approvals + Rights receipt** export (CSV/JSON: visual, label, license, proof link, credit, approver, timestamp).
4. **Reverse image "seen before?"** via SerpAPI on the top 5 incident images.
5. **Story verification** panel: today's news links confirming the incident (links only).
6. **Re-check (watch) button:** re-run and highlight NEW items since the last run.
7. **Voice input:** `st.audio_input` → transcribe (Gemini if `GEMINI_API_KEY` is set, else hide the feature) → fills the script box.
8. README with the 2-minute walkthrough + sources, tools, level-reached note (deliverable).
After each item: quick run, commit, then continue only if approved.

---

## 9. Definition of done (for the demo)
- A fresh script about today's incident → results in **≤ 90 s**, never a crash.
- Every final item has preview/embed, owner, time, description, label + reason, credit line.
- The Rejected tab shows NC/ND, agency/watermark, and an old-image catch, each with a reason.
- A Kannada/Hindi script works.
- The "How it works" tab explains the pipeline for the 2-minute walkthrough.

---

## 10. Multilingual test plan and metrics (`eval/`)

**Goal:** prove the agent works across Indian languages and messy input, with numbers we can show judges (Real Proof).

### 10.1 Test set: `eval/test_cases.csv`
Columns: `case_id, language, type, script_file, gold_event_type, gold_city, gold_area, gold_date, expect_trap(bool), notes`

| Group | Cases |
|---|---|
| **A. Same incident in 9 languages** (cross-language consistency) | Take `fixtures/today_1.txt` (English, real incident from today). `eval/translate.py` uses MODEL_SMART to translate it into **Hindi, Kannada, Tamil, Telugu, Marathi, Bengali, Malayalam, and Hinglish (romanised code-mix)**. Save as `eval/scripts/A_<lang>.txt`. Gold fields are the same for all 9. |
| **B. Different real incidents** | `today_1`, `today_2`, `regional_kannada`, `kr_market_fire` (English example). |
| **C. Traps and edge cases** | `trap_old_image` (planted old photo via inject-URL), a script with **no location**, a **very short** one-line script, an **old event** written as if today (e.g. a famous fire from 2019), a **non-news** text (recipe), and an **empty** input. |

### 10.2 Metrics computed per case (`eval/run_eval.py` → `eval/results.csv`)
| # | Metric | How it's computed | Target |
|---|---|---|---|
| 1 | **Language detected correctly** | extracted `language` vs `language` column | 100% |
| 2 | **Extraction accuracy** | 1 point each: event_type, city, area/place, date match gold (case-insensitive, contains) → 0–4 | ≥ 3.5 avg |
| 3 | **Query yield** | % of generated queries returning ≥ 1 candidate | ≥ 70% |
| 4 | **Final visuals** | count incident / context / review | ≥ 1 incident-or-review and ≥ 4 context for real incidents |
| 5 | **Coverage status** | Full / Partial / None | not None on real incidents |
| 6 | **False-green rate** (critical) | items labelled 🟢 whose license is not CC0/PD/official gov, re-checked by an independent rule pass | **0%** |
| 7 | **Rejection reason coverage** | % rejected items with a non-empty reason | 100% |
| 8 | **Trap catch rate** | trap cases where the planted/old image lands in Rejected with `predates_incident` or `seen_before` | 100% |
| 9 | **Script-line coverage** | % script lines with ≥ 1 matched visual | ≥ 60% |
| 10 | **Cross-language consistency** (group A only) | Jaccard overlap of final-visual landing URLs vs the English baseline, plus whether the same city/area was extracted | ≥ 0.5 Jaccard, 100% same place |
| 11 | **Edge-case grace** | group C: no crash, a friendly message, no fake visuals (non-news/empty → 0 final items) | 100% |
| 12 | **Latency** | wall time per run; report p50 / p95 | p50 ≤ 60s, p95 ≤ 90s |
| 13 | **Cost per run** | sum of Anthropic input/output tokens from API usage × current price (store tokens; compute ₹/$ in summary) | report only |
| 14 | **Crash rate** | runs that raised an uncaught error | 0 |

Optional **human spot-check** column: for 3 cases a teammate marks the top 5 final visuals relevant yes/no → **Precision@5** (target ≥ 80%).

### 10.3 Outputs
- `eval/results.csv`: one row per case with all metrics.
- `eval/summary.md`: a scoreboard table (per-language rows + totals) plus 3 one-line takeaways (best language, weakest language, any red-flag metric).
- **Metrics tab in the app:** the scoreboard table + a bar chart of extraction accuracy and final visuals per language + latency p50/p95. This is what we show judges as Real Proof.

### 10.4 Rules for eval runs
- Use the disk cache. Translated duplicates (group A) **must not call Instagram** (hashtag quota); reuse group-A English hashtags results.
- Run cases in parallel (max 3 at a time) to save time.
- Never stop the whole eval on one failure: log it, mark the case, continue.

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

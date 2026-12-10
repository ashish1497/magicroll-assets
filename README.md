# MagicRoll · Internet Assets Agent

Paste a script about an incident that happened **today**, in English or an Indian language. In about 10–25 seconds the agent returns the visuals it would use for the video. Each one comes with a rights label, the reason for that label, and a ready-to-copy credit line. Everything it refused is listed with a reason.

> Rights labels are indicative, not legal advice. A human editor reviews every visual before publishing.

Built for the Mesa GTM Buildathon (Quest 1, 10 Dec 2026).

---

## What it does

When breaking news hits, a newsroom often has no visuals of its own yet, while photos and clips are already appearing online. Grabbing them directly risks copyright strikes and takedowns. This agent:

1. **Understands the script.** Claude Sonnet extracts what happened, where, when, the people, places and objects. It also detects the language and writes search queries, including one in the script's own language.
2. **Searches live, in parallel:**
   - **Context sources:** Wikimedia Commons and Openverse (the place, people and objects).
   - **Incident sources:** YouTube Creative Commons videos uploaded today, official government pages via Exa, social posts via Exa, and Instagram hashtags.
3. **Filters noise.** It keeps the top 8 per source by keyword overlap and removes duplicates.
4. **Verifies.**
   - **Date check (rules):** an incident photo dated before today is rejected as an "old image reused".
   - **Vision check (Claude Haiku), up to 16 images:** relevance, a short description, watermark, signs of AI generation, and incident vs context.
5. **Labels rights with deterministic Python rules, never with the LLM:**

| Label | When |
|---|---|
| 🟢 **Free to use** | CC0, Public Domain Mark, or an official government release with the image hosted on the official domain |
| 🔵 **Free with credit** | CC BY, CC BY-SA, YouTube Creative Commons, GODL-India, or a social post whose owner gave permission |
| 🟡 **Needs review** | Social posts (embed or link only), news-channel uploads, borderline relevance (5–6/10) |
| ❌ **Rejected** | NC, ND, all rights reserved, unknown license, agency/stock/news domains, watermark, suspected AI image, predates the incident, relevance below 5/10, editor rejected, or owner declined |

6. **Builds the edit.** It matches each visual to the script line it supports. The Storyboard uses only cleared visuals. A rights receipt is exportable as CSV or JSON.

## Two-minute walkthrough

1. **Paste the script** (0:00). Pick `kr_market_fire.txt` from the sidebar, or paste today's story, then click **Find visuals**. The progress list shows each step with its time and count.
2. **Incident understood** (0:20). The card shows the event, place, date and language. For a Kannada script it also shows the English summary. The strip on top shows Time · 🟢 · 🔵 · 🟡 · ❌ · Coverage, plus a "Missing:" line saying what is not available yet and what to do.
3. **Final list** (0:35). Incident and context visuals, each with a label pill, a reason, the owner, a time tag ("today 09:12 IST" / "archival 2016"), the script line it supports, and a copyable credit line.
4. **Rejected** (0:55). Every visual the agent evaluated and refused, with the reason: NC/ND licenses, watermarks, unrelated images. For the planted-image demo, open "Debug: inject image URL", click **Use the trap image** (a real 2016 Bengaluru fire photo) and run `trap_old_image.txt`. It lands at the top with **Caught: old image reused**, dated 2016-02-01.
5. **Needs review** (1:15). For a social post, click **Request permission**. The agent drafts a polite message in the script's language and in English, with the exact credit line. The editor sends it themselves; the app sends nothing. When the creator says yes, record **Permission granted** with the creator's name and proof. The post turns 🔵 with `Courtesy: @handle on Instagram, used with permission (link)`. Borderline images get **Approve** / **Reject**.
6. **Storyboard and receipt** (1:35). Each script line gets the best cleared visual, an estimated duration, and alternates. Gaps show a suggested fill (text card, map of the place, or anchor shot). **Send to MagicRoll editor** is a mock: it shows the JSON payload. The **Rights receipt** tab exports every cleared visual with its license or permission, proof link, approver and timestamp.
7. **Metrics** (1:45). Eval headline: 5 languages · 0 false greens · trap caught · p50/p95 latency, with a per-case scoreboard.
8. **How it works** (1:55). The pipeline trace with milliseconds per step, the queries used, and the rights rules.

## Sources and tools

| Purpose | Tool |
|---|---|
| Script understanding, script-line matching, permission-request translation | Anthropic Claude Sonnet 5.5 (`claude-sonnet-5-5`) |
| Per-image vision check | Claude Haiku 5.5 (`claude-haiku-5-5`) |
| Context images | Wikimedia Commons API, Openverse API (no key) |
| Incident videos | YouTube Data API v3 (Creative Commons, published today IST) |
| Official releases and social posts | Exa search (gov.in / nic.in / pib.gov.in; x.com, instagram.com …) |
| Instagram | Instagram Graph API hashtag search (embed or link only, never downloads media) |
| Reverse image (planned) | SerpAPI Google Lens |
| UI | Streamlit |

Instagram quota is protected: at most 2 new hashtags per run, and only cached hashtags once 22 of the weekly 30 are used. Hashtag IDs, searches (30 min), vision verdicts and extractions are cached on disk in `.cache/`.

## Level reached

**L3 Verify, plus power-ups:**
- L1 Fetch: script → key details → live search → visual list with preview, source, date, description.
- L2 Filter: incident vs context, rights labels with reasons, credit lines, old and unrelated visuals removed.
- L3 Verify: Rejected tab with reasons, AI-generated image flag, regional-language scripts (Kannada tested end to end).
- Power-ups:
  - Indian regional languages, with a search query in the script's own language.
  - Every visual matched to a script line.
  - A planted old image caught and explained.
  - UGC permission flow and rights receipt.
  - Storyboard with a mock hand-off to the editor.

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env          # fill in the keys
python exchange_token.py      # once: Meta short-lived → long-lived token
python smoke_test.py          # ✅/❌ per service
streamlit run app.py
pytest -q
python eval/run_eval.py     # lite eval → eval/results.csv, eval/summary.md, Metrics tab
```

Keys: `ANTHROPIC_API_KEY`, `YOUTUBE_API_KEY`, `EXA_API_KEY`, `SERPAPI_KEY`, `META_APP_ID`, `META_APP_SECRET`, `META_ACCESS_TOKEN`, `META_IG_USER_ID`, `META_GRAPH_VERSION` (`GEMINI_API_KEY` is optional). Secrets live only in `.env`, which is git-ignored.

## Known limits

- **Same-day, rights-safe incident photos are rare.** On a fresh story the agent usually finds context visuals plus social posts that need permission. It says so in the "Missing" line rather than filling the list with weak visuals.
- **Context yield is low for small places.** For example, KR Market has 1–2 cleared context photos.
- **Exa social search** rarely returns posts from the same day, so Instagram is the main live social source.
- **Vision relevance can vary between runs.** Verdicts are cached per image and incident, so the same image always gets the same answer, and borderline scores (5–6) go to review instead of flipping.
- **Google Lens can't fetch Wikimedia-hosted images**, so reverse-image checks will skip Commons images.
- **The Instagram caption filter is keyword-based** (place and event words), not checked by the LLM.
- **Labels are rule-based and conservative.** Ambiguous licenses are rejected, and a risky item is never labelled 🟢. A human editor makes the final call.

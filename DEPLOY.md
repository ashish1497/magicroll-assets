# Deploy to Streamlit Community Cloud

The app runs on Streamlit Community Cloud from a **private** GitHub repo. Keys go into the app's
Secrets box, never into the repo.

## 0. Before pushing (already done, re-check if you changed things)

- `.env`, `.cache/`, `.streamlit/secrets.toml` and token/key files are in `.gitignore`.
- Leak scan: `python scripts/scan_secrets.py`. It searches every tracked file and the full git history for the
  values in your local `.env` and for common key patterns. It prints key names and counts only.
- `requirements.txt` is pinned; Python 3.12 (`runtime.txt`, `.python-version`).

## 1. Push to a private GitHub repo

With the GitHub CLI (`gh auth login` once):

```bash
gh repo create magicroll-assets --private --source . --remote origin --push
```

Without the CLI: create an **empty private** repo named `magicroll-assets` on github.com (no README), then:

```bash
git remote add origin https://github.com/<your-username>/magicroll-assets.git
git branch -M main
git push -u origin main --tags
```

## 2. Create the app

1. Go to https://share.streamlit.io and sign in with GitHub. Allow access to private repos when asked.
2. **Create app** → *Deploy a public app from GitHub* → pick the `magicroll-assets` repo, branch `main`,
   main file `app.py`.
3. **Advanced settings** → Python version **3.12**.
4. Paste the secrets (next step) before clicking **Deploy**.

## 3. Secrets (TOML)

In *Advanced settings → Secrets* (or later: app menu → Settings → Secrets), paste one line per key in
TOML format, `NAME = "value"`, with your own values:

| Secret name | Needed for |
|---|---|
| `ANTHROPIC_API_KEY` | Claude (optional while the Gemini fallback is used) |
| `GEMINI_API_KEY` | Gemini fallback and voice input |
| `LLM_PROVIDER` | `auto` (default), `anthropic` or `gemini` |
| `YOUTUBE_API_KEY` | YouTube Creative Commons search, target channels script |
| `EXA_API_KEY` | Official releases, social links, story verification |
| `SERPAPI_KEY` | Reverse image "seen before?" (Google Lens) |
| `META_APP_ID` | Instagram Graph API |
| `META_APP_SECRET` | Instagram Graph API |
| `META_ACCESS_TOKEN` | Instagram Graph API (long-lived, expires about 2027-02-08) |
| `META_IG_USER_ID` | Instagram Graph API |
| `META_GRAPH_VERSION` | e.g. `v21.0` |

`pipeline/config.py` reads `st.secrets` first and falls back to `.env`, so the same code runs locally and in
the cloud.

## 4. After deploy

- Open the app URL and run the `kr_market_fire.txt` fixture. The trace in *How it works* should show every
  step and "Model: …".
- DEMO_SAFE works on a fresh deploy: if a live run returns nothing, the app replays the sanitized run from
  `demo_cache/` (kr_market_fire, today_1, regional_kannada, trap). Refresh it with
  `python scripts/export_demo_cache.py` (fails if any secret is found), then commit.
- The cloud disk is not persistent: the `.cache/` (searches, vision verdicts, hashtag registry) starts empty
  after each restart, so the first run is slower and Instagram may use up to 2 new hashtags of the weekly 30.
- Keep the app **private** (app settings → Sharing → only specific people) if the keys must not be used by others.
- To switch back to Claude after adding a new key: set `LLM_PROVIDER = "anthropic"` and reboot the app.

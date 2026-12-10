# Eval summary (2026-12-10 16:28 IST, Model: Gemini (fallback))

**5 languages · 0 false greens · trap caught · edge cases OK · p50 23 s · p95 29 s**

## Must-pass

- ✅ false-green rate = 0
- ✅ rejection reasons 100%
- ✅ trap caught
- ✅ edge cases: no crash, 0 fake visuals
- ✅ same place extracted in every language
- ✅ p95 latency under 45 s (spec budget)

## Extraction accuracy by language (city, area, event, date)

- English: 100%
- Hindi: 100%
- Kannada: 100%
- Tamil: 100%
- Hinglish: 100%

## Cases

| Case | Time s | Place | Cleared | ❌ | False 🟢 | Reasons | Note |
|---|---|---|---|---|---|---|---|
| today_1 · English | 26.0 | Chalthan, Surat | 0 | 11 | 0 | 100% |  |
| today_1 · Hindi | 22.8 | Chalthan, Surat | 0 | 12 | 0 | 100% |  |
| today_1 · Kannada | 29.4 | Chalthan, Surat | 0 | 11 | 0 | 100% |  |
| today_1 · Tamil | 21.1 | Chalthan, Surat | 0 | 12 | 0 | 100% |  |
| today_1 · Hinglish | 19.0 | Chalthan, Surat | 0 | 12 | 0 | 100% |  |
| kr_market_fire · English | 3.6 | KR Market, Bengaluru | 1 | 17 | 0 | 100% |  |
| trap (planted 2016 image) | 23.3 | Jeevan Bhima Nagar, Bengaluru | 0 | 16 | 0 | 100% | Old image, predates the incident, likely reused or planted. Dated 2016 |
| edge: empty script | 0.0 | - | 0 | 0 | 0 | 100% | Paste a script to begin. |
| edge: non-news (recipe) | 0.0 | - | 0 | 0 | 0 | 100% | This doesn't look like a news incident. |

Instagram ran cached-only (no new hashtag searches). Translations were made once with the current LLM provider and saved in eval/cases/.

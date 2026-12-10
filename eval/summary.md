# Eval summary (2026-12-10 17:51 IST, Model: Gemini (fallback))

**5 languages · 0 false greens · trap caught · edge cases OK · p50 10 s · p95 18 s**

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
| today_1 · English | 16.1 | Chalthan, Surat | 0 | 16 | 0 | 100% |  |
| today_1 · Hindi | 18.2 | Chalthan, Surat | 0 | 13 | 0 | 100% |  |
| today_1 · Kannada | 6.9 | Chalthan, Surat | 0 | 16 | 0 | 100% |  |
| today_1 · Tamil | 13.7 | Chalthan, Surat | 0 | 15 | 0 | 100% |  |
| today_1 · Hinglish | 9.6 | Chalthan, Surat | 0 | 13 | 0 | 100% |  |
| kr_market_fire · English | 2.4 | KR Market, Bengaluru | 2 | 18 | 0 | 100% |  |
| trap (planted 2016 image) | 1.9 | Jeevan Bhima Nagar, Bengaluru | 0 | 20 | 0 | 100% | Caught: old image reused. Earliest evidence: 2016-02-01 (Commons DateT |
| edge: empty script | 0.0 | - | 0 | 0 | 0 | 100% | Paste a script to begin. |
| edge: non-news (recipe) | 0.0 | - | 0 | 0 | 0 | 100% | This doesn't look like a news incident. |

Instagram ran cached-only (no new hashtag searches). Translations were made once with the current LLM provider and saved in eval/cases/.

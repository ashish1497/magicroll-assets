"""Phase 0 smoke test: one independent check per external service.
Prints ✅ / ❌ / ⚠️ (skipped) with a one-line result. Never prints keys."""
import sys
import time

import requests

from pipeline import cache
from pipeline.config import (GRAPH_VERSION, HTTP_TIMEOUT, IG_USER_ID, KNOWN_HASHTAG_IDS,
                             MODEL_FAST, env, has, headers, key_status, today_start_utc_rfc3339,
                             today_start_ist)

SKIP = "skip"


def _err(e: Exception) -> str:
    # Never echo request URLs (they can contain keys).
    return f"{type(e).__name__}: {str(e).split('?')[0][:100]}"


def check_anthropic():
    if not has("ANTHROPIC_API_KEY"):
        return SKIP, "ANTHROPIC_API_KEY missing"
    import anthropic
    client = anthropic.Anthropic(api_key=env("ANTHROPIC_API_KEY"), timeout=HTTP_TIMEOUT * 2)
    msg = client.messages.create(model=MODEL_FAST, max_tokens=10,
                                 messages=[{"role": "user", "content": "reply OK"}])
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
    return "OK" in text.upper(), f"{MODEL_FAST} replied {text!r}"


def check_gemini():
    if not has("GEMINI_API_KEY"):
        return SKIP, "GEMINI_API_KEY missing"
    from pipeline import llm
    models = llm.gemini_models()
    llm.STATE.update(provider="gemini", fallback=False)  # force Gemini just for this check
    data, meta = llm.call_json(llm.MODEL_FAST, 'Return ONLY JSON {"ok": true}.', "health check",
                               max_tokens=50, timeout_s=20, retries=0)
    llm.reset()
    ok = isinstance(data, dict) and data.get("ok") is True
    return ok, (f"fast={models['fast']} smart={models['smart']}, JSON mode OK" if ok else meta["error"] or "bad reply")


def check_commons():
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=headers(), timeout=HTTP_TIMEOUT, params={
        "action": "query", "format": "json", "origin": "*", "generator": "search",
        "gsrsearch": "KR Market Bengaluru", "gsrnamespace": 6, "gsrlimit": 10,
        "prop": "imageinfo", "iiprop": "url|extmetadata|timestamp", "iiurlwidth": 640})
    r.raise_for_status()
    pages = (r.json().get("query") or {}).get("pages") or {}
    lic = {((p.get("imageinfo") or [{}])[0].get("extmetadata") or {}).get("LicenseShortName", {}).get("value", "?")
           for p in pages.values()}
    return len(pages) > 0, f"{len(pages)} files, licenses: {', '.join(sorted(lic))[:80]}"


def check_openverse():
    r = requests.get("https://api.openverse.org/v1/images/", headers=headers(), timeout=HTTP_TIMEOUT,
                     params={"q": "Bangalore market", "page_size": 15})
    r.raise_for_status()
    res = r.json().get("results") or []
    lic = {x.get("license", "?") for x in res}
    return len(res) > 0, f"{len(res)} images, licenses: {', '.join(sorted(lic))}"


def check_youtube():
    if not has("YOUTUBE_API_KEY"):
        return SKIP, "YOUTUBE_API_KEY missing"
    r = requests.get("https://www.googleapis.com/youtube/v3/search", headers=headers(), timeout=HTTP_TIMEOUT, params={
        "part": "snippet", "type": "video", "videoLicense": "creativeCommon",
        "publishedAfter": today_start_utc_rfc3339(), "order": "date", "regionCode": "IN",
        "maxResults": 10, "q": "fire", "key": env("YOUTUBE_API_KEY")})
    if r.status_code != 200:
        msg = ((r.json().get("error") or {}).get("message", "") if r.content else "")
        return False, f"HTTP {r.status_code} {msg[:90]}"
    items = r.json().get("items") or []
    # API works even if 0 CC videos uploaded today; that's a data condition, not a failure.
    return True, f"API OK, {len(items)} CC videos since today 00:00 IST"


def check_exa():
    if not has("EXA_API_KEY"):
        return SKIP, "EXA_API_KEY missing"
    from exa_py import Exa
    exa = Exa(env("EXA_API_KEY"))
    res = exa.search_and_contents("fire India", num_results=5,
                                  start_published_date=today_start_ist().isoformat(),
                                  text={"max_characters": 200})
    n = len(res.results or [])
    return True, f"API OK, {n} results published today"


def check_serp_lens():
    if not has("SERPAPI_KEY"):
        return SKIP, "SERPAPI_KEY missing"
    img = "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"  # Lens cannot fetch upload.wikimedia.org URLs
    r = requests.get("https://serpapi.com/search.json", timeout=HTTP_TIMEOUT * 3,
                     params={"engine": "google_lens", "url": img, "api_key": env("SERPAPI_KEY")})
    data = r.json()
    if data.get("error"):
        return False, data["error"][:100]
    n = len(data.get("visual_matches") or [])
    return n > 0, f"{n} visual matches"


def check_instagram():
    if not (has("META_ACCESS_TOKEN") and IG_USER_ID):
        return SKIP, "META_ACCESS_TOKEN or META_IG_USER_ID missing"
    tag = "bengaluru"
    hid = KNOWN_HASHTAG_IDS[tag]  # cached, verified ID; do NOT call ig_hashtag_search
    cache.save_hashtag(tag, hid)
    r = requests.get(f"https://graph.facebook.com/{GRAPH_VERSION}/{hid}/recent_media", headers=headers(),
                     timeout=HTTP_TIMEOUT, params={"user_id": IG_USER_ID, "fields": "id,media_type,permalink,timestamp",
                                                   "limit": 25, "access_token": env("META_ACCESS_TOKEN")})
    data = r.json()
    if data.get("error"):
        return False, f"{data['error'].get('message', '')[:100]}"
    posts = data.get("data") or []
    latest = posts[0].get("timestamp", "?") if posts else "-"
    return len(posts) > 0, f"#{tag}: {len(posts)} recent posts, latest {latest}"


CHECKS = [("Anthropic", check_anthropic), ("Gemini", check_gemini), ("Commons", check_commons), ("Openverse", check_openverse),
          ("YouTube", check_youtube), ("Exa", check_exa), ("SerpAPI Lens", check_serp_lens),
          ("Instagram", check_instagram)]


def main() -> int:
    print("MagicRoll smoke test\n")
    results = {}
    for name, fn in CHECKS:
        t = time.time()
        try:
            ok, note = fn()
        except Exception as e:
            ok, note = False, _err(e)
        ms = int((time.time() - t) * 1000)
        icon = "⚠️" if ok == SKIP else ("✅" if ok else "❌")
        results[name] = icon
        print(f"{icon} {name:<13} {ms:>6} ms  {note}")
    ks = key_status()
    missing = [k for k, v in ks.items() if not v]
    print("\nKeys missing:", ", ".join(missing) if missing else "none")
    print("Instagram hashtags used this week:", ", ".join(cache.hashtag_quota_used()) or "none")
    return 0 if all(v != "❌" for v in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())

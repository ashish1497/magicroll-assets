"""GTM: find Indian regional news channels that posted Shorts in the last 7 days and score ICP fit.

Outputs (drafts only, nothing is ever sent):
  gtm/target_channels.csv   channel, language, state_region, subscribers, shorts_7d, uploads_7d,
                            avg_uploads_per_day, channel_url, icp_fit_score, why_target
  gtm/outreach_drafts.csv   one short personalised opener per top-10 channel

Quota plan (YouTube Data API v3, 10,000 units/day):
  6 x search.list (100 each) = 600 · channels.list (1 per 50 ids) · playlistItems.list (1 per channel)
  · videos.list (1 per 50 videos). Responses cached 6 h in .cache/ so re-runs cost ~0.

Run:  python scripts/target_channels.py
"""
import csv
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.config import env, has  # noqa: E402
from pipeline.net import get_json  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"
CACHE_TTL = 6 * 3600
OUT_DIR = ROOT / "gtm"
TOP_N = 20
SHORTS_MAX_S = 180
MAX_PAGES = 4  # up to 200 uploads per channel (1 unit per page)  # YouTube Shorts can be up to 3 minutes

LANG_QUERIES = {  # language: (native-language "news" query, relevanceLanguage, default state/region)
    "Kannada": ("ಕನ್ನಡ ಸುದ್ದಿ", "kn", "Karnataka"),
    "Tamil": ("தமிழ் செய்திகள்", "ta", "Tamil Nadu"),
    "Telugu": ("తెలుగు వార్తలు", "te", "Andhra Pradesh / Telangana"),
    "Hindi": ("हिंदी समाचार", "hi", "Hindi belt (UP, Bihar, MP, Rajasthan…)"),
    "Marathi": ("मराठी बातम्या", "mr", "Maharashtra"),
    "Bengali": ("বাংলা খবর", "bn", "West Bengal"),
}
EXTRA_QUERIES = [("Hindi", "यूपी बिहार न्यूज़", "hi")]  # regional Hindi Shorts (UP / Bihar news)
CITY_REGION = {"hyderabad": "Telangana", "telangana": "Telangana", "andhra": "Andhra Pradesh",
               "vijayawada": "Andhra Pradesh", "visakhapatnam": "Andhra Pradesh", "vizag": "Andhra Pradesh",
               "mysuru": "Karnataka", "mysore": "Karnataka", "mangaluru": "Karnataka", "hubli": "Karnataka",
               "chennai": "Tamil Nadu", "madurai": "Tamil Nadu", "coimbatore": "Tamil Nadu",
               "pune": "Maharashtra", "mumbai": "Maharashtra", "nagpur": "Maharashtra",
               "kolkata": "West Bengal", "bihar": "Bihar", "patna": "Bihar", "lucknow": "Uttar Pradesh",
               "uttar pradesh": "Uttar Pradesh", "rajasthan": "Rajasthan",
               "jaipur": "Rajasthan", "madhya pradesh": "Madhya Pradesh", "bhopal": "Madhya Pradesh",
               "jharkhand": "Jharkhand", "haryana": "Haryana", "chhattisgarh": "Chhattisgarh",
               "uttarakhand": "Uttarakhand",
               "उत्तर प्रदेश": "Uttar Pradesh", "यूपी": "Uttar Pradesh", "लखनऊ": "Uttar Pradesh",
               "कानपुर": "Uttar Pradesh", "वाराणसी": "Uttar Pradesh", "गोरखपुर": "Uttar Pradesh",
               "प्रयागराज": "Uttar Pradesh", "बिहार": "Bihar", "पटना": "Bihar", "राजस्थान": "Rajasthan",
               "जयपुर": "Rajasthan", "मध्य प्रदेश": "Madhya Pradesh", "एमपी": "Madhya Pradesh",
               "भोपाल": "Madhya Pradesh", "इंदौर": "Madhya Pradesh", "झारखंड": "Jharkhand", "रांची": "Jharkhand",
               "छत्तीसगढ़": "Chhattisgarh", "रायपुर": "Chhattisgarh", "हरियाणा": "Haryana",
               "उत्तराखंड": "Uttarakhand", "देहरादून": "Uttarakhand", "हिमाचल": "Himachal Pradesh",
               "himachal": "Himachal Pradesh", "up news": "Uttar Pradesh", "mp news": "Madhya Pradesh",
               "varanasi": "Uttar Pradesh", "kanpur": "Uttar Pradesh", "gorakhpur": "Uttar Pradesh",
               "indore": "Madhya Pradesh", "ranchi": "Jharkhand", "raipur": "Chhattisgarh"}
HINDI_DEFAULT = "Hindi belt (UP, Bihar, MP, Rajasthan…)"
FOREIGN_HINTS = ["bangladesh", "dhaka", "sri lanka", "srilanka", "lanka", "jaffna", "colombo", "nepal", "pakistan"]

# Big national networks: agency feeds, not our ICP. ABP / Zee excluded in all forms (user rule);
# TV9 and News18 only their national channels (regional arms like TV9 Kannada stay eligible).
EXCLUDE_ANY = ["ndtv", "aaj tak", "aajtak", "india today", "indiatoday", "abp", "zee", "republic",
               "india tv"]  # India TV: national Hindi network, same class as the user's list
POLITICAL = ["bjp", "congress", "inc ", "aimim", "aap", "tmc", "dmk", "aiadmk", "tdp", "ysrcp", "brs",
             "shiv sena", "samajwadi", "rjd", "jdu", "bsp"]  # party channels are not newsrooms
EXCLUDE_NATIONAL = ["tv9 bharatvarsh", "tv9 hindi", "news18 india", "cnn-news18", "cnn news18", "news18 hindi"]
# Government broadcaster (Doordarshan / DD / Akashvani), Times Network group, weather-only channels
EXCLUDE_GROUPS = ["doordarshan", "dd news", "akashvani", "all india radio", "prasar bharati",
                  "times now", "times network", "mirror now", "et now", "zoom tv",
                  "weather", "வானிலை", "मौसम", "వాతావరణ", "ಹವಾಮಾನ", "আবহাওয়া", "हवामान"]
EXCLUDE_PREFIX = re.compile(r"^\s*dd[\s\-_]", re.I)  # "DD Tamil News", "DD-Bangla", …

NEWS_WORDS = ["news", "samachar", "khabar", "khabre", "vartha", "suddi", "seithi", "batmya", "barta",
              "ಸುದ್ದಿ", "செய்தி", "వార్త", "समाचार", "ख़बर", "खबर", "बातम्या", "বাংলা খবর", "খবর",
              "সংবাদ", "न्यूज़", "न्यूज", "ನ್ಯೂಸ್", "நியூஸ்", "న్యూస్", "ন্যুজ", "নিউজ"]

# Not our ICP (breaking incidents): entertainment / tech / sports "news" channels
OFF_TOPIC = ["movie", "cinema", "film", "filmy", "tech", "gadget", "gaming", "comedy", "cricket", "sports",
             "bollywood", "tollywood", "kollywood", "sandalwood", "serial", "gossip", "astrology", "devotional"]

QUOTA = {"units": 0}


def excluded(name: str) -> str:
    n = (name or "").lower()
    for b in EXCLUDE_ANY + EXCLUDE_NATIONAL + EXCLUDE_GROUPS + POLITICAL:
        # word-boundary match for Latin terms ("ADD News" must not hit "dd news"); plain substring otherwise
        pat = rf"(?<![a-z]){re.escape(b.strip())}(?![a-z])" if b.isascii() else re.escape(b)
        if re.search(pat, n):
            return b.strip()
    if EXCLUDE_PREFIX.match(name or ""):
        return "dd (Doordarshan)"
    return ""


def news_strength(title: str, desc: str = ""):
    """'title' | 'desc' | False"""
    if not is_news(title, desc):
        return False
    return "title" if any(w in (title or "").lower() for w in NEWS_WORDS) else "desc"


def is_news(title: str, desc: str = "") -> bool:
    """General/breaking news channel. A news word in the title wins unless the title is clearly off-topic;
    a news word only in the description counts if nothing in title/description is off-topic."""
    ti, de = (title or "").lower(), (desc or "").lower()
    title_news = any(w in ti for w in NEWS_WORDS)
    off_title = any(w in ti for w in OFF_TOPIC)
    off_any = off_title or any(w in de for w in OFF_TOPIC)
    if title_news:
        return not off_title
    return any(w in de for w in NEWS_WORDS) and not off_any


def region_for(language: str, title: str, desc: str = "") -> str:
    t = f" {title} {desc} ".lower()
    for k, v in CITY_REGION.items():
        if k in t:
            return v
    return LANG_QUERIES.get(language, ("", "", ""))[2]


def icp_score(language: str, news, shorts_7d: int, subscribers, regional: bool = False) -> tuple[int, list]:
    """0–100 = regional language (25) + news (25) + daily Shorts (25) + mid-size subs (25).
    news: True/"title" = news in the channel name (25), "desc" = only in the description (18), False = 5.
    size: 50k–1M sweet spot 25 · 10k–50k or 1M–2M 18 · 2k–10k or 2M–10M 10 · else 0 · hidden 5."""
    why = []
    if language in ("Kannada", "Tamil", "Telugu", "Marathi", "Bengali"):
        lang = 25
        why.append(f"{language}-language")
    elif language == "Hindi":
        lang = 25 if regional else 15  # regional Hindi (names a state/city) vs generic national Hindi
        why.append("regional Hindi" if regional else "national Hindi")
    else:
        lang = 0
    nw = {True: 25, "title": 25, "desc": 18}.get(news, 5)
    if news:
        why.append("news channel")
    daily = min(25, round(25 * shorts_7d / 7))
    if shorts_7d >= 7:
        why.append(f"{shorts_7d} Shorts in 7 days (daily)")
    elif shorts_7d:
        why.append(f"{shorts_7d} Shorts in 7 days")
    if subscribers is None:
        size = 5
    elif 50_000 <= subscribers <= 1_000_000:
        size = 25
        why.append(f"mid-size sweet spot ({human(subscribers)} subs)")
    elif 10_000 <= subscribers <= 2_000_000:
        size = 18
        why.append(f"mid-size ({human(subscribers)} subs)")
    elif 2_000 <= subscribers < 10_000 or 2_000_000 < subscribers <= 10_000_000:
        size = 10
    else:
        size = 0
    return lang + nw + daily + size, why


def human(n) -> str:
    if n is None:
        return "hidden"
    return f"{n / 1e6:.1f}M" if n >= 1e6 else (f"{n / 1e3:.0f}k" if n >= 1e3 else str(n))


def yt(path: str, params: dict, cost: int) -> dict:
    """Cached YouTube call; quota counted only on a cache miss."""
    from pipeline import cache
    key = cache.make_key(f"{API}/{path}", params)
    if cache.get(key, ttl_s=CACHE_TTL) is None:
        QUOTA["units"] += cost
    data = get_json(f"{API}/{path}", {**params, "key": env("YOUTUBE_API_KEY")}, cache_params=params,
                    ttl_s=CACHE_TTL, timeout=15)
    return data or {}


def parse_iso_duration(d: str) -> int:
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    dd, h, mi, s = (int(x or 0) for x in m.groups())
    return dd * 86400 + h * 3600 + mi * 60 + s


def main() -> int:
    if not has("YOUTUBE_API_KEY"):
        print("❌ YOUTUBE_API_KEY missing")
        return 1
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=7)
    since_s = since.strftime("%Y-%m-%dT%H:%M:%SZ")
    # pin the 7-day window to the date so the cache is reused within a day
    since_key = since.strftime("%Y-%m-%dT00:00:00Z")

    # 1. one search per language: Shorts-length news videos from the last 7 days
    found = {}  # channelId -> {language, hits, titles[]}
    queries = [(l, q, rel) for l, (q, rel, _) in LANG_QUERIES.items()] + EXTRA_QUERIES
    for lang, q, rel in queries:
        data = yt("search", {"part": "snippet", "type": "video", "videoDuration": "short", "q": q,
                             "publishedAfter": since_key, "regionCode": "IN", "relevanceLanguage": rel,
                             "maxResults": 50, "order": "date"}, 100)
        for it in data.get("items") or []:
            sn = it.get("snippet") or {}
            cid = sn.get("channelId")
            if not cid:
                continue
            f = found.setdefault(cid, {"language": lang, "hits": 0, "titles": []})
            f["hits"] += 1
            f["titles"].append(sn.get("title", ""))
    print(f"search: {len(found)} channels from {len(queries)} queries")

    # 2. channel details in batches of 50
    ids = list(found)
    chans = {}
    for i in range(0, len(ids), 50):
        data = yt("channels", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])}, 1)
        for c in data.get("items") or []:
            chans[c["id"]] = c

    rows, skipped = [], []
    for cid, c in chans.items():
        sn, stt = c.get("snippet") or {}, c.get("statistics") or {}
        name = sn.get("title", "")
        ex = excluded(name)
        if ex:
            skipped.append(f"{name} ({ex})")
            continue
        subs = None if stt.get("hiddenSubscriberCount") else int(stt.get("subscriberCount") or 0)
        f = found[cid]
        country = (sn.get("country") or "").upper()
        blob = f"{name} {sn.get('description', '')}".lower()
        # trust the channel's own country when set; only fall back to description hints when it is blank
        if (country and country != "IN") or (not country and any(h in blob for h in FOREIGN_HINTS)):
            skipped.append(f"{name} (outside India: {country or 'description'})")
            continue
        news = news_strength(name, sn.get("description", ""))
        region = region_for(f["language"], name, sn.get("description", ""))
        rows.append({"cid": cid, "channel": name, "language": f["language"], "state_region": region,
                     "regional": f["language"] != "Hindi" or region != HINDI_DEFAULT,
                     "subscribers": subs, "news": news,
                     "uploads_pl": ((c.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads"),
                     "titles": f["titles"]})

    # 3. pre-rank without upload data, then fetch uploads only for the best ~40 (quota: 1–2 units each)
    for r in rows:
        r["pre"], _ = icp_score(r["language"], r["news"], 7, r["subscribers"], r["regional"])
    rows.sort(key=lambda r: r["pre"], reverse=True)
    rows = rows[:40]
    for r in rows:
        r["uploads_7d"], r["shorts_7d"], r["recent_topic"] = 0, 0, (r["titles"][0] if r["titles"] else "")
        if not r["uploads_pl"]:
            continue
        recent, token = [], None
        for _ in range(MAX_PAGES):  # newest first; stop at the first page that reaches past 7 days
            params = {"part": "contentDetails,snippet", "playlistId": r["uploads_pl"], "maxResults": 50}
            if token:
                params["pageToken"] = token
            pl = yt("playlistItems", params, 1)
            items = pl.get("items") or []
            page_recent = [it for it in items
                           if ((it.get("contentDetails") or {}).get("videoPublishedAt") or "") >= since_s]
            recent += page_recent
            token = pl.get("nextPageToken")
            if len(page_recent) < len(items) or not token:
                break
        r["uploads_7d"] = len(recent)
        r["capped"] = bool(token) and len(recent) >= 50 * MAX_PAGES
        if recent:
            r["recent_topic"] = (recent[0].get("snippet") or {}).get("title", r["recent_topic"])
            for i in range(0, len(recent), 50):
                vids = ",".join(it["contentDetails"]["videoId"] for it in recent[i:i + 50])
                vd = yt("videos", {"part": "contentDetails", "id": vids}, 1)
                r["shorts_7d"] += sum(1 for v in vd.get("items") or []
                                      if parse_iso_duration((v.get("contentDetails") or {}).get("duration")) <= SHORTS_MAX_S)

    # 4. score + write
    for r in rows:
        r["icp_fit_score"], why = icp_score(r["language"], r["news"], r["shorts_7d"], r["subscribers"], r["regional"])
        r["why_target"] = "; ".join(why) or "weak fit"
        r["avg_uploads_per_day"] = round(r["uploads_7d"] / 7, 1)
        r["channel_url"] = f"https://www.youtube.com/channel/{r['cid']}"
    rows = [r for r in rows if r["shorts_7d"] > 0]
    rows.sort(key=lambda r: (r["icp_fit_score"], r["shorts_7d"]), reverse=True)
    rows = rows[:TOP_N]

    OUT_DIR.mkdir(exist_ok=True)
    cols = ["channel", "language", "state_region", "subscribers", "shorts_7d", "uploads_7d",
            "avg_uploads_per_day", "channel_url", "icp_fit_score", "why_target"]
    with (OUT_DIR / "target_channels.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            cap = "+" if r.get("capped") else ""  # hit the 200-upload page limit: true count is higher
            w.writerow({**r, "subscribers": r["subscribers"] if r["subscribers"] is not None else "hidden",
                        "uploads_7d": f"{r['uploads_7d']}{cap}", "avg_uploads_per_day": f"{r['avg_uploads_per_day']}{cap}"})

    with (OUT_DIR / "outreach_drafts.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["channel", "language", "channel_url", "recent_topic", "opener", "status"])
        w.writeheader()
        for r in rows[:10]:
            topic = re.sub(r"\s+", " ", r["recent_topic"]).strip()
            topic = " ".join(topic.split()[:10]).strip(" |-–—:")
            opener = (f"Hi {r['channel']} team, saw your Shorts on \"{topic}\". We built a tool that turns a "
                      f"breaking-news script into rights-checked visuals in about 20 seconds, with credit lines "
                      f"ready to paste, and it works on {r['language']} scripts. Could I show you a 2-minute demo "
                      f"on one of your stories this week?")
            w.writerow({"channel": r["channel"], "language": r["language"], "channel_url": r["channel_url"],
                        "recent_topic": topic, "opener": opener, "status": "draft, not sent"})

    print(f"excluded (national networks / outside India): {len(skipped)}" + (f" ({', '.join(skipped[:8])})" if skipped else ""))
    print(f"wrote {len(rows)} channels → gtm/target_channels.csv · top 10 openers → gtm/outreach_drafts.csv\n")
    print(f"{'#':>2} {'score':>5}  {'channel':<34} {'lang':<8} {'subs':>7} {'shorts7d':>8} {'/day':>5}")
    for i, r in enumerate(rows[:10], 1):
        print(f"{i:>2} {r['icp_fit_score']:>5}  {r['channel'][:34]:<34} {r['language']:<8} "
              f"{human(r['subscribers']):>7} {r['shorts_7d']:>8} {str(r['avg_uploads_per_day']) + ('+' if r.get('capped') else ''):>5}")
    print(f"\nYouTube quota units used this run: {QUOTA['units']} (cached calls cost 0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

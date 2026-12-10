"""Central config: env keys, models, time helpers. Never print key values."""
import os
from datetime import datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
# MAGICROLL_ENV_FILE lets a git worktree use the main checkout's .env without copying keys around
ENV_PATH = Path(os.getenv("MAGICROLL_ENV_FILE") or (ROOT / ".env"))
CACHE_DIR = ROOT / ".cache"
FIXTURES_DIR = ROOT / "fixtures"

load_dotenv(ENV_PATH, override=True)

MODEL_SMART = "claude-sonnet-5-5"
MODEL_FAST = "claude-haiku-5-5"

USER_AGENT = "MagicRollAssetsAgent/0.1 (Mesa buildathon demo)"
HTTP_TIMEOUT = 8
MAX_WORKERS = 8
SEARCH_TTL_S = 30 * 60

IST = ZoneInfo("Asia/Kolkata")

KEY_NAMES = [
    "ANTHROPIC_API_KEY", "YOUTUBE_API_KEY", "EXA_API_KEY", "SERPAPI_KEY",
    "META_APP_ID", "META_APP_SECRET", "META_ACCESS_TOKEN", "META_IG_USER_ID",
    "META_GRAPH_VERSION", "GEMINI_API_KEY",
]


def _secret(name: str) -> str:
    """Streamlit Community Cloud: keys live in st.secrets. Locally there is no secrets file -> ''."""
    try:
        import streamlit as st
        v = st.secrets.get(name)
        return str(v) if v is not None else ""
    except Exception:  # no secrets.toml, or streamlit not running
        return ""


def env(name: str, default: str = "") -> str:
    """st.secrets when present, else .env / environment. Values are never logged."""
    return (_secret(name) or os.getenv(name) or default).strip()


def has(name: str) -> bool:
    return bool(env(name))


def key_status() -> dict:
    """Which keys are present. Booleans only, never values."""
    return {k: has(k) for k in KEY_NAMES}


GRAPH_VERSION = env("META_GRAPH_VERSION", "v27.0")
IG_USER_ID = env("META_IG_USER_ID")

# Already-verified hashtag IDs (quota: 30 unique per 7 days). Reuse, never re-search.
KNOWN_HASHTAG_IDS = {"bengaluru": "17841563905095300"}


def now_ist() -> datetime:
    return datetime.now(IST)


def today_ist() -> str:
    return now_ist().date().isoformat()


def today_start_ist() -> datetime:
    return datetime.combine(now_ist().date(), time(0, 0), tzinfo=IST)


def today_start_utc_rfc3339() -> str:
    return today_start_ist().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def headers() -> dict:
    return {"User-Agent": USER_AGENT}

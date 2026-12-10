"""demo_cache/: sanitized, committed copies of the DEMO_SAFE runs, used as the replay source when .cache/ has none
(e.g. a fresh Streamlit Cloud container).

Stored as JSON (not pickle: loading a pickle can execute code, and JSON can be scanned for secrets).
Export strips every access_token / key / signature-style URL parameter, drops social-CDN URLs and editor
permission records, and refuses to write if any secret value from .env is still present.
"""
import dataclasses
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .config import ROOT
from .models import Candidate, Incident, RunResult

DEMO_DIR = ROOT / "demo_cache"
SENSITIVE_PARAM = re.compile(
    r"^(access_token|token|auth|key|api_key|apikey|client_secret|secret|password|sig|signature|hmac|oh|oe|"
    r"_nc_[a-z_]+|x-amz-[a-z-]+|expires|policy|key-pair-id|se|sp|sv|sr|st|skoid|sktid|ccb|efg|stp|edm|"
    r"ig_cache_key|cb)$", re.I)
SOCIAL_CDN = ("cdninstagram.com", "fbcdn.net", "fbsbx.com", "twimg.com")
URL_RE = re.compile(r"https?://[^\s\"'<>)]+")


def script_key(script: str) -> str:
    return hashlib.sha1(script.strip().encode("utf-8")).hexdigest()


def clean_url(url: str) -> str:
    try:
        u = urlsplit(url)
    except ValueError:
        return ""
    if any(h in (u.hostname or "") for h in SOCIAL_CDN):
        return ""  # signed, expiring social media URLs: never keep
    q = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if not SENSITIVE_PARAM.match(k)]
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))


def clean_text(s: str) -> str:
    return URL_RE.sub(lambda m: clean_url(m.group(0)), s)


def sanitize(obj):
    if isinstance(obj, str):
        return clean_text(obj) if "http" in obj else obj
    if isinstance(obj, list):
        return [sanitize(x) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitize(v) for k, v in obj.items() if not SENSITIVE_PARAM.match(str(k))}
    return obj


def to_dict(result: RunResult) -> dict:
    d = dataclasses.asdict(result)
    for c in d["final"] + d["rejected"]:
        c["permission"] = {}  # editor names / proof links stay local
    return sanitize(d)


def from_dict(d: dict) -> RunResult:
    fields = {f.name for f in dataclasses.fields(Candidate)}
    cand = lambda x: Candidate(**{k: v for k, v in x.items() if k in fields})  # noqa: E731
    return RunResult(incident=Incident.from_dict(d["incident"]), final=[cand(x) for x in d.get("final", [])],
                     rejected=[cand(x) for x in d.get("rejected", [])], coverage=d.get("coverage", {}),
                     trace=d.get("trace", []), started_at=d.get("started_at", ""),
                     duration_s=d.get("duration_s", 0.0), story_check=d.get("story_check", {}))


def export(script: str, result: RunResult, name: str) -> Path:
    """Write demo_cache/<sha1>.json; raises if any secret value survives sanitizing."""
    import sys
    sys.path.insert(0, str(ROOT))
    from scripts.scan_secrets import find_secrets
    text = json.dumps(to_dict(result), ensure_ascii=False, indent=1)
    hits = find_secrets(text)
    if hits:
        raise RuntimeError(f"secret found in demo run '{name}': {', '.join(hits)}; not written")
    DEMO_DIR.mkdir(exist_ok=True)
    path = DEMO_DIR / f"{script_key(script)}.json"
    path.write_text(text, encoding="utf-8")
    return path


def load(script: str):
    p = DEMO_DIR / f"{script_key(script)}.json"
    if not p.exists():
        return None
    try:
        return from_dict(json.loads(p.read_text(encoding="utf-8")))
    except Exception:
        return None

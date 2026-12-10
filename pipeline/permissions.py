"""UGC permission flow for social posts (🟡). Nothing is ever sent automatically:
we only DRAFT a message for the editor to copy, then record the editor's decision.

Store: .cache/permissions/records.json  {landing_url: {status, editor, credit_name, at, ...}}
Log:   .cache/permissions/log.jsonl     one JSON line per event (drafted / granted / declined)."""
import json
import logging
import threading

from .config import CACHE_DIR, MODEL_SMART, now_ist
from .llm import call_json

log = logging.getLogger(__name__)
_DIR = CACHE_DIR / "permissions"
_RECORDS = _DIR / "records.json"
_LOG = _DIR / "log.jsonl"
_lock = threading.Lock()

DEFAULT_NEWSROOM = "Our newsroom"


def _load() -> dict:
    try:
        return json.loads(_RECORDS.read_text(encoding="utf-8")) if _RECORDS.exists() else {}
    except Exception:
        return {}


def _save(recs: dict) -> None:
    _DIR.mkdir(parents=True, exist_ok=True)
    _RECORDS.write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")


def log_event(event: str, url: str, **kw) -> None:
    _DIR.mkdir(parents=True, exist_ok=True)
    row = {"at": now_ist().isoformat(timespec="seconds"), "event": event, "post": url, **kw}
    with _lock, _LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_log(limit: int = 200) -> list:
    if not _LOG.exists():
        return []
    lines = _LOG.read_text(encoding="utf-8").splitlines()[-limit:]
    out = []
    for l in lines:
        try:
            out.append(json.loads(l))
        except Exception:
            pass
    return out


def record(url: str) -> dict:
    return _load().get(url, {})


def platform_name(c) -> str:
    p = (c.platform or "social").lower()
    return {"x": "X", "instagram": "Instagram", "facebook": "Facebook", "threads": "Threads"}.get(p, p.title())


def permission_credit(c, credit_name: str) -> str:
    who = (credit_name or "").strip() or "the creator"
    return f"Courtesy: {who} on {platform_name(c)}, used with permission ({c.landing_url})"


def _template_en(c, inc, credit: str, newsroom: str = DEFAULT_NEWSROOM) -> str:
    story = (inc.summary_en or "today's incident").strip().rstrip(".")
    who = (newsroom or DEFAULT_NEWSROOM).strip()
    return (f"Hello! I'm writing from the video desk at {who}. We're preparing a short news video on this story: "
            f"{story}. We'd like to include your post ({c.landing_url}) with this credit: \"{credit}\". "
            f"We will not change its meaning. Could you reply \"yes\" if we may use it? Thank you.")


def draft_request(c, inc, credit_name: str = "", newsroom: str = DEFAULT_NEWSROOM) -> dict:
    """Returns {"english", "local", "language", "credit", "newsroom"}. Never raises.
    The regional version is ALWAYS a translation of the English text built in this same call,
    so it can never drift from the current English wording."""
    credit = permission_credit(c, credit_name or "your account name")
    lang = inc.language or "English"
    en = _template_en(c, inc, credit, newsroom)
    out = {"english": en, "local": "", "language": lang, "credit": credit, "newsroom": newsroom}
    if lang.lower() != "english":
        system = ("Translate this short, polite permission request into natural " + lang +
                  ". Keep the URL, the newsroom name, the credit line in quotes and the word \"yes\" exactly "
                  "as they are (the reply word may also be given in " + lang + " in brackets). "
                  "Return ONLY JSON: {\"text\": \"...\"}")
        data, meta = call_json(MODEL_SMART, system, en, max_tokens=1200, timeout_s=25, retries=1)
        if isinstance(data, dict) and data.get("text"):
            out["local"] = str(data["text"]).strip()
        else:
            log.warning("permission translation failed: %s", meta.get("error"))
    log_event("drafted", c.landing_url, language=lang, credit=credit, newsroom=newsroom)
    return out


def _store(c, rec: dict, event: str) -> dict:
    with _lock:
        recs = _load()
        recs[c.landing_url] = rec
        _save(recs)
    log_event(event, c.landing_url, **{k: v for k, v in rec.items() if k not in ("status", "at")})
    return rec


def _rec(status: str, c, editor: str, **kw) -> dict:
    return {"status": status, "editor": (editor or "").strip(), "at": now_ist().isoformat(timespec="minutes"),
            "platform": platform_name(c), **{k: (v or "").strip() for k, v in kw.items()}}


def grant(c, editor: str, credit_name: str, proof: str = "") -> dict:
    """Social post: owner said yes. proof = link to the creator's reply or a short note."""
    return _store(c, _rec("granted", c, editor, credit_name=credit_name, proof=proof), "granted")


def decline(c, editor: str, note: str = "") -> dict:
    return _store(c, _rec("declined", c, editor, note=note), "declined")


def approve(c, editor: str, note: str = "") -> dict:
    """Non-social 🟡 item: editor approves use (confirms relevance / accepts limited news use)."""
    return _store(c, _rec("approved", c, editor, note=note), "approved")


def reject(c, editor: str, note: str = "") -> dict:
    return _store(c, _rec("rejected", c, editor, note=note), "rejected")


def attach(c) -> None:
    """Copy the stored editor decision (if any) onto the candidate."""
    c.permission = record(c.landing_url) if c.landing_url else {}

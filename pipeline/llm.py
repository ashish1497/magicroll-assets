"""One interface for every LLM call (extract, vision, match, translate, permission drafts).

Providers: Anthropic (Claude) and Google Gemini, chosen by LLM_PROVIDER in .env:
  auto (default)  try Anthropic; on 401/403/credit errors switch to Gemini for the rest of the
                  process (no retry loop per call), logged once
  anthropic       Claude only
  gemini          Gemini only
Callers pass Anthropic-style content (str, or blocks of {"type":"text"} / {"type":"image", base64 source});
for Gemini the blocks are translated to parts. JSON-only calls, defensive parsing, timeout + retry,
usage tracking. Never logs keys (Gemini key goes in a request header, never in a URL).
"""
import json
import logging
import re
import threading
import time
from typing import Any, Optional

import anthropic
import requests

from .config import MODEL_FAST, MODEL_SMART, env

log = logging.getLogger(__name__)

_client = None
_lock = threading.Lock()
USAGE = {"input_tokens": 0, "output_tokens": 0, "calls": 0}

GEMINI_API = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_DEFAULT = {"fast": "gemini-flash-latest", "smart": "gemini-flash-latest"}
STATE = {"provider": None, "fallback": False, "reason": "", "gemini_models": None, "no_thinking_cfg": set()}


# ---------------------------------------------------------------- provider selection
def mode() -> str:
    m = env("LLM_PROVIDER", "auto").lower()
    return m if m in ("auto", "anthropic", "gemini") else "auto"


def active_provider() -> str:
    """'anthropic' | 'gemini' (decided once; auto may later switch to gemini)."""
    with _lock:
        if STATE["provider"] is None:
            m = mode()
            if m == "gemini" or (m == "auto" and not env("ANTHROPIC_API_KEY") and env("GEMINI_API_KEY")):
                STATE["provider"] = "gemini"
                STATE["fallback"] = m == "auto"
                STATE["reason"] = "" if m == "gemini" else "no Anthropic key"
            else:
                STATE["provider"] = "anthropic"
        return STATE["provider"]


def model_note() -> str:
    """Short label for the trace and sidebar."""
    p = active_provider()
    if p == "anthropic":
        if mode() == "auto" and env("GEMINI_API_KEY") and not USAGE.get("calls"):
            return "Model: Claude · Gemini fallback ready"  # not yet decided: no call has been made
        return "Model: Claude"
    return "Model: Gemini (fallback)" if STATE["fallback"] else "Model: Gemini"


def resolve_model(model: str) -> str:
    """The model actually used for a caller's MODEL_SMART / MODEL_FAST under the active provider."""
    if active_provider() == "anthropic":
        return model
    return gemini_models()["smart" if model == MODEL_SMART else "fast"]


def _is_auth_error(e: Exception) -> bool:
    if isinstance(e, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return True
    status = getattr(e, "status_code", None)
    msg = str(e).lower()
    return status in (401, 403) or "credit balance" in msg or "invalid x-api-key" in msg


def _switch_to_gemini(reason: str) -> bool:
    """auto mode only, and only if a Gemini key exists. Logged once."""
    if mode() != "auto" or not env("GEMINI_API_KEY"):
        return False
    with _lock:
        if STATE["provider"] != "gemini":
            STATE.update(provider="gemini", fallback=True, reason=reason)
            log.warning("LLM provider: Anthropic unavailable (%s) -> Gemini for the rest of this session", reason)
    return True


def reset() -> None:
    """Tests only."""
    global _client
    _client = None
    STATE.update(provider=None, fallback=False, reason="", gemini_models=None, no_thinking_cfg=set())


# ---------------------------------------------------------------- shared helpers
def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        # max_retries=0: we control retries ourselves so timeouts stay predictable.
        _client = anthropic.Anthropic(api_key=env("ANTHROPIC_API_KEY"), max_retries=0)
    return _client


def parse_json(text: str) -> Any:
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", t, flags=re.S)
        if m:
            return json.loads(m.group(1))
        raise


def _count(meta: dict, tin: int, tout: int) -> None:
    meta["input_tokens"] += tin
    meta["output_tokens"] += tout
    with _lock:
        USAGE["input_tokens"] += tin
        USAGE["output_tokens"] += tout
        USAGE["calls"] += 1


# ---------------------------------------------------------------- Anthropic
def _anthropic_once(model, system, msgs, max_tokens, timeout_s, meta) -> str:
    resp = client().messages.create(model=model, max_tokens=max_tokens, system=system,
                                    messages=msgs, timeout=timeout_s)
    u = getattr(resp, "usage", None)
    if u:
        _count(meta, u.input_tokens or 0, u.output_tokens or 0)
    return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")


# ---------------------------------------------------------------- Gemini
def _version(name: str) -> float:
    m = re.match(r"gemini-(\d+(?:\.\d+)?)-", name)
    return float(m.group(1)) if m else 0.0


def pick_gemini_models(names: list) -> dict:
    """Latest stable gemini-X.Y-flash for vision/matching; for extraction the latest stable Pro if it is at
    least as new as that Flash, else the same Flash. Stable = no suffix (no -preview / -lite / -image …)."""
    names = [n.split("/")[-1] for n in names]
    flash = sorted([n for n in names if re.fullmatch(r"gemini-\d+(?:\.\d+)?-flash", n)], key=_version)
    pro = sorted([n for n in names if re.fullmatch(r"gemini-\d+(?:\.\d+)?-pro", n)], key=_version)
    fast = flash[-1] if flash else GEMINI_DEFAULT["fast"]
    smart = pro[-1] if pro and _version(pro[-1]) >= _version(fast) else fast
    return {"fast": fast, "smart": smart}


def gemini_models() -> dict:
    if STATE["gemini_models"] is None:
        try:
            r = requests.get(f"{GEMINI_API}/models", headers={"x-goog-api-key": env("GEMINI_API_KEY")},
                             params={"pageSize": 200}, timeout=10)
            r.raise_for_status()
            names = [m["name"] for m in r.json().get("models", [])
                     if "generateContent" in m.get("supportedGenerationMethods", [])]
            STATE["gemini_models"] = pick_gemini_models(names)
        except Exception as e:
            log.warning("Gemini model list failed (%s); using aliases", type(e).__name__)
            STATE["gemini_models"] = dict(GEMINI_DEFAULT)
    return STATE["gemini_models"]


def to_gemini_parts(content) -> list:
    """Anthropic-style content -> Gemini parts. Only inline image bytes are sent (already fetched in
    memory by the caller); URL-only images are dropped, Gemini never fetches anything itself."""
    if isinstance(content, str):
        return [{"text": content}]
    parts = []
    for b in content or []:
        if b.get("type") == "text":
            parts.append({"text": b.get("text", "")})
        elif b.get("type") == "image" and (b.get("source") or {}).get("type") == "base64":
            s = b["source"]
            parts.append({"inline_data": {"mime_type": s.get("media_type", "image/jpeg"), "data": s["data"]}})
    return parts


def _gemini_once(model, system, contents, max_tokens, timeout_s, meta) -> str:
    gen = {"responseMimeType": "application/json",
           # thinking models spend output tokens on reasoning: leave generous headroom
           "maxOutputTokens": max(4096, max_tokens * 4)}
    if model not in STATE["no_thinking_cfg"]:
        gen["thinkingConfig"] = {"thinkingLevel": "low"}  # ~2x faster on extract/match; same JSON schema
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gen}
    hdrs = {"x-goog-api-key": env("GEMINI_API_KEY"), "Content-Type": "application/json"}
    r = requests.post(f"{GEMINI_API}/models/{model}:generateContent", json=body, timeout=timeout_s, headers=hdrs)
    if r.status_code == 400 and "thinking" in (r.text or "").lower() and "thinkingConfig" in gen:
        STATE["no_thinking_cfg"].add(model)  # model does not take a thinking level: drop it for good
        gen.pop("thinkingConfig")
        r = requests.post(f"{GEMINI_API}/models/{model}:generateContent", json=body, timeout=timeout_s, headers=hdrs)
    if r.status_code >= 400:
        raise RuntimeError(f"Gemini HTTP {r.status_code}: {r.text[:120]}")
    j = r.json()
    u = j.get("usageMetadata") or {}
    _count(meta, u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0))
    cands = j.get("candidates") or []
    parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


# ---------------------------------------------------------------- public API
def call_json(model: str, system: str, content, max_tokens: int = 1500,
              timeout_s: float = 30, retries: int = 1) -> tuple[Optional[Any], dict]:
    """model: MODEL_SMART or MODEL_FAST (mapped per provider).
    Returns (parsed_json or None, meta{provider, model, ms, attempts, error, input_tokens, output_tokens})."""
    meta = {"provider": "", "model": model, "ms": 0, "attempts": 0, "error": "",
            "input_tokens": 0, "output_tokens": 0}
    t0 = time.time()
    provider = active_provider()
    if provider == "gemini" and not env("GEMINI_API_KEY"):
        meta.update(provider="gemini", error="GEMINI_API_KEY missing")
        return None, meta
    a_msgs = [{"role": "user", "content": content}]
    g_contents = [{"role": "user", "parts": to_gemini_parts(content)}]
    attempt = 0
    while attempt <= retries:
        meta["attempts"] = attempt + 1
        meta["provider"] = provider
        meta["model"] = resolve_model(model)
        try:
            if provider == "anthropic":
                text = _anthropic_once(meta["model"], system, a_msgs, max_tokens, timeout_s, meta)
            else:
                text = _gemini_once(meta["model"], system, g_contents, max_tokens, timeout_s, meta)
            try:
                data = parse_json(text)
                meta["ms"] = int((time.time() - t0) * 1000)
                meta["error"] = ""
                return data, meta
            except Exception:
                meta["error"] = "bad JSON"
                nudge = "That was not valid JSON. Reply with the JSON object only."
                a_msgs = a_msgs[:1] + [{"role": "assistant", "content": text[:4000] or "{}"},
                                       {"role": "user", "content": nudge}]
                g_contents = g_contents[:1] + [{"role": "model", "parts": [{"text": text[:4000] or "{}"}]},
                                               {"role": "user", "parts": [{"text": nudge}]}]
        except anthropic.APITimeoutError:
            meta["error"] = f"timeout after {timeout_s:.0f}s"
        except requests.Timeout:
            meta["error"] = f"timeout after {timeout_s:.0f}s"
        except Exception as e:
            meta["error"] = f"{type(e).__name__}: {str(e)[:120]}"
            if provider == "anthropic" and _is_auth_error(e) and _switch_to_gemini(meta["error"][:60]):
                provider = "gemini"  # redo this same call on Gemini; does not use up a retry
                continue
        log.warning("LLM %s attempt %d failed: %s", meta["model"], attempt + 1, meta["error"])
        attempt += 1
    meta["ms"] = int((time.time() - t0) * 1000)
    return None, meta

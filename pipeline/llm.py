"""Thin Anthropic wrapper: JSON-only calls, defensive parsing, timeout + retry, usage tracking.
Never logs keys."""
import json
import logging
import re
import threading
import time
from typing import Any, Optional

import anthropic

from .config import env

log = logging.getLogger(__name__)

_client = None
_lock = threading.Lock()
USAGE = {"input_tokens": 0, "output_tokens": 0, "calls": 0}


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


def call_json(model: str, system: str, content, max_tokens: int = 1500,
              timeout_s: float = 30, retries: int = 1) -> tuple[Optional[Any], dict]:
    """Returns (parsed_json or None, meta{model, ms, attempts, error, input_tokens, output_tokens})."""
    meta = {"model": model, "ms": 0, "attempts": 0, "error": "", "input_tokens": 0, "output_tokens": 0}
    msgs = [{"role": "user", "content": content}]
    t0 = time.time()
    for attempt in range(retries + 1):
        meta["attempts"] = attempt + 1
        try:
            resp = client().messages.create(model=model, max_tokens=max_tokens, system=system,
                                            messages=msgs, timeout=timeout_s)
            u = getattr(resp, "usage", None)
            if u:
                meta["input_tokens"] += u.input_tokens or 0
                meta["output_tokens"] += u.output_tokens or 0
                with _lock:
                    USAGE["input_tokens"] += u.input_tokens or 0
                    USAGE["output_tokens"] += u.output_tokens or 0
                    USAGE["calls"] += 1
            text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
            try:
                data = parse_json(text)
                meta["ms"] = int((time.time() - t0) * 1000)
                meta["error"] = ""
                return data, meta
            except Exception:
                meta["error"] = "bad JSON"
                msgs = msgs[:1] + [{"role": "assistant", "content": text[:4000] or "{}"},
                                   {"role": "user", "content": "That was not valid JSON. Reply with the JSON object only."}]
        except anthropic.APITimeoutError:
            meta["error"] = f"timeout after {timeout_s:.0f}s"
        except Exception as e:
            meta["error"] = f"{type(e).__name__}: {str(e)[:120]}"
        log.warning("LLM %s attempt %d failed: %s", model, attempt + 1, meta["error"])
    meta["ms"] = int((time.time() - t0) * 1000)
    return None, meta

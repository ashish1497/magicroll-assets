"""Both providers mocked: no network, no keys used."""
import anthropic
import httpx
import pytest

from pipeline import llm, verify
from pipeline.config import MODEL_FAST, MODEL_SMART
from pipeline.models import Candidate, Incident, Location


class FakeResp:
    def __init__(self, status=200, payload=None):
        self.status_code, self._p, self.text = status, payload or {}, ""

    def json(self):
        return self._p


def gemini_ok(text='{"answer": 42}'):
    return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": text}]}}],
                          "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 2}})


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    llm.reset()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-a")
    monkeypatch.setenv("GEMINI_API_KEY", "test-g")
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    llm.STATE["gemini_models"] = {"fast": "gemini-9.9-flash", "smart": "gemini-9.9-flash"}
    yield
    llm.reset()


def _auth_error():
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return anthropic.AuthenticationError("invalid x-api-key", response=httpx.Response(401, request=req), body=None)


class FakeAnthropic:
    def __init__(self, exc=None):
        self.calls, self.exc = 0, exc
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        if self.exc:
            raise self.exc
        raise AssertionError("unexpected success path")


def test_auto_falls_back_on_401_once_then_sticks(monkeypatch):
    fake = FakeAnthropic(_auth_error())
    monkeypatch.setattr(llm, "client", lambda: fake)
    posts = []
    monkeypatch.setattr(llm.requests, "post", lambda url, **kw: posts.append(url) or gemini_ok())
    data, meta = llm.call_json(MODEL_SMART, "sys", "hi")
    assert data == {"answer": 42} and meta["provider"] == "gemini" and meta["model"] == "gemini-9.9-flash"
    assert llm.model_note() == "Model: Gemini (fallback)"
    llm.call_json(MODEL_FAST, "sys", "again")
    assert fake.calls == 1 and len(posts) == 2  # Anthropic not retried after the switch


def test_anthropic_mode_never_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(llm, "client", lambda: FakeAnthropic(_auth_error()))
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: pytest.fail("Gemini must not be called"))
    data, meta = llm.call_json(MODEL_FAST, "sys", "hi", retries=0)
    assert data is None and "AuthenticationError" in meta["error"] and llm.model_note() == "Model: Claude"


def test_gemini_mode_uses_json_mode_and_header_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    seen = {}

    def post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, body=json, headers=headers)
        return gemini_ok()
    monkeypatch.setattr(llm.requests, "post", post)
    llm.call_json(MODEL_FAST, "sys", [{"type": "text", "text": "t"},
                                      {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "QUJD"}}])
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert "key=" not in seen["url"] and seen["headers"]["x-goog-api-key"] == "test-g"
    parts = seen["body"]["contents"][0]["parts"]
    assert parts[1]["inline_data"]["data"] == "QUJD"
    assert llm.model_note() == "Model: Gemini"


def test_pick_gemini_models_latest_stable():
    names = ["models/gemini-2.5-pro", "models/gemini-3.8-flash", "models/gemini-3.6-flash",
             "models/gemini-3.1-pro-preview", "models/gemini-3.5-flash-lite", "models/gemini-3.8-flash-tts"]
    assert llm.pick_gemini_models(names) == {"fast": "gemini-3.8-flash", "smart": "gemini-3.8-flash"}
    assert llm.pick_gemini_models(["gemini-4.0-pro", "gemini-3.8-flash"])["smart"] == "gemini-4.0-pro"


def _inc():
    return Incident(event_type="fire", summary_en="fire", location=Location(city="Bengaluru"), incident_date="2026-12-10")


@pytest.mark.parametrize("source,kind", [("instagram", "social_post"), ("exa_social", "social_post"),
                                         ("instagram", "image")])
def test_social_items_never_fetched(monkeypatch, source, kind, tmp_path):
    monkeypatch.setattr(verify.cache, "get", lambda *a, **k: None)
    monkeypatch.setattr(verify.requests, "get", lambda *a, **k: pytest.fail("social media must never be fetched"))
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: pytest.fail("no LLM call for social"))
    c = Candidate(id="s", kind=kind, category="incident", source=source, preview_url="https://cdn.instagram.com/x.jpg")
    assert verify.vision_check(c, _inc())["error"] == "no fetchable image"


def test_vision_cache_shared_across_providers(monkeypatch):
    store = {}
    monkeypatch.setattr(verify.cache, "get", lambda k, ttl_s=None, ns="": store.get(k))
    monkeypatch.setattr(verify.cache, "put", lambda k, v, ns="": store.__setitem__(k, v))
    monkeypatch.setattr(verify, "_fetch_b64", lambda url: ("QUJD", "image/jpeg", {}))
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: gemini_ok('{"relevance": 8, "description": "market"}'))
    c = Candidate(id="c", kind="image", category="context", source="commons", preview_url="https://upload.wikimedia.org/a.jpg")
    verify.vision_check(c, _inc())
    llm.reset()
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(llm, "client", lambda: pytest.fail("cached verdict must be reused"))
    c2 = Candidate(id="c", kind="image", category="context", source="commons", preview_url="https://upload.wikimedia.org/a.jpg")
    assert verify.vision_check(c2, _inc()).get("cached") and c2.relevance == 8


def test_model_note_honest_before_first_call(monkeypatch):
    from pipeline import llm
    llm.reset()
    monkeypatch.setattr(llm, "env", lambda k, d="": {"ANTHROPIC_API_KEY": "x" * 20, "GEMINI_API_KEY": "y" * 20}.get(k, d))
    monkeypatch.setitem(llm.USAGE, "calls", 0)
    assert llm.model_note() == "Model: Claude · Gemini fallback ready"
    monkeypatch.setitem(llm.USAGE, "calls", 3)
    assert llm.model_note() == "Model: Claude"
    llm.reset()


def test_desk_stage_mapping():
    import ui_desk
    assert [ui_desk.stage_of(s) for s in ["extract (gemini)", "source: commons", "trap fixture",
            "backdate check: metadata", "vision check (x)", "rights labels (rules, not LLM)", "total"]] == [0, 1, 1, 2, 2, 3, 4]
    assert ui_desk.stage_of("Model: Gemini") == -1


def test_gallery_escapes_web_text():
    import ui_desk
    html_out = ui_desk._card({"label": "caught", "title": "<script>x</script>", "description": "<img onerror=1>",
                              "preview_url": "javascript:alert(1)", "landing_url": "https://ok.example/a",
                              "label_reason": "<b>r</b>", "source_name": "S"})
    assert "<script>x" not in html_out and "<img onerror" not in html_out and "javascript:" not in html_out
    assert "CAUGHT" in html_out

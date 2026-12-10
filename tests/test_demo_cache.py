import json

import pytest

from pipeline import demo_cache, run as R
from pipeline.config import FIXTURES_DIR
from pipeline.models import Candidate, Incident, RunResult


def test_clean_url_strips_tokens_and_signatures():
    u = demo_cache.clean_url("https://graph.facebook.com/v21.0/x?fields=id&access_token=SECRET123&sig=abc")
    assert "access_token" not in u and "sig=" not in u and "fields=id" in u
    assert demo_cache.clean_url("https://scontent.cdninstagram.com/v/t51.jpg?oh=1&oe=2") == ""
    assert demo_cache.clean_url("https://x.s3.amazonaws.com/a.jpg?X-Amz-Signature=z&X-Amz-Expires=9") == \
        "https://x.s3.amazonaws.com/a.jpg"


def test_sanitize_inside_html_and_drops_secret_keys():
    d = demo_cache.sanitize({"embed_html": '<a href="https://ex.com/p?token=abc&id=7">x</a>', "api_key": "k"})
    assert "token=" not in d["embed_html"] and "id=7" in d["embed_html"] and "api_key" not in d


def _result(**cand):
    c = Candidate(id="a", kind="image", category="context", source="commons", label="blue",
                  preview_url="https://upload.wikimedia.org/a.jpg", permission={"status": "granted", "by": "Editor"},
                  **cand)
    return RunResult(incident=Incident(summary_en="s"), final=[c])


def test_export_fails_on_secret(monkeypatch, tmp_path):
    monkeypatch.setattr(demo_cache, "DEMO_DIR", tmp_path)
    monkeypatch.setenv("META_ACCESS_TOKEN", "EAAfake_but_long_value_1234567890")
    r = _result(description="leaked EAAfake_but_long_value_1234567890 here")
    with pytest.raises(RuntimeError, match="META_ACCESS_TOKEN"):
        demo_cache.export("script x", r, "t")
    assert not list(tmp_path.glob("*.json"))


def test_roundtrip_and_permissions_dropped(monkeypatch, tmp_path):
    monkeypatch.setattr(demo_cache, "DEMO_DIR", tmp_path)
    demo_cache.export("script y", _result(), "t")
    back = demo_cache.load("script y")
    assert back.final[0].id == "a" and back.final[0].permission == {}
    assert "Editor" not in (tmp_path / f"{demo_cache.script_key('script y')}.json").read_text(encoding="utf-8")


def test_load_good_run_falls_back_to_demo_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(R, "_run_path", lambda s: tmp_path / "missing.pkl")  # .cache has no run
    script = (FIXTURES_DIR / "trap_old_image.txt").read_text(encoding="utf-8")
    r = R.load_good_run(script)
    assert r is not None and any("predates_incident" in c.flags for c in r.rejected)


def test_committed_demo_cache_is_complete_and_clean():
    from scripts.scan_secrets import find_secrets
    m = json.loads((demo_cache.DEMO_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert set(m) == {"kr_market_fire", "today_1", "regional_kannada", "trap_old_image"}
    for v in m.values():
        assert not find_secrets((demo_cache.DEMO_DIR / v["file"]).read_text(encoding="utf-8"))

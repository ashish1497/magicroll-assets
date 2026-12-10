from datetime import timedelta

from pipeline.config import now_ist, today_start_utc_rfc3339
from pipeline.llm import parse_json
from pipeline.net import parse_dt, time_tag


def test_time_tag_today():
    assert time_tag(now_ist().isoformat()).startswith("today ")


def test_time_tag_archival():
    assert time_tag("2016-03-01T10:00:00+05:30") == "archival 2016"


def test_time_tag_unknown():
    assert time_tag(None) == "date unknown"


def test_parse_dt_commons_html():
    assert parse_dt('<span>2011-01-15 10:22:00</span>').startswith("2011-01-15")


def test_parse_dt_garbage():
    assert parse_dt("unknown date") is None


def test_today_start_utc_is_previous_day_1830():
    s = today_start_utc_rfc3339()
    assert s.endswith("T18:30:00Z")
    assert s[:10] == (now_ist().date() - timedelta(days=1)).isoformat()


def test_parse_json_code_fence():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_env_prefers_streamlit_secrets(monkeypatch):
    from pipeline import config
    monkeypatch.setenv("DEMO_KEY_X", "from-env")
    assert config.env("DEMO_KEY_X") == "from-env"
    monkeypatch.setattr(config, "_secret", lambda n: "from-secrets" if n == "DEMO_KEY_X" else "")
    assert config.env("DEMO_KEY_X") == "from-secrets"

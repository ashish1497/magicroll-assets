from eval.run_eval import extraction_checks, is_false_green, percentile, summarise
from pipeline.config import today_ist
from pipeline.models import Candidate, Incident, Location


def G(**kw):
    base = dict(id="x", kind="image", category="context", source="commons", label="green", owner="A",
                license_raw="CC0", license_code="cc0", preview_url="https://upload.wikimedia.org/a.jpg")
    base.update(kw)
    return Candidate(**base)


def test_false_green_audit():
    assert is_false_green(G()) == ""
    assert is_false_green(G(license_raw="CC BY 4.0", license_code="by")).startswith("green with license")
    assert "flag" in is_false_green(G(flags=["watermark"]))
    assert is_false_green(G(source="instagram", kind="social_post"))
    assert is_false_green(G(source="exa_official", license_raw="", license_code="",
                            preview_url="https://pib.gov.in/x.jpg")) == ""
    assert is_false_green(G(label="blue", license_code="by")) == ""


def test_extraction_checks_native_script_place():
    inc = Incident(event_type="fire", location=Location(city="सूरत", area="चलथान कैनाल रोड"),
                   incident_date=today_ist())
    exp = {"city": ["surat", "सूरत"], "area": ["chalthan", "चलथान"], "event": ["fire"]}
    assert all(extraction_checks(inc, exp).values())


def test_percentile_nearest_rank():
    assert percentile([10, 20, 30, 40], 50) == 20 and percentile([10, 20, 30, 40], 95) == 40
    assert percentile([], 50) == 0


def test_summary_flags_failures():
    rows = [{"case": "a", "kind": "language", "language": "Hindi", "crashed": False, "time_s": 10,
             "city_ok": True, "area_ok": False, "extraction_acc": 75, "false_greens": 1, "rejection_reason_pct": 100},
            {"case": "t", "kind": "trap", "language": "English", "crashed": False, "time_s": 12, "trap_caught": False},
            {"case": "e", "kind": "edge", "language": "-", "crashed": False, "time_s": 0, "edge_ok": False,
             "fake_visuals": 3}]
    s = summarise(rows)
    assert not any(s["must_pass"][k] for k in ["false-green rate = 0", "trap caught",
                                                 "edge cases: no crash, 0 fake visuals",
                                                 "same place extracted in every language"])
    assert "MISSED" in s["headline"]


def test_non_news_flag_stops_run(monkeypatch):
    from pipeline import run as R
    monkeypatch.setattr(R, "extract", lambda s: (Incident(is_news_incident=False, queries_context=["chai"]), []))
    monkeypatch.setattr(R, "_jobs", lambda *a: (_ for _ in ()).throw(AssertionError("must not search")))
    r = R.run("Masala chai recipe.")
    assert r.final == [] and "news incident" in r.coverage["note"]

from pipeline.models import Candidate
from pipeline.score import trust

TODAY = "2026-12-10"


def C(**kw):
    base = dict(id="x", kind="image", category="incident", source="commons", label="blue", relevance=8.0,
                posted_at="2026-12-10T09:12:00+05:30")
    base.update(kw)
    return Candidate(**base)


def test_formula_matches_spec():
    s, note = trust(C(), TODAY)  # 0.35*0.8 + 0.25*1 + 0.20*1 + 0.20*0.85 = 0.90
    assert s == 90 and "relevance 8/10" in note and "posted today" in note and "credit required" in note


def test_green_today_perfect_relevance_is_100():
    assert trust(C(label="green", relevance=10), TODAY)[0] == 100


def test_flags_and_age_lower_trust():
    base = trust(C(), TODAY)[0]
    assert trust(C(flags=["watermark"]), TODAY)[0] < base
    assert trust(C(posted_at="2016-02-01"), TODAY)[0] < base
    s, note = trust(C(label="rejected", flags=["predates_incident"], posted_at="2016-02-01"), TODAY)
    assert s < 50 and "predates incident" in note and "archival 2016" in note


def test_rights_confidence_order():
    g, b, y = (trust(C(label=l), TODAY)[0] for l in ("green", "blue", "yellow"))
    assert g > b > y


def test_unchecked_relevance_midpoint():
    assert "not vision-checked" in trust(C(relevance=None), TODAY)[1]  # non-social image (social: see test_reverse)


def test_storyboard_prefers_higher_trust_on_tie():
    from pipeline.models import Incident, RunResult
    from pipeline.storyboard import build
    lo = C(id="lo", label="blue", category="context", script_line_idx=0, trust_score=60)
    hi = C(id="hi", label="blue", category="context", script_line_idx=0, trust_score=85)
    r = RunResult(incident=Incident(script_lines=["a line"]), final=[lo, hi])
    assert build(r)[0]["best"].id == "hi"


def test_rights_apply_sets_trust():
    from pipeline import rights
    c = C(owner="A", license_raw="CC0", license_code="cc0", category="context")
    rights.apply(c)
    assert c.label == "green" and c.trust_score is not None and c.trust_note

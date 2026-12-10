from pipeline.models import Candidate, Incident, RunResult
from pipeline.storyboard import build, duration_s, payload, validate


def C(id, label, category="context", line=0, kind="image", status=None, rel=7):
    return Candidate(id=id, kind=kind, category=category, source="commons", label=label, script_line_idx=line,
                     relevance=rel, preview_url=f"https://x/{id}.jpg", landing_url=f"https://x/{id}",
                     credit_line=f"credit {id}", permission={"status": status} if status else {})


def R(items):
    inc = Incident(script_lines=["One two three four five.", "Second line here.", "Third line."])
    return RunResult(incident=inc, final=items)


def test_duration_words_over_2_5():
    assert duration_s("one two three four five") == 2.0


def test_incident_preferred_over_context():
    r = R([C("ctx", "green", "context", 0), C("inc", "blue", "incident", 0)])
    assert build(r)[0]["best"].id == "inc"


def test_uncleared_yellow_never_used():
    r = R([C("y", "yellow", "incident", 0)])
    assert build(r)[0]["best"] is None


def test_approved_yellow_is_used():
    r = R([C("y", "yellow", "incident", 0, status="approved")])
    assert build(r)[0]["best"].id == "y"


def test_alternates_max_two():
    r = R([C(f"c{i}", "blue", "context", 1) for i in range(5)])
    ln = build(r)[1]
    assert ln["best"] is not None and len(ln["alternates"]) == 2


def test_override_only_if_cleared():
    r = R([C("ok", "green", "context", 2), C("y", "yellow", "context", 0)])
    assert build(r, {1: "ok"})[1]["best"].id == "ok"
    assert build(r, {1: "y"})[1]["best"] is None


def test_validate_blocks_item_that_lost_clearance():
    item = C("g", "green", "context", 0)
    r = R([item])
    lines = build(r)
    assert validate(lines, r) == []
    item.label = "rejected"           # e.g. editor rejected it after the storyboard was built
    assert validate(lines, r)


def test_payload_shape():
    r = R([C("g", "green", "context", 0)])
    p = payload(build(r), r, "Namma News")
    assert p["lines"][0]["visual"]["credit_line"] == "credit g" and p["lines"][1]["gap"] is True
    assert p["total_duration_s"] > 0


def test_suggested_fill_rules():
    from pipeline.models import Location
    from pipeline.storyboard import suggested_fill
    inc = Incident(location=Location(area="KR Market", city="Bengaluru"), places=["KR Market"])
    assert suggested_fill("Fire officials say 8 fire tenders were sent.", inc) == "text card"
    assert suggested_fill("Traffic in the area has been diverted.", inc) == "map of KR Market"
    assert suggested_fill("Smoke rose over the old shops.", inc) == "anchor shot"


def test_payload_gap_has_suggested_fill():
    r = R([C("g", "green", "context", 0)])
    p = payload(build(r), r)
    assert "suggested_fill" not in p["lines"][0] and p["lines"][1]["suggested_fill"]


def test_gap_filled_with_unused_green_blue_context_only():
    a = C("a", "blue", "context", 0)
    g = C("g", "green", "context", None)
    y = C("y", "yellow", "context", None)
    r = R([a, g, y])
    lines = build(r)
    assert lines[0]["best"].id == "a" and not lines[0]["context_fill"]
    assert lines[1]["best"].id == "g" and lines[1]["context_fill"]
    ids = [l["best"].id for l in lines if l["best"]]
    assert "y" not in ids and len(ids) == len(set(ids))


def test_extra_context_queries():
    from pipeline.models import Location
    from pipeline.run import extra_context_queries
    inc = Incident(location=Location(area="KR Market", city="Bengaluru"), objects=["fire tenders"],
                   queries_context=["KR Market Bengaluru"])
    assert extra_context_queries(inc) == ["Bengaluru market street", "fire tender India"]


def test_extra_object_query_prefers_event_objects():
    from pipeline.models import Location
    from pipeline.run import extra_context_queries
    inc = Incident(location=Location(city="Surat"), objects=["car", "fire tenders", "road"])
    assert "fire tender India" in extra_context_queries(inc)

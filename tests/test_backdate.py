from pipeline import rights
from pipeline.models import Candidate, Incident
from pipeline.run import trap_url_for
from pipeline.verify import date_check

INC = Incident(incident_date="2026-12-10")


def C(**kw):
    base = dict(id="c", kind="image", category="incident", source="commons", owner="A", license_code="cc0",
                license_raw="CC0", preview_url="https://upload.wikimedia.org/a.jpg", landing_url="https://c/a")
    base.update(kw)
    return Candidate(**base)


def test_metadata_uses_earliest_date_and_explains():
    c = C(taken_at="2016-02-01T10:00:00+05:30", posted_at="2026-12-10T09:00:00+05:30")
    date_check(c, INC)
    assert "metadata" in c.checks and "predates_incident" in c.flags
    label, reason, _ = rights.assign_label(c, INC)
    assert label == "rejected" and reason.startswith("Caught: old image reused")
    assert "2016-02-01 (Commons DateTimeOriginal)" in reason


def test_upload_date_alone_can_catch():
    c = C(posted_at="2019-05-01T00:00:00+05:30")  # no EXIF date; uploaded years earlier
    date_check(c, INC)
    assert "predates_incident" in c.flags


def test_context_images_checked_but_not_flagged():
    c = C(category="context", taken_at="2016-02-01T10:00:00+05:30")
    date_check(c, INC)
    assert "metadata" in c.checks and c.evidence and "predates_incident" not in c.flags


def test_social_posts_not_read():
    c = C(kind="social_post", source="instagram", posted_at="2016-01-01T00:00:00+05:30")
    date_check(c, INC)
    assert not c.checks and "predates_incident" not in c.flags


def test_vision_note_is_reason_only_never_rejects():
    c = C(vision_note="old bus models and signage")
    rights.apply(c, INC)
    assert c.label == "green" and "Vision note: may show an older or different event" in c.label_reason


def test_vision_note_ignored_on_context_visuals():
    c = C(category="context", vision_note="archive photo")
    rights.apply(c, INC)
    assert "Vision note" not in c.label_reason


def test_vision_agrees_when_caught():
    c = C(taken_at="2016-02-01T10:00:00+05:30", vision_note="pre-2020 signage")
    date_check(c, INC)
    rights.apply(c, INC)
    assert c.label == "rejected" and "Vision agrees" in c.reject_reason


def test_lens_dated_match_reads_as_caught():
    c = C(source="youtube", preview_url="https://i.ytimg.com/vi/x/hq.jpg", flags=["seen_before"],
          seen_before={"domain": "youtube.com", "link": "https://youtube.com/watch?v=OLD", "why": "page dated 2025-02-02",
                       "date": "2025-02-02"})
    label, reason, _ = rights.assign_label(c, INC)
    assert label == "rejected" and reason.startswith("Caught: old image reused. Earliest evidence: 2025-02-02")


def test_trap_url_only_for_trap_fixture():
    from pipeline.config import FIXTURES_DIR
    trap = (FIXTURES_DIR / "trap_old_image.txt").read_text(encoding="utf-8")
    assert trap_url_for(trap).startswith("https://commons.wikimedia.org/")
    assert trap_url_for("  " + trap.replace("\n", " ") + " ")  # whitespace-insensitive
    assert trap_url_for("A fire broke out somewhere else.") == ""


def test_trap_survives_commons_outage(monkeypatch):
    from pipeline.config import FIXTURES_DIR
    from pipeline.sources import commons
    monkeypatch.setattr(commons, "_from_url", lambda *a, **k: None)  # Commons down / HTTP 429
    monkeypatch.setattr("time.sleep", lambda s: None)
    url = (FIXTURES_DIR / "trap_image_url.txt").read_text(encoding="utf-8").strip()
    c = commons.from_url(url, "incident", as_search_result=True,
                         fallback_json=FIXTURES_DIR / "trap_image_commons.json")
    assert c and c.source == "commons" and c.taken_at.startswith("2016-02-01")
    date_check(c, INC)
    assert "predates_incident" in c.flags

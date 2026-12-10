import pytest

from pipeline import reverse, rights
from pipeline.models import Candidate, Incident
from pipeline.score import trust


def C(**kw):
    base = dict(id="v", kind="video", category="incident", source="youtube", label="",
                preview_url="https://i.ytimg.com/vi/abc/hqdefault.jpg",
                landing_url="https://www.youtube.com/watch?v=abc", owner="Someone", relevance=8.0,
                license_raw="Creative Commons Attribution", license_code="youtube-cc")
    base.update(kw)
    return Candidate(**base)


def test_eligibility_skips_wikimedia_social_and_context():
    assert reverse.eligible(C())
    assert not reverse.eligible(C(preview_url="https://upload.wikimedia.org/a.jpg", source="commons"))
    assert not reverse.eligible(C(source="instagram", kind="social_post"))
    assert not reverse.eligible(C(source="exa_social", kind="image"))
    assert not reverse.eligible(C(category="context"))


def test_pick_top5_by_relevance():
    items = [C(id=str(i), relevance=float(i)) for i in range(8)]
    assert [c.id for c in reverse.pick(items)] == ["7", "6", "5", "4", "3"]


def test_agency_match_rejects_with_evidence():
    c = C()
    ev = reverse.evaluate(c, [{"link": "https://www.youtube.com/watch?v=abc"},  # its own page: ignored
                              {"link": "https://www.ndtv.com/india-news/fire-123"}], "2026-12-10")
    assert ev["domain"] == "ndtv.com"
    c.seen_before, c.flags = ev, ["seen_before"]
    label, reason, _ = rights.assign_label(c, Incident(incident_date="2026-12-10"))
    assert label == "rejected" and reason.startswith("Seen before: appeared earlier at ndtv.com")
    assert "ndtv.com/india-news/fire-123" in reason


def test_older_dated_page_rejects_and_fresh_unrelated_passes():
    assert reverse.evaluate(C(), [{"link": "https://blog.example.org/p", "date": "2019-05-02"}], "2026-12-10")
    assert reverse.evaluate(C(), [{"link": "https://blog.example.org/p", "date": "2026-12-10"}], "2026-12-10") == {}


def test_social_never_sent_to_lens(monkeypatch):
    monkeypatch.setattr(reverse, "has", lambda k: True)
    monkeypatch.setattr(reverse, "lens_matches", lambda url: pytest.fail("social sent to Lens"))
    out = reverse.check([C(source="instagram", kind="social_post", preview_url="https://cdn.ig/x.jpg")], "2026-12-10")
    assert out["checked"] == 0


def test_check_flags_and_counts(monkeypatch):
    monkeypatch.setattr(reverse, "has", lambda k: True)
    monkeypatch.setattr(reverse, "lens_matches", lambda url: [{"link": "https://www.gettyimages.in/photo/1"}])
    items = [C(id="a"), C(id="b", preview_url="https://upload.wikimedia.org/b.jpg", source="commons")]
    out = reverse.check(items, "2026-12-10")
    assert out == {"checked": 1, "seen": 1, "error": ""} and "seen_before" in items[0].flags
    assert "seen_before" not in items[1].flags


def S(**kw):
    base = dict(id="s", kind="social_post", category="incident", source="instagram", label="yellow",
                posted_at="2026-12-10T09:00:00+05:30")
    base.update(kw)
    return Candidate(**base)


def test_unverified_social_capped_at_50():
    s, note = trust(S(), "2026-12-10")
    assert s == 50 and note.startswith("unverified social post (not image-checked)")


def test_social_cap_stays_after_permission():
    s, note = trust(S(label="blue", permission={"status": "granted"}), "2026-12-10")
    assert s == 50 and "permission on file" in note


def test_relative_lens_dates():
    assert reverse.match_date("Today", "2026-12-10") == "2026-12-10"
    assert reverse.match_date("1 day ago", "2026-12-10") == "2026-12-09"
    assert reverse.match_date("Feb 2, 2025", "2026-12-10") == "2025-02-02"


def test_same_thumbnail_on_another_youtube_video_counts_own_page_does_not():
    c = C(landing_url="https://www.youtube.com/watch?v=abc")
    assert reverse.evaluate(c, [{"link": "https://www.youtube.com/watch?v=abc", "date": "Feb 2, 2025"}], "2026-12-10") == {}
    ev = reverse.evaluate(c, [{"link": "https://www.youtube.com/watch?v=OTHER", "date": "Feb 2, 2025"}], "2026-12-10")
    assert ev["why"] == "page dated 2025-02-02"

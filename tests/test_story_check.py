from pipeline import story_check
from pipeline.models import Incident, Location


def INC():
    return Incident(event_type="fire", location=Location(area="KR Market", city="Bengaluru"),
                    places=["KR Market"], queries_incident=["KR Market fire Bengaluru"])


def _rows(monkeypatch, rows):
    monkeypatch.setattr(story_check, "has", lambda k: True)
    monkeypatch.setattr(story_check, "_exa", lambda q: rows)


def test_confirmed_counts_on_story_news_only(monkeypatch):
    _rows(monkeypatch, [
        {"url": "https://www.deccanherald.com/a", "title": "Fire breaks out at KR Market in Bengaluru",
         "published_date": "2026-12-10T05:00:00Z", "text": ""},
        {"url": "https://www.thehindu.com/b", "title": "KR Market blaze: shops gutted", "text": "fire tenders",
         "published_date": "2026-12-10T06:00:00Z"},
        {"url": "https://example.com/c", "title": "Bengaluru weather today", "text": "cold", "published_date": None},
        {"url": "https://x.com/someone/status/1", "title": "KR Market fire", "text": "", "published_date": None},
    ])
    out = story_check.check(INC())
    assert out["count"] == 2 and out["headline"] == "Story confirmed by 2 reports today"
    assert out["links"][0]["outlet"] == "thehindu.com"  # newest first
    assert all("x.com" not in l["url"] for l in out["links"])


def test_zero_reports_message(monkeypatch):
    _rows(monkeypatch, [])
    out = story_check.check(INC())
    assert not out["confirmed"] and out["headline"] == "Not yet confirmed by news outlets. Verify before publishing."


def test_at_most_five_links(monkeypatch):
    _rows(monkeypatch, [{"url": f"https://news{i}.in/a", "title": "KR Market fire", "text": "",
                         "published_date": None} for i in range(8)])
    out = story_check.check(INC())
    assert out["count"] == 8 and len(out["links"]) == 5 and out["headline"].startswith("Story confirmed by 8")


def test_search_error_degrades(monkeypatch):
    monkeypatch.setattr(story_check, "has", lambda k: True)
    monkeypatch.setattr(story_check, "_exa", lambda q: (_ for _ in ()).throw(RuntimeError("down")))
    out = story_check.check(INC())
    assert out["count"] == 0 and out["error"] and out["headline"].startswith("Not yet confirmed")


def test_never_becomes_a_visual(monkeypatch):
    from pipeline import run as R
    monkeypatch.setattr(R, "extract", lambda s: (INC(), []))
    monkeypatch.setattr(R, "_jobs", lambda *a: [])
    monkeypatch.setattr(R.story_check, "check", lambda inc: {"confirmed": True, "count": 1, "headline": "x",
                                                            "links": [{"url": "https://n.in/a"}], "error": ""})
    r = R.run("KR Market fire")
    assert r.story_check["count"] == 1 and all("n.in" not in (c.landing_url or "") for c in r.final + r.rejected)


def test_unrelated_city_news_does_not_confirm(monkeypatch):
    _rows(monkeypatch, [
        {"url": "https://udayavani.com/a", "title": "Pedestrian killed as bus hits him near Bengaluru", "text": "",
         "published_date": None},
        {"url": "https://c.com/b", "title": "Massive fire engulfs Pune's timber market", "text": "", "published_date": None},
    ])
    assert story_check.check(INC())["count"] == 0


def test_distinctive_place_word_matches():
    inc = Incident(event_type="car fire", location=Location(area="Chalthan Canal Road", city="Surat"))
    assert "chalthan" in story_check.place_markers(inc) and "canal" not in story_check.place_markers(inc)
    assert story_check.about_this_story("Car catches fire on Chalthan Canal Road", inc)
    assert not story_check.about_this_story("Car catches fire in Surat", inc)

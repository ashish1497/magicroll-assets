from pipeline import live_news, story_check


def test_headlines_dedupe_filter_sort(monkeypatch):
    monkeypatch.setattr(live_news, "has", lambda k: True)
    rows = {"India breaking news today": [
                {"url": "https://a.example/1", "title": "Bus fire on highway", "published_date": "2026-12-10T12:00:00Z"},
                {"url": "https://www.youtube.com/watch?v=x", "title": "video", "published_date": "2026-12-10T13:00:00Z"},
                {"url": "https://b.example/2", "title": "", "published_date": "2026-12-10T13:00:00Z"}],
            "fire accident incident India today": [
                {"url": "https://a.example/1", "title": "Bus fire on highway", "published_date": "2026-12-10T12:00:00Z"},
                {"url": "https://c.example/3", "title": "Cylinder blast", "published_date": "2026-12-10T14:00:00Z"}]}
    monkeypatch.setattr(story_check, "_exa", lambda q: rows[q])
    h = live_news.headlines()
    assert [x["title"] for x in h] == ["Cylinder blast", "Bus fire on highway"]


def test_headlines_never_raise(monkeypatch):
    monkeypatch.setattr(live_news, "has", lambda k: True)
    def boom(q):
        raise RuntimeError("down")
    monkeypatch.setattr(story_check, "_exa", boom)
    assert live_news.headlines() == []


def test_ticker_escapes(monkeypatch):
    import ui_desk
    captured = {}
    monkeypatch.setattr(ui_desk.components, "html", lambda doc, height: captured.setdefault("doc", doc))
    ui_desk.empty_state([{"title": "<script>x</script>", "outlet": "o", "url": "javascript:alert(1)", "published_at": ""}])
    assert "<script>x" not in captured["doc"] and "javascript:" not in captured["doc"] and "LIVE · TODAY" in captured["doc"]

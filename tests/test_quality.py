from pipeline import quality, rights, score
from pipeline.models import Candidate, Incident
from pipeline.verify import _apply_vision

INC = Incident(incident_date="2026-12-10")


def C(**kw):
    base = dict(id="c", kind="image", category="context", source="commons", owner="A", license_code="cc0",
                license_raw="CC0", preview_url="https://upload.wikimedia.org/a.jpg", landing_url="https://c/a",
                relevance=8.0, width=1920, height=1080, image_type="photo", clarity=8.0)
    base.update(kw)
    return Candidate(**base)


def test_tiers_and_too_small_rejected():
    assert quality.tier(C(width=1920)) == "HD" and quality.tier(C(width=1000)) == "SD"
    label, reason, _ = rights.assign_label(C(width=480, height=360), INC)
    assert label == "rejected" and reason == "Too small for video (480×360, under 640 px wide)."
    assert rights.assign_label(C(width=640, height=480), INC)[0] == "green"


def test_types_kept_and_rejected():
    assert rights.assign_label(C(image_type="video_still"), INC)[0] == "green"
    assert rights.assign_label(C(image_type="logo_or_icon"), INC)[1] == "Logo, not a scene."
    assert rights.assign_label(C(image_type="screenshot"), INC)[1].startswith("Screenshot of another channel")


def test_map_only_as_context():
    c = C(category="incident")
    _apply_vision(c, {"relevance": 8, "image_type": "map", "category": "incident", "clarity": 8})
    assert c.category == "context" and rights.assign_label(c, INC)[0] == "green"


def test_blurry_rejected():
    assert rights.assign_label(C(clarity=3), INC)[1] == "Blurry or too dark (clarity 3/10)."


def test_social_never_quality_judged():
    c = C(kind="social_post", source="instagram", preview_url=None, width=100, image_type="meme")
    assert quality.reject_reason(c) is None


def test_duplicates_keep_best_copy():
    big = C(id="big", title="Big", width=4000, height=3000, phash="ffffffff00000000")
    small = C(id="small", title="Small", width=1280, height=720, phash="ffffffff00000001")
    other = C(id="o", title="Other", phash="0000000000ffffff")
    assert quality.mark_duplicates([small, big, other]) == 1
    assert small.duplicate_of == "Big" and not big.duplicate_of and not other.duplicate_of
    assert rights.assign_label(small, INC)[1].startswith("Duplicate of “Big”")


def test_quality_line_and_crop_boost():
    c = C(crop_9x16_ok=True)
    assert quality.quality_line(c) == "1920×1080 · HD · photo · 9:16 OK"
    rights.apply(c, INC)
    plain = C(crop_9x16_ok=False)
    rights.apply(plain, INC)
    assert c.trust_score == min(100, plain.trust_score + score.CROP_BOOST) and "fits 9:16" in c.trust_note


def test_vision_fills_size_when_source_has_none():
    c = C(source="exa_official", width=None, height=None)
    _apply_vision(c, {"relevance": 7, "image_type": "photo", "clarity": 7, "_w": 1600, "_h": 900, "_phash": "ab"})
    assert (c.width, c.height, c.phash) == (1600, 900, "ab")


def test_type_reason_beats_generic_flags_but_not_caught():
    c = C(image_type="screenshot", flags=["watermark", "low_relevance"])
    assert rights.assign_label(c, INC)[1].startswith("Screenshot of another channel")
    c2 = C(category="incident", image_type="screenshot", flags=["predates_incident"])
    assert rights.assign_label(c2, INC)[1].startswith("Caught: old image reused")

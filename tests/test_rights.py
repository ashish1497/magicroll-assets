from pipeline.models import Candidate
from pipeline.rights import assign_label, normalize_license


def C(**kw):
    base = dict(id="x", kind="image", category="context", source="commons", platform="Wikimedia Commons",
                landing_url="https://commons.wikimedia.org/wiki/File:X.jpg",
                preview_url="https://upload.wikimedia.org/x.jpg", owner="Jane Doe")
    base.update(kw)
    return Candidate(**base)


def test_cc0_green():
    label, _, credit = assign_label(C(license_raw="CC0", license_code="cc0"))
    assert label == "green" and "Jane Doe" in credit


def test_by_sa_blue_with_credit():
    label, _, credit = assign_label(C(license_raw="CC BY-SA 4.0", license_code="cc-by-sa-4.0",
                                      license_url="https://creativecommons.org/licenses/by-sa/4.0"))
    assert label == "blue" and "CC BY-SA 4.0" in credit and "Jane Doe" in credit


def test_by_nc_rejected():
    label, reason, _ = assign_label(C(source="openverse", license_code="by-nc-sa", license_raw="CC BY-NC-SA 2.0"))
    assert label == "rejected" and "NonCommercial" in reason


def test_by_nd_rejected():
    assert assign_label(C(license_code="by-nd", license_raw="CC BY-ND 2.0"))[0] == "rejected"


def test_getty_rejected():
    label, reason, _ = assign_label(C(landing_url="https://www.gettyimages.in/detail/123", license_code="cc0"))
    assert label == "rejected" and "gettyimages" in reason


def test_credit_pti_rejected():
    assert assign_label(C(owner="PTI Photo", license_code="cc0"))[0] == "rejected"


def test_instagram_yellow_embed_only():
    label, _, credit = assign_label(C(kind="social_post", source="instagram", platform="instagram",
                                      preview_url=None, owner="see post (Instagram)",
                                      landing_url="https://www.instagram.com/p/abc/"))
    assert label == "yellow" and "Embed only" in credit


def test_pib_green():
    label, _, credit = assign_label(C(source="exa_official", platform="PIB", owner="PIB",
                                      landing_url="https://pib.gov.in/PressReleasePage.aspx?PRID=1",
                                      preview_url="https://static.pib.gov.in/WriteReadData/x.jpg"))
    assert label == "green" and "official release" in credit


def test_gov_page_offsite_image_yellow():
    assert assign_label(C(source="exa_official", landing_url="https://ksp.gov.in/press/1",
                          preview_url="https://cdn.example.com/x.jpg"))[0] == "yellow"


def test_predates_rejected():
    label, reason, _ = assign_label(C(license_code="cc0", flags=["predates_incident"]))
    assert label == "rejected" and reason.startswith("Caught: old image reused")


def test_watermark_rejected():
    assert assign_label(C(license_code="cc0", flags=["watermark"]))[0] == "rejected"


def test_news_channel_youtube_yellow():
    label, reason, _ = assign_label(C(kind="video", source="youtube", platform="YouTube", owner="TV9 Kannada",
                                      license_code="cc-by-3.0", license_raw="YouTube Creative Commons (CC BY 3.0)",
                                      landing_url="https://www.youtube.com/watch?v=1"))
    assert label == "yellow" and "News-channel" in reason


def test_youtube_cc_blue():
    assert assign_label(C(kind="video", source="youtube", platform="YouTube", owner="Ravi Vlogs",
                          license_code="cc-by-3.0", license_raw="YouTube Creative Commons (CC BY 3.0)",
                          landing_url="https://www.youtube.com/watch?v=1"))[0] == "blue"


def test_unknown_rejected():
    label, reason, _ = assign_label(C(license_raw="Indian Army", license_code=""))
    assert label == "rejected" and "Unknown" in reason


def test_no_owner_rejected():
    assert assign_label(C(owner="", license_code="cc0"))[0] == "rejected"


def test_daniel_not_ani():
    # 'ANI' must not match inside names
    assert assign_label(C(owner="Daniel Raj", license_code="cc0"))[0] == "green"


def test_normalize():
    assert normalize_license("pdm") == "pdm"
    assert normalize_license("", "Public domain") == "pdm"
    assert normalize_license("cc-by-sa-4.0") == "by-sa"
    assert normalize_license("by") == "by"


def test_commons_cc_by_3_is_photo_not_youtube():
    label, _, credit = assign_label(C(license_code="cc-by-3.0", license_raw="CC BY 3.0",
                                      license_url="https://creativecommons.org/licenses/by/3.0"))
    assert label == "blue" and credit.startswith("Photo:") and "YouTube" not in credit


def test_credit_names_actual_license():
    _, _, cc0 = assign_label(C(license_code="cc0", license_raw="CC0"))
    _, _, pd = assign_label(C(license_code="pdm", license_raw="Public domain"))
    assert cc0 == "Photo: Jane Doe, CC0, via Wikimedia Commons"
    assert pd == "Photo: Jane Doe, Public domain, via Wikimedia Commons"
    assert "public domain / official release" not in cc0 + pd


def test_official_credit_links_release():
    _, _, credit = assign_label(C(source="exa_official", platform="PIB", owner="Ministry of Home Affairs",
                                  landing_url="https://pib.gov.in/PressReleasePage.aspx?PRID=1",
                                  preview_url="https://static.pib.gov.in/x.jpg"))
    assert credit.startswith("Photo: Ministry of Home Affairs, official release (https://pib.gov.in/")


def test_borderline_relevance_goes_to_review():
    label, reason, credit = assign_label(C(license_code="cc0", flags=["borderline_relevance"], relevance=5))
    assert label == "yellow" and "Borderline" in reason and credit


def test_predates_reason_has_date():
    _, reason, _ = assign_label(C(license_code="cc0", flags=["predates_incident"], taken_at="2019-02-01T10:00:00+05:30"))
    assert "2019-02-01" in reason


def _ig(**kw):
    return C(kind="social_post", source="instagram", platform="instagram", preview_url=None,
             owner="see post (Instagram)", landing_url="https://www.instagram.com/p/abc/", **kw)


def test_permission_granted_turns_blue_with_credit():
    label, reason, credit = assign_label(_ig(permission={"status": "granted", "editor": "Asha",
                                                         "credit_name": "@ravi_clicks", "at": "2026-12-10T15:40"}))
    assert label == "blue" and "permission on file" in reason
    assert credit == "Courtesy: @ravi_clicks on Instagram, used with permission (https://www.instagram.com/p/abc/)"


def test_permission_declined_rejected():
    label, reason, _ = assign_label(_ig(permission={"status": "declined", "editor": "Asha", "at": "2026-12-10T15:40"}))
    assert label == "rejected" and "declined" in reason


def test_no_permission_stays_yellow():
    assert assign_label(_ig())[0] == "yellow"


def test_editor_approves_borderline_restores_license_label():
    c = C(license_code="cc0", flags=["borderline_relevance"], relevance=5,
          permission={"status": "approved", "editor": "Asha", "at": "2026-12-10T15:50"})
    label, reason, credit = assign_label(c)
    assert label == "green" and "confirmed relevance" in reason and "CC0" in credit


def test_editor_approves_news_channel_stays_yellow_but_cleared():
    from pipeline.rights import apply, is_cleared
    c = C(kind="video", source="youtube", platform="YouTube", owner="TV9 Kannada", license_code="cc-by-3.0",
          license_raw="YouTube Creative Commons (CC BY 3.0)", landing_url="https://www.youtube.com/watch?v=1",
          permission={"status": "approved", "editor": "Asha", "at": "2026-12-10T15:50"})
    apply(c)
    assert c.label == "yellow" and "Approved for limited news use" in c.label_reason and is_cleared(c)


def test_editor_reject_moves_to_rejected():
    label, reason, _ = assign_label(C(license_code="cc0", flags=["borderline_relevance"], relevance=5,
                                      permission={"status": "rejected", "editor": "Asha", "at": "2026-12-10T15:50"}))
    assert label == "rejected" and "Rejected by editor" in reason


def test_editor_cannot_override_hard_reject():
    c = C(license_code="by-nc", permission={"status": "approved", "editor": "Asha"})
    assert assign_label(c)[0] == "rejected"


def test_regional_draft_translates_current_english(monkeypatch):
    from pipeline import permissions
    from pipeline.models import Incident
    seen = {}

    def fake_call(model, system, content, **kw):
        seen["content"] = content
        return {"text": "ಅನುವಾದ"}, {"error": ""}
    monkeypatch.setattr(permissions, "call_json", fake_call)
    monkeypatch.setattr(permissions, "log_event", lambda *a, **k: None)
    c = C(kind="social_post", source="instagram", platform="instagram", preview_url=None,
          landing_url="https://www.instagram.com/p/abc/")
    d = permissions.draft_request(c, Incident(summary_en="A fire at KR Market.", language="Kannada"),
                                  "@ravi", newsroom="Namma News")
    assert seen["content"] == d["english"]          # regional text is translated from THIS English text
    assert "Namma News" in d["english"] and d["local"] == "ಅನುವಾದ"


def test_godl_india_blue_with_credit():
    label, reason, credit = assign_label(C(owner="Indian Space Research Organisation", license_raw="GODL-India",
                                           license_code="",
                                           license_url="https://data.gov.in/sites/default/files/Gazette_Notification_OGDL.pdf"))
    assert label == "blue" and "GODL-India" in reason
    assert credit == ("Photo: Indian Space Research Organisation, GODL-India "
                      "(https://data.gov.in/sites/default/files/Gazette_Notification_OGDL.pdf), via Wikimedia Commons")


def test_godl_never_green_and_needs_owner():
    assert assign_label(C(license_raw="GODL-India"))[0] != "green"
    assert assign_label(C(owner="", license_raw="GODL-India"))[0] == "rejected"

from scripts.target_channels import excluded, icp_score, is_news, parse_iso_duration, region_for


def test_excludes_national_networks():
    assert excluded("NDTV India") and excluded("Aaj Tak") and excluded("ABP Majha") and excluded("Zee 24 Taas")
    assert excluded("TV9 Bharatvarsh") and excluded("News18 India")


def test_regional_arms_of_tv9_news18_allowed():
    assert not excluded("TV9 Kannada") and not excluded("News18 Kannada")


def test_icp_score_ideal_channel_is_100():
    score, why = icp_score("Kannada", True, 10, 500_000)
    assert score == 100 and any("daily" in w for w in why)


def test_icp_score_penalises_huge_and_hindi_and_non_news():
    assert icp_score("Hindi", True, 7, 50_000_000)[0] < icp_score("Tamil", True, 7, 500_000)[0]
    assert icp_score("Tamil", False, 7, 500_000)[0] < icp_score("Tamil", True, 7, 500_000)[0]


def test_news_detection_native_script():
    assert is_news("ಪಬ್ಲಿಕ್ ಸುದ್ದಿ") and is_news("Vartha Bharathi") and not is_news("Cooking with Amma")


def test_region_city_override():
    assert region_for("Telugu", "Hyderabad Local News") == "Telangana"
    assert region_for("Kannada", "Namma Channel") == "Karnataka"


def test_iso_duration():
    assert parse_iso_duration("PT59S") == 59 and parse_iso_duration("PT2M30S") == 150


def test_off_topic_channels_not_news():
    assert not is_news("DAR FOCUS Tech", "latest tech news")
    assert not is_news("Reel kathegalu", "Kannada Movie News & Reels Hub")
    assert is_news("NOJOR TV NEWS") and is_news("The Federal", "digital platform disseminating news")


def test_score_differentiates_size_and_news_strength():
    assert icp_score("Tamil", "title", 7, 500_000)[0] == 100
    assert icp_score("Tamil", "desc", 7, 500_000)[0] < 100
    assert icp_score("Tamil", "title", 7, 20_000)[0] < icp_score("Tamil", "title", 7, 200_000)[0]


def test_excludes_dd_times_weather():
    assert excluded("DD Tamil News") and excluded("Times Now Varthalu") and excluded("TAMIL WEATHER NEWS - தமிழ் வானிலை")
    assert not excluded("ADD News Telugu")


def test_hindi_regional_scores_higher():
    assert icp_score("Hindi", "title", 7, 200_000, regional=True)[0] == 100
    assert icp_score("Hindi", "title", 7, 200_000, regional=False)[0] == 90
    assert region_for("Hindi", "बिहार न्यूज़ लाइव") == "Bihar"


def test_political_and_india_tv_excluded():
    assert excluded("AIMIM TRP") and excluded("India TV Speed News") and not excluded("Daily Bihar News")

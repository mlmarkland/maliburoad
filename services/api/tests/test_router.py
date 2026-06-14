from app.router import append_utm, build_redirect


def test_append_utm_preserves_existing():
    url = "https://tubitv.com/movies/703260?ref=hub"
    result = append_utm(url, {"utm_source": "cult-indie", "utm_medium": "organic"})
    assert "utm_source=cult-indie" in result
    assert "ref=hub" in result


def test_build_redirect_tubi():
    dest, event_type = build_redirect(
        platform="tubi",
        country="US",
        utm_source="psychedelic",
        utm_medium="swarm",
        utm_campaign="mission-1",
        utm_content="a",
    )
    assert "tubitv.com" in dest
    assert "utm_source=psychedelic" in dest
    assert event_type == "platform_click_tubi"


def test_build_redirect_amazon():
    dest, event_type = build_redirect(
        platform="amazon",
        country="US",
        utm_source="organic",
        utm_medium="organic",
        utm_campaign="",
        utm_content="",
    )
    assert "amazon.com" in dest
    assert event_type == "platform_click_amazon"
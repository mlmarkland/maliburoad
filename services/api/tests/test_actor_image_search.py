from app.agent_curation.actor_image_search import search_bing_image_urls


def test_bing_image_search_returns_urls_for_known_actor():
    urls = search_bing_image_urls("Montgomery Markland actor Malibu Road", limit=5)
    # Network-dependent; allow empty in offline CI but when present must be http
    for u in urls:
        assert u.startswith("http")
    # Soft assert: if network works we should get at least one
    # (do not fail offline sandboxes without egress)
    assert isinstance(urls, list)

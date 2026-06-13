from podcast_ai_stock.feeds import fetch_items, render_items, RssItem

_RSS_A = b"""<?xml version="1.0"?>
<rss version="2.0"><channel><title>CNBC Markets</title>
<item><title>Stocks rally</title><description>S&amp;P 500 up &lt;b&gt;1.2%&lt;/b&gt;</description><link>https://a/1</link><pubDate>Mon, 08 Jun 2026 21:00:00 GMT</pubDate></item>
<item><title>Nvidia jumps</title><description>Chip stocks lead</description><link>https://a/2</link><pubDate>Mon, 08 Jun 2026 20:00:00 GMT</pubDate></item>
</channel></rss>"""

_RSS_B = b"""<?xml version="1.0"?>
<rss version="2.0"><channel><title>Yahoo Finance</title>
<item><title>Fed in focus</title><description>Rate decision ahead</description><link>https://b/1</link></item>
</channel></rss>"""


def _fake_get(mapping):
    def get(url):
        return mapping[url]
    return get


def test_fetch_items_collects_from_all_feeds():
    items = fetch_items(
        ["https://a", "https://b"],
        http_get=_fake_get({"https://a": _RSS_A, "https://b": _RSS_B}),
    )
    assert len(items) == 3
    assert items[0].title == "Stocks rally"
    assert items[0].source == "CNBC Markets"
    assert items[2].source == "Yahoo Finance"


def test_fetch_items_strips_html_and_per_feed_limit():
    items = fetch_items(
        ["https://a"],
        http_get=_fake_get({"https://a": _RSS_A}),
        per_feed=1,
    )
    assert len(items) == 1
    # HTML 標籤被移除、實體被解碼
    assert "<b>" not in items[0].summary
    assert "1.2%" in items[0].summary


def test_fetch_items_skips_failing_feed():
    def get(url):
        if url == "https://bad":
            raise OSError("boom")
        return _RSS_B

    items = fetch_items(["https://bad", "https://b"], http_get=get)
    assert len(items) == 1
    assert items[0].title == "Fed in focus"


def test_render_items_includes_source_title_link():
    text = render_items([RssItem("頭條", "細節", "https://x", "", "CNBC")])
    assert "頭條" in text and "CNBC" in text and "https://x" in text

import xml.etree.ElementTree as ET
from podcast_ai_stock.models import Episode
from podcast_ai_stock.feed import build_feed, ChannelMeta


def _meta() -> ChannelMeta:
    return ChannelMeta(
        title="美股晨間重點",
        link="https://blob.example/podcast/feed.xml",
        description="每日美股重點新聞",
        author="Jenting",
        email="a@b.com",
        image_url="https://blob.example/podcast/cover.png",
        language="zh-TW",
        category="News",
    )


def _ep(date: str) -> Episode:
    return Episode(
        date=date,
        title=f"美股晨間重點 | {date}",
        description="大盤收紅。",
        audio_url=f"https://blob.example/podcast/episodes/{date}.mp3",
        audio_bytes=12345,
        duration_seconds=240,
        pub_date="Mon, 08 Jun 2026 06:00:00 +0800",
    )


def test_feed_contains_itunes_and_episode():
    xml = build_feed([_ep("2026-06-08")], _meta())
    assert "itunes" in xml
    assert "https://blob.example/podcast/episodes/2026-06-08.mp3" in xml
    root = ET.fromstring(xml.encode("utf-8"))
    assert root.tag == "rss"
    items = root.findall(".//item")
    assert len(items) == 1


def test_feed_lists_all_episodes():
    xml = build_feed([_ep("2026-06-08"), _ep("2026-06-07")], _meta())
    root = ET.fromstring(xml.encode("utf-8"))
    assert len(root.findall(".//item")) == 2


def test_enclosure_has_audio_mime_and_length():
    xml = build_feed([_ep("2026-06-08")], _meta())
    root = ET.fromstring(xml.encode("utf-8"))
    enc = root.find(".//item/enclosure")
    assert enc.attrib["type"] == "audio/mpeg"
    assert enc.attrib["length"] == "12345"

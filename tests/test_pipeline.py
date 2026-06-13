import json
import pytest
from podcast_ai_stock.models import NewsScript, IndexQuote, NewsStory, Episode
from podcast_ai_stock.news import NewsError
from podcast_ai_stock.pipeline import run


class FakeStore:
    def __init__(self):
        self.mp3 = {}
        self.feed_xml = None
        self.index_html = None
        self.episodes = []

    def load_episodes(self):
        return list(self.episodes)

    def upload_index(self, html):
        self.index_html = html
        return "https://x/index.html"

    def upload_mp3(self, date, data):
        self.mp3[date] = data
        return f"https://x/episodes/{date}.mp3"

    def upsert_episode(self, ep):
        self.episodes = [e for e in self.episodes if e.date != ep.date] + [ep]
        self.episodes.sort(key=lambda e: e.date, reverse=True)
        return self.episodes

    def upload_feed(self, xml):
        self.feed_xml = xml
        return "https://x/feed.xml"


def _news() -> NewsScript:
    return NewsScript(
        date="2026-06-08", title="美股晨間重點 | 2026-06-08",
        summary="三大指數收紅。",
        indices=[IndexQuote("道瓊", "40000", "+1.2%")],
        stories=[NewsStory("頭條", "細節", "https://x")],
        script_text="各位早安。今天大盤收紅。",
    )


def _channel_meta_kwargs():
    return dict(author="Jenting", email="a@b.com",
               image_url="https://x/cover.png", podcast_title="美股晨間重點",
               public_base_url="https://x")


def test_run_publishes_episode_and_feed():
    store = FakeStore()
    ep = run(
        date="2026-06-08",
        news_context="1. [CNBC] 大盤收紅",
        news_client=lambda prompt: json.dumps(_news().to_dict(), ensure_ascii=False),
        synthesize_fn=lambda ssml: (b"\xff\xfbMP3", 240),
        voice="zh-TW-HsiaoChenNeural",
        store=store,
        **_channel_meta_kwargs(),
    )
    assert ep.date == "2026-06-08"
    assert ep.audio_url == "https://x/episodes/2026-06-08.mp3"
    assert ep.duration_seconds == 240
    assert store.mp3["2026-06-08"] == b"\xff\xfbMP3"
    assert "2026-06-08" in store.feed_xml
    assert store.index_html is not None and "2026-06-08" in store.index_html
    assert len(store.episodes) == 1
    # pub_date 由目標日推算為台灣時間 06:00,與執行當下無關
    assert ep.pub_date == "Mon, 08 Jun 2026 06:00:00 +0800"


def test_run_skips_when_market_closed():
    store = FakeStore()
    ep = run(
        date="2026-06-06",  # 週六
        news_context="(無交易資料)",
        news_client=lambda prompt: '{"market_closed": true}',
        synthesize_fn=lambda ssml: (b"x", 1),
        voice="zh-TW-HsiaoChenNeural",
        store=store,
        **_channel_meta_kwargs(),
    )
    assert ep is None
    assert store.mp3 == {}
    assert store.feed_xml is None
    assert store.episodes == []


def test_run_skips_if_session_already_published():
    store = FakeStore()
    calls = []
    # 先放一筆同日 episode
    store.upsert_episode(Episode("2026-06-08", "t", "d", "u", 1, 1, "p"))
    ep = run(
        date="2026-06-08",
        news_context="1. [CNBC] 大盤收紅",
        news_client=lambda prompt: calls.append(prompt) or "{}",
        synthesize_fn=lambda ssml: (b"x", 1),
        voice="v",
        store=store,
        **_channel_meta_kwargs(),
    )
    assert ep is None
    assert calls == []          # 沒呼叫 LLM
    assert store.mp3 == {}       # 沒重新上傳


def test_run_raises_on_empty_news_context():
    store = FakeStore()
    with pytest.raises(NewsError):
        run(
            date="2026-06-09",
            news_context="   ",  # 空白:RSS 抓不到東西
            news_client=lambda prompt: '{"market_closed": true}',
            synthesize_fn=lambda ssml: (b"x", 1),
            voice="zh-TW-HsiaoChenNeural",
            store=store,
            **_channel_meta_kwargs(),
        )
    assert store.mp3 == {}

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Callable
from email.utils import format_datetime

from podcast_ai_stock.models import Episode
from podcast_ai_stock.news import fetch_news, MarketClosed, NewsError
from podcast_ai_stock.script import build_ssml
from podcast_ai_stock.feed import build_feed, ChannelMeta
from podcast_ai_stock.webpage import build_index_html

_TPE = timezone(timedelta(hours=8))


def run(
    *,
    date: str,
    news_context: str,
    news_client: Callable[[str], str],
    synthesize_fn: Callable[[str], tuple[bytes, int]],
    voice: str,
    store,
    public_base_url: str,
    podcast_title: str,
    author: str,
    email: str,
    image_url: str,
) -> Episode | None:
    """跑完整 pipeline 並發布 date(最近一個美股交易日)那集。

    該交易日已發布過則回傳 None(週末/重跑不會重複產製)。date 由呼叫端
    以 trading.latest_session 決定,休市日的判斷在程式端完成,不問 LLM。
    """
    if any(e.date == date for e in store.load_episodes()):
        return None
    if not news_context.strip():
        raise NewsError("RSS 無任何新聞素材(可能來源被擋或網路問題),中止以免誤判為休市")
    try:
        news = fetch_news(date, news_context=news_context, client=news_client)
    except MarketClosed:
        return None

    ssml = build_ssml(news, voice=voice)
    mp3, duration = synthesize_fn(ssml)
    audio_url = store.upload_mp3(date, mp3)

    episode = Episode(
        date=date,
        title=news.title,
        description=news.summary,
        audio_url=audio_url,
        audio_bytes=len(mp3),
        duration_seconds=duration,
        pub_date=format_datetime(_publish_moment(date)),
    )
    episodes = store.upsert_episode(episode)

    base = public_base_url.rstrip("/")
    meta = ChannelMeta(
        title=podcast_title,
        link=f"{base}/feed.xml",
        description=podcast_title,
        author=author,
        email=email,
        image_url=image_url,
    )
    store.upload_feed(build_feed(episodes, meta))
    store.upload_index(build_index_html(episodes, podcast_title))
    return episode


def _publish_moment(date: str) -> datetime:
    """該集發布時刻:目標日台灣時間 06:00。"""
    day = datetime.strptime(date, "%Y-%m-%d")
    return day.replace(hour=6, minute=0, second=0, tzinfo=_TPE)

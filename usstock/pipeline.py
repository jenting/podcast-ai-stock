from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Callable
from email.utils import format_datetime

from usstock.models import Episode
from usstock.news import fetch_news, MarketClosed
from usstock.script import build_ssml
from usstock.feed import build_feed, ChannelMeta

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
    """跑完整 pipeline 並發布當集。美股休市日回傳 None,不上傳、不更新 feed。"""
    try:
        news = fetch_news(date, news_context=news_context, client=news_client)
    except MarketClosed:
        return None

    ssml = build_ssml(news, voice=voice)
    mp3, duration = synthesize_fn(ssml)
    audio_url = store.upload_mp3(date, mp3)

    episode = Episode(
        date=news.date,
        title=news.title,
        description=news.summary,
        audio_url=audio_url,
        audio_bytes=len(mp3),
        duration_seconds=duration,
        pub_date=format_datetime(_publish_moment(news.date)),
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
    return episode


def _publish_moment(date: str) -> datetime:
    """該集發布時刻:目標日台灣時間 06:00。"""
    day = datetime.strptime(date, "%Y-%m-%d")
    return day.replace(hour=6, minute=0, second=0, tzinfo=_TPE)

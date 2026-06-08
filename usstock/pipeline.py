from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Callable
from email.utils import format_datetime

from usstock.models import Episode
from usstock.news import fetch_news
from usstock.script import build_ssml
from usstock.feed import build_feed, ChannelMeta

_TPE = timezone(timedelta(hours=8))


def run(
    *,
    date: str,
    news_client: Callable[[str], str],
    synthesize_fn: Callable[[str], tuple[bytes, int]],
    voice: str,
    store,
    public_base_url: str,
    podcast_title: str,
    author: str,
    email: str,
    image_url: str,
    synth_factory=None,  # 保留給正式 wrapper;此處不用
) -> Episode:
    news = fetch_news(date, client=news_client)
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
        pub_date=format_datetime(datetime.now(tz=_TPE)),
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

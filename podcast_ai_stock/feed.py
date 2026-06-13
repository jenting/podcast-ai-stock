from __future__ import annotations

from dataclasses import dataclass
from feedgen.feed import FeedGenerator
from podcast_ai_stock.models import Episode


@dataclass(frozen=True)
class ChannelMeta:
    title: str
    link: str
    description: str
    author: str
    email: str
    image_url: str
    language: str = "zh-TW"
    category: str = "News"


def build_feed(episodes: list[Episode], meta: ChannelMeta) -> str:
    fg = FeedGenerator()
    fg.load_extension("podcast")
    fg.title(meta.title)
    fg.link(href=meta.link, rel="self")
    fg.description(meta.description)
    fg.language(meta.language)
    fg.author({"name": meta.author, "email": meta.email})
    fg.logo(meta.image_url)
    fg.podcast.itunes_author(meta.author)
    fg.podcast.itunes_owner(name=meta.author, email=meta.email)
    fg.podcast.itunes_image(meta.image_url)
    fg.podcast.itunes_category(meta.category)
    fg.podcast.itunes_explicit("no")

    for ep in episodes:  # 新到舊
        fe = fg.add_entry()
        fe.id(ep.audio_url)
        fe.title(ep.title)
        fe.description(ep.description)
        fe.pubDate(ep.pub_date)
        fe.enclosure(ep.audio_url, str(ep.audio_bytes), "audio/mpeg")
        fe.podcast.itunes_duration(_fmt_duration(ep.duration_seconds))

    return fg.rss_str(pretty=True).decode("utf-8")


def _fmt_duration(seconds: int) -> str:
    m, s = divmod(seconds, 60)
    return f"{m:02d}:{s:02d}"

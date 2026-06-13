from __future__ import annotations

import argparse
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from podcast_ai_stock.config import Settings
from podcast_ai_stock.storage import BlobStore
from podcast_ai_stock.news import make_azure_openai_client
from podcast_ai_stock.tts import synthesize, make_azure_synth_factory, azure_reason_ok
from podcast_ai_stock import feeds, trading
from podcast_ai_stock.pipeline import run


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="手動執行美股晨間 podcast pipeline")
    default_date = trading.latest_session(datetime.now(ZoneInfo("America/New_York"))).isoformat()
    parser.add_argument("--date", default=default_date, help="目標日期(最近美股交易日)YYYY-MM-DD")
    parser.add_argument("--dry-run", action="store_true", help="不上傳,僅本地輸出 mp3/feed")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO)
    settings = Settings.from_env()
    factory = make_azure_synth_factory(settings.speech_key, settings.speech_region, settings.speech_voice)
    reason_ok = azure_reason_ok()

    if args.dry_run:
        store = _LocalStore(settings.public_base_url)
    else:
        store = BlobStore.from_connection_string(
            settings.blob_connection_string, settings.blob_container, settings.public_base_url
        )

    items = feeds.fetch_items(list(settings.rss_feeds), http_get=feeds.default_http_get)
    logging.info("RSS 抓到 %s 則", len(items))
    news_context = feeds.render_items(items)

    ep = run(
        date=args.date,
        news_context=news_context,
        news_client=make_azure_openai_client(settings),
        synthesize_fn=lambda ssml: synthesize(ssml, reason_ok=reason_ok, synth_factory=factory),
        voice=settings.speech_voice,
        store=store,
        public_base_url=settings.public_base_url,
        podcast_title=settings.podcast_title,
        author=settings.podcast_author,
        email=settings.podcast_email,
        image_url=f"{settings.public_base_url}/cover.png",
    )
    if ep is None:
        logging.info("美股休市,%s 未產集", args.date)
    else:
        logging.info("完成:%s", ep.title)


class _LocalStore:
    """dry-run 用:寫到本地 out/,不打 Azure。"""

    def __init__(self, public_base_url: str):
        import os
        self._base = public_base_url.rstrip("/")
        os.makedirs("out/episodes", exist_ok=True)
        self._episodes: list = []

    def load_episodes(self):
        return list(self._episodes)

    def upload_mp3(self, date, data):
        path = f"out/episodes/{date}.mp3"
        with open(path, "wb") as f:
            f.write(data)
        return f"{self._base}/episodes/{date}.mp3"

    def upsert_episode(self, ep):
        self._episodes = [e for e in self._episodes if e.date != ep.date] + [ep]
        self._episodes.sort(key=lambda e: e.date, reverse=True)
        return self._episodes

    def upload_feed(self, xml):
        with open("out/feed.xml", "w", encoding="utf-8") as f:
            f.write(xml)
        return "out/feed.xml"

    def upload_index(self, html):
        with open("out/index.html", "w", encoding="utf-8") as f:
            f.write(html)
        return "out/index.html"


if __name__ == "__main__":
    main()

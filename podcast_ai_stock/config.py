# podcast_ai_stock/config.py
from __future__ import annotations

import os
from dataclasses import dataclass

_DEFAULT_RSS_FEEDS = [
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
    "https://finance.yahoo.com/news/rssindex",
]

_DEFAULTS = {
    "SPEECH_VOICE": "zh-TW-HsiaoChenNeural",
    "PODCAST_TITLE": "美股晨間重點",
    "RSS_FEEDS": "\n".join(_DEFAULT_RSS_FEEDS),
}


@dataclass(frozen=True)
class Settings:
    openai_endpoint: str
    openai_api_key: str
    openai_deployment: str
    rss_feeds: tuple[str, ...]
    speech_key: str
    speech_region: str
    speech_voice: str
    blob_connection_string: str
    blob_container: str
    public_base_url: str
    podcast_title: str
    podcast_author: str
    podcast_email: str

    @classmethod
    def from_env(cls, env: dict | None = None) -> "Settings":
        e = dict(os.environ if env is None else env)

        def get(key: str) -> str:
            if key in e:
                return e[key]
            if key in _DEFAULTS:
                return _DEFAULTS[key]
            raise KeyError(f"缺少必要環境變數:{key}")

        return cls(
            openai_endpoint=get("AZURE_OPENAI_ENDPOINT"),
            openai_api_key=get("AZURE_OPENAI_API_KEY"),
            openai_deployment=get("AZURE_OPENAI_DEPLOYMENT"),
            rss_feeds=_parse_feeds(get("RSS_FEEDS")),
            speech_key=get("SPEECH_KEY"),
            speech_region=get("SPEECH_REGION"),
            speech_voice=get("SPEECH_VOICE"),
            blob_connection_string=get("BLOB_CONNECTION_STRING"),
            blob_container=get("BLOB_CONTAINER"),
            public_base_url=get("PUBLIC_BASE_URL").rstrip("/"),
            podcast_title=get("PODCAST_TITLE"),
            podcast_author=get("PODCAST_AUTHOR"),
            podcast_email=get("PODCAST_EMAIL"),
        )


def _parse_feeds(raw: str) -> tuple[str, ...]:
    """RSS_FEEDS 以換行或逗號分隔。"""
    parts = [p.strip() for p in raw.replace(",", "\n").splitlines()]
    return tuple(p for p in parts if p)

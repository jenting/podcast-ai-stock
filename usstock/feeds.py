from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

import feedparser

HttpGet = Callable[[str], bytes]

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class RssItem:
    title: str
    summary: str
    link: str
    published: str
    source: str


def fetch_items(urls: list[str], *, http_get: HttpGet, per_feed: int = 10) -> list[RssItem]:
    """抓多個 RSS feed,各取前 per_feed 則。單一 feed 失敗不影響其他。"""
    items: list[RssItem] = []
    for url in urls:
        try:
            raw = http_get(url)
        except Exception:
            continue
        parsed = feedparser.parse(raw)
        source = parsed.feed.get("title", url) if getattr(parsed, "feed", None) else url
        for entry in parsed.entries[:per_feed]:
            items.append(
                RssItem(
                    title=_clean(entry.get("title", "")),
                    summary=_clean(entry.get("summary", "")),
                    link=entry.get("link", ""),
                    published=entry.get("published", ""),
                    source=source,
                )
            )
    return items


def render_items(items: list[RssItem]) -> str:
    """把 RSS 條目整理成餵給 LLM 的純文字清單。"""
    lines: list[str] = []
    for i, it in enumerate(items, 1):
        line = f"{i}. [{it.source}] {it.title}"
        if it.summary:
            line += f" — {it.summary}"
        if it.link:
            line += f" (來源:{it.link})"
        lines.append(line)
    return "\n".join(lines)


_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
    "Accept-Language": "en-US,en;q=0.9",
}


def default_http_get(url: str, *, timeout: int = 20) -> bytes:
    """正式環境用:以瀏覽器 headers 抓取 RSS 原始位元組;gzip 內容自動解壓。"""
    import gzip
    from urllib.request import Request, urlopen

    req = Request(url, headers=_BROWSER_HEADERS)
    with urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if data[:2] == b"\x1f\x8b":  # gzip magic(常見於封存的 RSS)
        data = gzip.decompress(data)
    return data


def _clean(text: str) -> str:
    return _WS_RE.sub(" ", _TAG_RE.sub(" ", text)).strip()

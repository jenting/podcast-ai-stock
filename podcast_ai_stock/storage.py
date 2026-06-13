from __future__ import annotations

import json
from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import ContentSettings, ContainerClient
from podcast_ai_stock.models import Episode

_EPISODES_BLOB = "episodes.json"
_FEED_BLOB = "feed.xml"
_INDEX_BLOB = "index.html"


class BlobStore:
    def __init__(self, container_client: ContainerClient, public_base_url: str):
        self._c = container_client
        self._base = public_base_url.rstrip("/")

    @classmethod
    def from_connection_string(cls, conn: str, container: str, public_base_url: str) -> "BlobStore":
        cc = ContainerClient.from_connection_string(conn, container)
        return cls(cc, public_base_url)

    def upload_mp3(self, date: str, data: bytes) -> str:
        name = f"episodes/{date}.mp3"
        self._upload(name, data, "audio/mpeg")
        return f"{self._base}/{name}"

    def upload_feed(self, xml: str) -> str:
        self._upload(_FEED_BLOB, xml, "application/rss+xml")
        return f"{self._base}/{_FEED_BLOB}"

    def upload_index(self, html: str) -> str:
        self._upload(_INDEX_BLOB, html, "text/html; charset=utf-8")
        return f"{self._base}/{_INDEX_BLOB}"

    def load_episodes(self) -> list[Episode]:
        raw = self._download(_EPISODES_BLOB)
        if raw is None:
            return []
        return [Episode.from_dict(d) for d in json.loads(raw)]

    def upsert_episode(self, episode: Episode) -> list[Episode]:
        eps = [e for e in self.load_episodes() if e.date != episode.date]
        eps.append(episode)
        eps.sort(key=lambda e: e.date, reverse=True)  # 新到舊
        self._upload(_EPISODES_BLOB, json.dumps([e.to_dict() for e in eps], ensure_ascii=False), "application/json")
        return eps

    def _upload(self, name: str, data, content_type: str) -> None:
        self._c.get_blob_client(name).upload_blob(
            data, overwrite=True, content_settings=ContentSettings(content_type=content_type)
        )

    def _download(self, name: str) -> str | None:
        try:
            data = self._c.get_blob_client(name).download_blob().readall()
        except ResourceNotFoundError:
            return None
        return data.decode("utf-8") if isinstance(data, (bytes, bytearray)) else data

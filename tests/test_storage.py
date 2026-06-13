import json
import pytest
from podcast_ai_stock.models import Episode
from podcast_ai_stock.storage import BlobStore


class FakeBlobClient:
    def __init__(self, store, name):
        self.store = store
        self.name = name

    def upload_blob(self, data, overwrite=False, content_settings=None):
        self.store.blobs[self.name] = data.encode() if isinstance(data, str) else bytes(data)
        self.store.content_types[self.name] = getattr(content_settings, "content_type", None)

    def download_blob(self):
        if self.name not in self.store.blobs:
            from azure.core.exceptions import ResourceNotFoundError
            raise ResourceNotFoundError(self.name)
        data = self.store.blobs[self.name]
        return _Downloader(data)


class _Downloader:
    def __init__(self, data):
        self._data = data

    def readall(self):
        return self._data


class FakeContainerClient:
    def __init__(self):
        self.blobs = {}
        self.content_types = {}

    def get_blob_client(self, name):
        return FakeBlobClient(self, name)


def _ep(date="2026-06-08") -> Episode:
    return Episode(date, "t", "d", f"https://x/{date}.mp3", 10, 240, "pub")


def test_upload_mp3_sets_content_type():
    c = FakeContainerClient()
    store = BlobStore(c, public_base_url="https://x")
    url = store.upload_mp3("2026-06-08", b"\xff\xfbMP3")
    assert url == "https://x/episodes/2026-06-08.mp3"
    assert c.content_types["episodes/2026-06-08.mp3"] == "audio/mpeg"


def test_episodes_roundtrip_and_upsert():
    c = FakeContainerClient()
    store = BlobStore(c, public_base_url="https://x")
    assert store.load_episodes() == []          # 不存在時回空清單
    store.upsert_episode(_ep("2026-06-07"))
    store.upsert_episode(_ep("2026-06-08"))
    store.upsert_episode(_ep("2026-06-08"))     # 同日覆蓋
    eps = store.load_episodes()
    assert [e.date for e in eps] == ["2026-06-08", "2026-06-07"]  # 新到舊


def test_upload_feed_sets_xml_content_type():
    c = FakeContainerClient()
    store = BlobStore(c, public_base_url="https://x")
    store.upload_feed("<rss/>")
    assert c.content_types["feed.xml"] == "application/rss+xml"


def test_upload_index_sets_html_content_type():
    c = FakeContainerClient()
    store = BlobStore(c, public_base_url="https://x")
    url = store.upload_index("<html></html>")
    assert url == "https://x/index.html"
    assert c.content_types["index.html"] == "text/html; charset=utf-8"

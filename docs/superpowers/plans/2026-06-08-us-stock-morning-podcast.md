# 每日美股晨間 Podcast Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建一條 Python pipeline,每日台灣時間 06:00 自動抓美股重點新聞、摘要成繁中播報稿、轉語音 MP3、上傳 Azure Blob 並更新 Apple Podcasts 相容的 RSS feed。

**Architecture:** 純函式 + 薄 adapter 的分層設計。`news/script/feed` 為純邏輯(易測),`tts/storage` 為 Azure SDK 薄包裝(以注入方式可測),`pipeline` 串接全程,`function_app` 為 Azure Functions Timer 進入點,`cli` 供本地手動執行。共用資料型別集中於 `models.py`。

**Tech Stack:** Python 3.11、Azure Functions(Python v2 model)、Azure OpenAI(openai SDK)+ Grounding with Bing Search、Azure Speech(azure-cognitiveservices-speech)、Azure Blob(azure-storage-blob)、feedgen、pytest + pytest-mock。

---

## 檔案結構

```
usstock/
  function_app.py            # Azure Functions timer 進入點(薄,呼叫 pipeline.run)
  usstock/
    __init__.py
    models.py                # 共用 dataclass:NewsStory, IndexQuote, NewsScript, Episode
    config.py                # Settings:從環境變數讀設定
    news.py                  # fetch_news():Azure OpenAI + Bing → NewsScript
    script.py                # build_ssml(NewsScript) → SSML 字串
    tts.py                   # synthesize(ssml) → (mp3_bytes, duration_seconds)
    storage.py               # Blob 包裝:上傳 mp3/feed/cover、讀寫 episodes.json
    feed.py                  # build_feed(episodes, channel) → RSS XML 字串
    pipeline.py              # run():串接 news→script→tts→storage→feed
    cli.py                   # 本地手動執行 / dry-run
  assets/cover.png           # 頻道封面圖(1400×1400 以上)
  tests/
    test_models.py
    test_config.py
    test_script.py
    test_feed.py
    test_storage.py
    test_tts.py
    test_news.py
    test_pipeline.py
  pyproject.toml
  host.json
  local.settings.json.example
  README.md
```

每個模組單一職責;`models.py` 集中共用型別避免循環相依。

---

### Task 1: 專案骨架與 pytest

**Files:**
- Create: `pyproject.toml`
- Create: `usstock/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/test_smoke.py`

- [ ] **Step 1: 建立 pyproject.toml**

```toml
[project]
name = "usstock"
version = "0.1.0"
description = "每日美股晨間 Podcast pipeline"
requires-python = ">=3.11"
dependencies = [
    "azure-functions>=1.18",
    "openai>=1.40",
    "azure-cognitiveservices-speech>=1.38",
    "azure-storage-blob>=12.20",
    "feedgen>=1.0",
    "python-dateutil>=2.9",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-mock>=3.14"]

[tool.pytest.ini_options]
testpaths = ["tests"]

[tool.setuptools.packages.find]
include = ["usstock*"]
```

- [ ] **Step 2: 建立空套件檔**

`usstock/__init__.py` 與 `tests/__init__.py` 皆為空檔(內容:一行註解 `# usstock package` / `# tests`)。

- [ ] **Step 3: 寫 smoke test**

```python
# tests/test_smoke.py
import usstock


def test_package_importable():
    assert usstock is not None
```

- [ ] **Step 4: 建立 venv 並安裝**

Run: `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`
Expected: 安裝成功,結尾 `Successfully installed ... usstock-0.1.0`

- [ ] **Step 5: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_smoke.py -v`
Expected: PASS (1 passed)

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml usstock/__init__.py tests/__init__.py tests/test_smoke.py
git commit -m "chore: 專案骨架與 pytest 設定"
```

---

### Task 2: 共用資料型別 models.py

**Files:**
- Create: `usstock/models.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: 寫失敗測試**

```python
# tests/test_models.py
from usstock.models import IndexQuote, NewsStory, NewsScript, Episode


def test_newsscript_roundtrip():
    s = NewsScript(
        date="2026-06-08",
        title="美股晨間重點 | 2026-06-08",
        summary="大盤收紅。",
        indices=[IndexQuote(name="道瓊", close="40000", change_pct="+1.2%")],
        stories=[NewsStory(headline="頭條", detail="細節", source_url="https://x")],
        script_text="各位早安,以下是今天的美股重點。",
    )
    d = s.to_dict()
    again = NewsScript.from_dict(d)
    assert again == s
    assert d["indices"][0]["name"] == "道瓊"


def test_episode_roundtrip():
    e = Episode(
        date="2026-06-08",
        title="美股晨間重點 | 2026-06-08",
        description="大盤收紅。",
        audio_url="https://blob/episodes/2026-06-08.mp3",
        audio_bytes=12345,
        duration_seconds=240,
        pub_date="Mon, 08 Jun 2026 06:00:00 +0800",
    )
    assert Episode.from_dict(e.to_dict()) == e
```

- [ ] **Step 2: 跑測試確認失敗**

Run: `.venv/bin/pytest tests/test_models.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'usstock.models'`

- [ ] **Step 3: 實作 models.py**

```python
# usstock/models.py
from __future__ import annotations

from dataclasses import dataclass, asdict, field


@dataclass(frozen=True)
class IndexQuote:
    name: str
    close: str
    change_pct: str


@dataclass(frozen=True)
class NewsStory:
    headline: str
    detail: str
    source_url: str


@dataclass(frozen=True)
class NewsScript:
    date: str
    title: str
    summary: str
    indices: list[IndexQuote] = field(default_factory=list)
    stories: list[NewsStory] = field(default_factory=list)
    script_text: str = ""

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "title": self.title,
            "summary": self.summary,
            "indices": [asdict(i) for i in self.indices],
            "stories": [asdict(s) for s in self.stories],
            "script_text": self.script_text,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "NewsScript":
        return cls(
            date=d["date"],
            title=d["title"],
            summary=d["summary"],
            indices=[IndexQuote(**i) for i in d.get("indices", [])],
            stories=[NewsStory(**s) for s in d.get("stories", [])],
            script_text=d.get("script_text", ""),
        )


@dataclass(frozen=True)
class Episode:
    date: str
    title: str
    description: str
    audio_url: str
    audio_bytes: int
    duration_seconds: int
    pub_date: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Episode":
        return cls(**d)
```

- [ ] **Step 4: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_models.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add usstock/models.py tests/test_models.py
git commit -m "feat: 共用資料型別 models"
```

---

### Task 3: 設定 config.py

**Files:**
- Create: `usstock/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: 寫失敗測試**

```python
# tests/test_config.py
import pytest
from usstock.config import Settings


def _env() -> dict:
    return {
        "AZURE_OPENAI_ENDPOINT": "https://oai.example/",
        "AZURE_OPENAI_API_KEY": "k1",
        "AZURE_OPENAI_DEPLOYMENT": "gpt-4o",
        "BING_CONNECTION_ID": "bing-conn",
        "SPEECH_KEY": "sk",
        "SPEECH_REGION": "eastus",
        "SPEECH_VOICE": "zh-TW-HsiaoChenNeural",
        "BLOB_CONNECTION_STRING": "DefaultEndpointsProtocol=https;...",
        "BLOB_CONTAINER": "podcast",
        "PUBLIC_BASE_URL": "https://blob.example/podcast",
        "PODCAST_TITLE": "美股晨間重點",
        "PODCAST_AUTHOR": "Jenting",
        "PODCAST_EMAIL": "a@b.com",
    }


def test_from_env_reads_all_fields():
    s = Settings.from_env(_env())
    assert s.openai_deployment == "gpt-4o"
    assert s.speech_voice == "zh-TW-HsiaoChenNeural"
    assert s.public_base_url == "https://blob.example/podcast"


def test_from_env_missing_required_raises():
    env = _env()
    del env["SPEECH_KEY"]
    with pytest.raises(KeyError):
        Settings.from_env(env)


def test_defaults_applied():
    env = _env()
    del env["SPEECH_VOICE"]
    s = Settings.from_env(env)
    assert s.speech_voice == "zh-TW-HsiaoChenNeural"
```

- [ ] **Step 2: 跑測試確認失敗**

Run: `.venv/bin/pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'usstock.config'`

- [ ] **Step 3: 實作 config.py**

```python
# usstock/config.py
from __future__ import annotations

import os
from dataclasses import dataclass

_DEFAULTS = {
    "SPEECH_VOICE": "zh-TW-HsiaoChenNeural",
    "PODCAST_TITLE": "美股晨間重點",
}


@dataclass(frozen=True)
class Settings:
    openai_endpoint: str
    openai_api_key: str
    openai_deployment: str
    bing_connection_id: str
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
            bing_connection_id=get("BING_CONNECTION_ID"),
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
```

- [ ] **Step 4: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_config.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add usstock/config.py tests/test_config.py
git commit -m "feat: 環境變數設定 Settings"
```

---

### Task 4: 播報稿轉 SSML script.py

**Files:**
- Create: `usstock/script.py`
- Test: `tests/test_script.py`

說明:Azure Speech 吃 SSML。本模組把 `NewsScript.script_text` 包成合法 SSML:設定語音、在句號/分號後加停頓、轉義 XML 特殊字元。中英混讀由神經語音自動處理,不需逐字標註。

- [ ] **Step 1: 寫失敗測試**

```python
# tests/test_script.py
import xml.etree.ElementTree as ET
from usstock.models import NewsScript
from usstock.script import build_ssml


def _script(text: str) -> NewsScript:
    return NewsScript(date="2026-06-08", title="t", summary="s", script_text=text)


def test_ssml_is_valid_xml_with_voice():
    ssml = build_ssml(_script("早安。今天大盤收紅。"), voice="zh-TW-HsiaoChenNeural")
    root = ET.fromstring(ssml)
    assert root.tag.endswith("speak")
    voice = root.find("{http://www.w3.org/2001/10/synthesis}voice")
    assert voice is not None
    assert voice.attrib["name"] == "zh-TW-HsiaoChenNeural"


def test_special_chars_escaped():
    ssml = build_ssml(_script("營收 > 預期 & 股價上漲"), voice="v")
    assert "&gt;" in ssml and "&amp;" in ssml
    ET.fromstring(ssml)  # 不應拋例外


def test_sentence_breaks_inserted():
    ssml = build_ssml(_script("第一句。第二句。"), voice="v")
    assert ssml.count("<break") >= 2
```

- [ ] **Step 2: 跑測試確認失敗**

Run: `.venv/bin/pytest tests/test_script.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'usstock.script'`

- [ ] **Step 3: 實作 script.py**

```python
# usstock/script.py
from __future__ import annotations

from xml.sax.saxutils import escape
from usstock.models import NewsScript

_SSML_NS = "http://www.w3.org/2001/10/synthesis"
_BREAK = '<break time="400ms"/>'


def build_ssml(script: NewsScript, voice: str, lang: str = "zh-TW") -> str:
    body_parts: list[str] = []
    for raw in _split_sentences(script.script_text):
        sentence = raw.strip()
        if not sentence:
            continue
        body_parts.append(escape(sentence) + _BREAK)
    body = "".join(body_parts)
    return (
        f'<speak version="1.0" xmlns="{_SSML_NS}" xml:lang="{lang}">'
        f'<voice name="{escape(voice)}">{body}</voice>'
        f"</speak>"
    )


def _split_sentences(text: str) -> list[str]:
    out: list[str] = []
    buf = ""
    for ch in text:
        buf += ch
        if ch in "。!?！?；;":
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return out
```

- [ ] **Step 4: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_script.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add usstock/script.py tests/test_script.py
git commit -m "feat: 播報稿轉 SSML"
```

---

### Task 5: RSS feed 產生 feed.py

**Files:**
- Create: `usstock/feed.py`
- Test: `tests/test_feed.py`

說明:用 feedgen 的 podcast 擴充產出 Apple Podcasts 相容 RSS。輸入 episode 清單(新到舊)與頻道 metadata。

- [ ] **Step 1: 寫失敗測試**

```python
# tests/test_feed.py
import xml.etree.ElementTree as ET
from usstock.models import Episode
from usstock.feed import build_feed, ChannelMeta


def _meta() -> ChannelMeta:
    return ChannelMeta(
        title="美股晨間重點",
        link="https://blob.example/podcast/feed.xml",
        description="每日美股重點新聞",
        author="Jenting",
        email="a@b.com",
        image_url="https://blob.example/podcast/cover.png",
        language="zh-TW",
        category="News",
    )


def _ep(date: str) -> Episode:
    return Episode(
        date=date,
        title=f"美股晨間重點 | {date}",
        description="大盤收紅。",
        audio_url=f"https://blob.example/podcast/episodes/{date}.mp3",
        audio_bytes=12345,
        duration_seconds=240,
        pub_date="Mon, 08 Jun 2026 06:00:00 +0800",
    )


def test_feed_contains_itunes_and_episode():
    xml = build_feed([_ep("2026-06-08")], _meta())
    assert "itunes" in xml
    assert "https://blob.example/podcast/episodes/2026-06-08.mp3" in xml
    root = ET.fromstring(xml.encode("utf-8"))
    assert root.tag == "rss"
    items = root.findall(".//item")
    assert len(items) == 1


def test_feed_lists_all_episodes():
    xml = build_feed([_ep("2026-06-08"), _ep("2026-06-07")], _meta())
    root = ET.fromstring(xml.encode("utf-8"))
    assert len(root.findall(".//item")) == 2


def test_enclosure_has_audio_mime_and_length():
    xml = build_feed([_ep("2026-06-08")], _meta())
    root = ET.fromstring(xml.encode("utf-8"))
    enc = root.find(".//item/enclosure")
    assert enc.attrib["type"] == "audio/mpeg"
    assert enc.attrib["length"] == "12345"
```

- [ ] **Step 2: 跑測試確認失敗**

Run: `.venv/bin/pytest tests/test_feed.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'usstock.feed'`

- [ ] **Step 3: 實作 feed.py**

```python
# usstock/feed.py
from __future__ import annotations

from dataclasses import dataclass
from feedgen.feed import FeedGenerator
from usstock.models import Episode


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
```

- [ ] **Step 4: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_feed.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add usstock/feed.py tests/test_feed.py
git commit -m "feat: Apple Podcasts 相容 RSS feed 產生"
```

---

### Task 6: Blob 儲存 storage.py

**Files:**
- Create: `usstock/storage.py`
- Test: `tests/test_storage.py`

說明:包裝 azure-storage-blob。建構子注入 `ContainerClient`(測試用 fake),不在單元測試打真實 Azure。負責:上傳 mp3、上傳 feed.xml、讀寫 `episodes.json`。

- [ ] **Step 1: 寫失敗測試**

```python
# tests/test_storage.py
import json
import pytest
from usstock.models import Episode
from usstock.storage import BlobStore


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
```

- [ ] **Step 2: 跑測試確認失敗**

Run: `.venv/bin/pytest tests/test_storage.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'usstock.storage'`

- [ ] **Step 3: 實作 storage.py**

```python
# usstock/storage.py
from __future__ import annotations

import json
from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import ContentSettings, ContainerClient
from usstock.models import Episode

_EPISODES_BLOB = "episodes.json"
_FEED_BLOB = "feed.xml"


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
```

- [ ] **Step 4: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_storage.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add usstock/storage.py tests/test_storage.py
git commit -m "feat: Azure Blob 儲存與 episodes.json 管理"
```

---

### Task 7: 文字轉語音 tts.py

**Files:**
- Create: `usstock/tts.py`
- Test: `tests/test_tts.py`

說明:包裝 azure-cognitiveservices-speech。以注入的 synthesizer factory 讓單元測試不打真實 API。回傳 `(mp3_bytes, duration_seconds)`。

- [ ] **Step 1: 寫失敗測試**

```python
# tests/test_tts.py
import pytest
from usstock.tts import synthesize, TTSError


class FakeResult:
    def __init__(self, reason, audio=b"", duration_ticks=0, details=""):
        self.reason = reason
        self.audio_data = audio
        self.audio_duration = _Dur(duration_ticks)
        self.error_details = details


class _Dur:
    def __init__(self, ticks):
        # azure 的 audio_duration 是 timedelta;這裡用 total_seconds 模擬
        self._ticks = ticks

    def total_seconds(self):
        return self._ticks


class FakeSynth:
    def __init__(self, result):
        self._result = result

    def speak_ssml_async(self, ssml):
        return _FakeFuture(self._result)


class _FakeFuture:
    def __init__(self, result):
        self._result = result

    def get(self):
        return self._result


def test_synthesize_returns_bytes_and_duration():
    result = FakeResult(reason="ok", audio=b"\xff\xfbDATA", duration_ticks=240.0)
    mp3, dur = synthesize(
        "<speak/>", reason_ok="ok",
        synth_factory=lambda: FakeSynth(result),
    )
    assert mp3 == b"\xff\xfbDATA"
    assert dur == 240


def test_synthesize_raises_on_failure():
    result = FakeResult(reason="canceled", details="boom")
    with pytest.raises(TTSError) as e:
        synthesize("<speak/>", reason_ok="ok", synth_factory=lambda: FakeSynth(result))
    assert "boom" in str(e.value)
```

- [ ] **Step 2: 跑測試確認失敗**

Run: `.venv/bin/pytest tests/test_tts.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'usstock.tts'`

- [ ] **Step 3: 實作 tts.py**

```python
# usstock/tts.py
from __future__ import annotations

from typing import Callable


class TTSError(Exception):
    pass


def synthesize(ssml: str, *, reason_ok, synth_factory: Callable) -> tuple[bytes, int]:
    """合成 SSML 為 MP3。synth_factory() 回傳具 speak_ssml_async 的物件。

    reason_ok 為視為成功的 ResultReason(正式呼叫時傳入
    speechsdk.ResultReason.SynthesizingAudioCompleted)。
    """
    synth = synth_factory()
    result = synth.speak_ssml_async(ssml).get()
    if result.reason != reason_ok:
        raise TTSError(f"TTS 失敗:{getattr(result, 'error_details', '') or result.reason}")
    duration = int(round(result.audio_duration.total_seconds()))
    return bytes(result.audio_data), duration


def make_azure_synth_factory(speech_key: str, region: str, voice: str) -> Callable:
    """正式環境使用:回傳建立 Azure SpeechSynthesizer 的 factory。

    匯入延遲到呼叫時,讓單元測試免裝 SDK 也能跑。
    """
    import azure.cognitiveservices.speech as speechsdk

    def factory():
        cfg = speechsdk.SpeechConfig(subscription=speech_key, region=region)
        cfg.speech_synthesis_voice_name = voice
        cfg.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Audio24Khz48KBitRateMonoMp3
        )
        # 不寫檔,輸出到記憶體
        return speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)

    return factory


def azure_reason_ok():
    import azure.cognitiveservices.speech as speechsdk
    return speechsdk.ResultReason.SynthesizingAudioCompleted
```

- [ ] **Step 4: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_tts.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add usstock/tts.py tests/test_tts.py
git commit -m "feat: Azure Speech 文字轉語音"
```

---

### Task 8: 抓新聞與摘要 news.py

**Files:**
- Create: `usstock/news.py`
- Test: `tests/test_news.py`

說明:本模組分兩層。**純邏輯**(可測):組 prompt、解析模型回傳 JSON 為 `NewsScript`。**adapter**(正式用):呼叫 Azure OpenAI + Grounding with Bing Search。單元測試注入 fake client(回傳 JSON 字串),驗證 prompt 內容與解析。

> 註:Azure OpenAI + Bing grounding 的實際 API 形態(Responses API web search tool 或 AI Agent Service Bing 工具)需在執行時對照當前 Azure 文件驗證——已於 spec「待釐清細節」標記。本任務 adapter 為最佳實作,單元測試只涵蓋純邏輯。

- [ ] **Step 1: 寫失敗測試**

```python
# tests/test_news.py
import json
import pytest
from usstock.models import NewsScript
from usstock.news import build_prompt, parse_response, fetch_news, NewsError


def _valid_json() -> str:
    return json.dumps({
        "date": "2026-06-08",
        "title": "美股晨間重點 | 2026-06-08",
        "summary": "三大指數收紅。",
        "indices": [{"name": "道瓊", "close": "40000", "change_pct": "+1.2%"}],
        "stories": [{"headline": "頭條", "detail": "細節", "source_url": "https://x"}],
        "script_text": "各位早安,以下是今天的美股重點。",
    }, ensure_ascii=False)


def test_build_prompt_mentions_date_and_constraints():
    p = build_prompt("2026-06-08")
    assert "2026-06-08" in p
    assert "繁體中文" in p
    assert "JSON" in p


def test_parse_response_returns_newsscript():
    s = parse_response(_valid_json())
    assert isinstance(s, NewsScript)
    assert s.date == "2026-06-08"
    assert s.indices[0].name == "道瓊"


def test_parse_response_strips_code_fence():
    fenced = "```json\n" + _valid_json() + "\n```"
    s = parse_response(fenced)
    assert s.title.startswith("美股晨間重點")


def test_parse_response_invalid_raises():
    with pytest.raises(NewsError):
        parse_response("not json")


def test_fetch_news_uses_injected_client():
    captured = {}

    def fake_client(prompt: str) -> str:
        captured["prompt"] = prompt
        return _valid_json()

    s = fetch_news("2026-06-08", client=fake_client)
    assert "2026-06-08" in captured["prompt"]
    assert s.summary == "三大指數收紅。"
```

- [ ] **Step 2: 跑測試確認失敗**

Run: `.venv/bin/pytest tests/test_news.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'usstock.news'`

- [ ] **Step 3: 實作 news.py**

```python
# usstock/news.py
from __future__ import annotations

import json
from typing import Callable
from usstock.models import NewsScript

ClientFn = Callable[[str], str]  # prompt -> JSON 字串


class NewsError(Exception):
    pass


def build_prompt(date: str) -> str:
    return (
        f"你是美股財經編輯。請用網路搜尋查出 {date}(前一個美股交易日)"
        "收盤後的美股重點,並輸出一段 3-5 分鐘的繁體中文晨間 podcast 播報稿。\n"
        "要求:\n"
        "1. 涵蓋道瓊、標普 500、那斯達克三大指數收盤與漲跌幅。\n"
        "2. 挑選 3-5 則當日最重要新聞,每則附來源 URL。\n"
        "3. 公司名與專有術語可保留英文。\n"
        "4. 僅輸出 JSON(不要額外文字、不要 markdown 圍欄),格式如下:\n"
        '{\n'
        '  "date": "YYYY-MM-DD",\n'
        '  "title": "美股晨間重點 | YYYY-MM-DD",\n'
        '  "summary": "一句話摘要",\n'
        '  "indices": [{"name":"道瓊","close":"","change_pct":""}],\n'
        '  "stories": [{"headline":"","detail":"","source_url":""}],\n'
        '  "script_text": "完整播報稿,口語、適合朗讀"\n'
        "}"
    )


def parse_response(text: str) -> NewsScript:
    cleaned = _strip_code_fence(text).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise NewsError(f"模型回傳非合法 JSON:{exc}") from exc
    try:
        return NewsScript.from_dict(data)
    except (KeyError, TypeError) as exc:
        raise NewsError(f"模型回傳 JSON 欄位不符:{exc}") from exc


def fetch_news(date: str, *, client: ClientFn) -> NewsScript:
    prompt = build_prompt(date)
    return parse_response(client(prompt))


def _strip_code_fence(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else t
        if t.endswith("```"):
            t = t[: -3]
    return t


def make_azure_openai_client(settings) -> ClientFn:
    """正式環境:回傳呼叫 Azure OpenAI + Bing grounding 的 client 函式。

    匯入延遲到呼叫時。Bing grounding 的實際工具設定需對照當前 Azure
    文件驗證(見 spec 待釐清細節)。
    """
    from openai import AzureOpenAI

    oai = AzureOpenAI(
        azure_endpoint=settings.openai_endpoint,
        api_key=settings.openai_api_key,
        api_version="2024-10-01-preview",
    )

    def call(prompt: str) -> str:
        resp = oai.chat.completions.create(
            model=settings.openai_deployment,
            messages=[{"role": "user", "content": prompt}],
            extra_body={
                "data_sources": [
                    {
                        "type": "bing_grounding",
                        "parameters": {"connection_id": settings.bing_connection_id},
                    }
                ]
            },
        )
        return resp.choices[0].message.content

    return call
```

- [ ] **Step 4: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_news.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add usstock/news.py tests/test_news.py
git commit -m "feat: 抓新聞與摘要(Azure OpenAI + Bing)"
```

---

### Task 9: pipeline 串接、function_app、cli

**Files:**
- Create: `usstock/pipeline.py`
- Create: `function_app.py`
- Create: `usstock/cli.py`
- Create: `host.json`
- Create: `local.settings.json.example`
- Create: `README.md`
- Test: `tests/test_pipeline.py`

說明:`pipeline.run()` 注入所有相依(client、synth factory、store、settings),串接 news→script→tts→storage→feed,回傳發布的 `Episode`。`function_app` 與 `cli` 為薄 wrapper,負責組裝真實相依後呼叫 `run()`。

- [ ] **Step 1: 寫失敗測試**

```python
# tests/test_pipeline.py
import json
from usstock.models import NewsScript, IndexQuote, NewsStory
from usstock.pipeline import run


class FakeStore:
    def __init__(self):
        self.mp3 = {}
        self.feed_xml = None
        self.episodes = []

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
        news_client=lambda prompt: json.dumps(_news().to_dict(), ensure_ascii=False),
        synth_factory=None,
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
    assert len(store.episodes) == 1
```

- [ ] **Step 2: 跑測試確認失敗**

Run: `.venv/bin/pytest tests/test_pipeline.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'usstock.pipeline'`

- [ ] **Step 3: 實作 pipeline.py**

```python
# usstock/pipeline.py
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
```

- [ ] **Step 4: 跑測試確認通過**

Run: `.venv/bin/pytest tests/test_pipeline.py -v`
Expected: PASS (1 passed)

- [ ] **Step 5: 實作 function_app.py(Azure Functions Timer)**

```python
# function_app.py
import logging
from datetime import datetime, timezone, timedelta

import azure.functions as func

from usstock.config import Settings
from usstock.storage import BlobStore
from usstock.news import make_azure_openai_client
from usstock.tts import synthesize, make_azure_synth_factory, azure_reason_ok
from usstock.pipeline import run

app = func.FunctionApp()

# 台灣 06:00 = UTC 22:00(前一日)。NCRONTAB 為 UTC。
@app.timer_trigger(schedule="0 0 22 * * *", arg_name="timer", run_on_startup=False)
def daily_podcast(timer: func.TimerRequest) -> None:
    settings = Settings.from_env()
    tpe = timezone(timedelta(hours=8))
    date = datetime.now(tz=tpe).strftime("%Y-%m-%d")

    store = BlobStore.from_connection_string(
        settings.blob_connection_string, settings.blob_container, settings.public_base_url
    )
    factory = make_azure_synth_factory(settings.speech_key, settings.speech_region, settings.speech_voice)
    reason_ok = azure_reason_ok()

    try:
        ep = run(
            date=date,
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
        logging.info("已發布 episode:%s (%s 秒)", ep.date, ep.duration_seconds)
    except Exception:
        logging.exception("每日 podcast pipeline 失敗,未發布")
        raise
```

- [ ] **Step 6: 實作 cli.py(本地手動 / dry-run)**

```python
# usstock/cli.py
from __future__ import annotations

import argparse
import logging
from datetime import datetime, timezone, timedelta

from usstock.config import Settings
from usstock.storage import BlobStore
from usstock.news import make_azure_openai_client
from usstock.tts import synthesize, make_azure_synth_factory, azure_reason_ok
from usstock.pipeline import run


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="手動執行美股晨間 podcast pipeline")
    tpe = timezone(timedelta(hours=8))
    default_date = datetime.now(tz=tpe).strftime("%Y-%m-%d")
    parser.add_argument("--date", default=default_date, help="目標日期 YYYY-MM-DD")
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

    ep = run(
        date=args.date,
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
    logging.info("完成:%s", ep.title)


class _LocalStore:
    """dry-run 用:寫到本地 out/,不打 Azure。"""

    def __init__(self, public_base_url: str):
        import os
        self._base = public_base_url.rstrip("/")
        os.makedirs("out/episodes", exist_ok=True)
        self._episodes: list = []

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


if __name__ == "__main__":
    main()
```

- [ ] **Step 7: 建立 Azure Functions 設定檔與文件**

`host.json`:
```json
{
  "version": "2.0",
  "logging": {
    "applicationInsights": {
      "samplingSettings": { "isEnabled": true, "excludedTypes": "Request" }
    }
  },
  "extensionBundle": {
    "id": "Microsoft.Azure.Functions.ExtensionBundle",
    "version": "[4.*, 5.0.0)"
  }
}
```

`local.settings.json.example`:
```json
{
  "IsEncrypted": false,
  "Values": {
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "AzureWebJobsStorage": "",
    "AZURE_OPENAI_ENDPOINT": "https://<your>.openai.azure.com/",
    "AZURE_OPENAI_API_KEY": "",
    "AZURE_OPENAI_DEPLOYMENT": "gpt-4o",
    "BING_CONNECTION_ID": "",
    "SPEECH_KEY": "",
    "SPEECH_REGION": "eastus",
    "SPEECH_VOICE": "zh-TW-HsiaoChenNeural",
    "BLOB_CONNECTION_STRING": "",
    "BLOB_CONTAINER": "podcast",
    "PUBLIC_BASE_URL": "https://<account>.blob.core.windows.net/podcast",
    "PODCAST_TITLE": "美股晨間重點",
    "PODCAST_AUTHOR": "Jenting",
    "PODCAST_EMAIL": "hsiaoairplane@gmail.com"
  }
}
```

`README.md`(內容大綱):
```markdown
# 美股晨間 Podcast

每日台灣時間 06:00 自動產出 3-5 分鐘繁中美股重點 podcast,發布為 Apple Podcasts 相容 RSS。

## 本地執行
1. `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`
2. 複製 `local.settings.json.example` 為 `local.settings.json` 並填入金鑰。
3. dry-run(不上傳):`.venv/bin/python -m usstock.cli --dry-run`,輸出在 `out/`。
4. 測試:`.venv/bin/pytest`

## 部署(Azure Functions)
- `func azure functionapp publish <app-name>`
- 在 Function App 設定上述環境變數。
- 將 `assets/cover.png` 上傳到 Blob 容器根目錄(供 feed 引用)。

## Apple Podcasts
首次將 `PUBLIC_BASE_URL/feed.xml` 提交至 Apple Podcasts Connect 審核。
```

- [ ] **Step 8: 跑全部測試**

Run: `.venv/bin/pytest -v`
Expected: 全數 PASS

- [ ] **Step 9: Commit**

```bash
git add usstock/pipeline.py usstock/cli.py function_app.py host.json local.settings.json.example README.md tests/test_pipeline.py
git commit -m "feat: pipeline 串接、Azure Functions timer 與 CLI"
```

---

## Self-Review 對照

**Spec coverage:**
- 新聞來源(Azure OpenAI + Bing)→ Task 8 ✓
- 摘要成繁中播報稿 JSON → Task 8(models Task 2)✓
- 播報稿 → SSML → Task 4 ✓
- SSML → MP3(Azure Speech)→ Task 7 ✓
- 上傳 Blob + episodes.json → Task 6 ✓
- RSS feed(iTunes 標籤、enclosure)→ Task 5 ✓
- 每日排程(台灣 06:00 = UTC 22:00)→ Task 9 function_app ✓
- 錯誤中止不發半成品 → Task 9 pipeline 線性、function_app try/except ✓
- 冪等(同日覆蓋)→ Task 6 upsert_episode、upload_mp3 overwrite ✓
- 本地 dry-run → Task 9 cli ✓
- 測試策略(各模組 mock)→ 每個 Task 皆 TDD ✓
- 封面圖 → Task 9 README 說明上傳 `assets/cover.png`、feed 引用 ✓

**型別一致性:** `NewsScript`/`Episode`/`ChannelMeta` 在各 Task 簽章一致;`fetch_news(date, client=)`、`build_ssml(script, voice=)`、`synthesize(ssml, reason_ok=, synth_factory=)`、`store.upload_mp3/upsert_episode/upload_feed`、`run(...)` 在 Task 9 的呼叫與定義相符。

**待執行時驗證(已於 spec 標記):** Azure OpenAI + Bing grounding 的實際 API 形態需對照當前 Azure 文件;神經語音音色試聽;封面圖來源。

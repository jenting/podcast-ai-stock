# 每日美股晨間 Podcast — 設計文件

- 日期:2026-06-08
- 狀態:已實作並驗證

> **2026-06-09 變更**:原訂用 Azure OpenAI + Grounding with Bing Search 取得新聞,但實際 Azure 訂閱為 Sponsored 型,Bing Grounding G1 SKU 不符資格(`SkuNotEligible`)。改為**抓財經 RSS(CNBC / Yahoo Finance)→ 由 Azure OpenAI(gpt-5.4)摘要**。其餘設計(Speech、Blob、Functions、feed)不變。已用真實 Azure 服務端到端驗證通過。

## 目標

每日自動產出一集 **3-5 分鐘的繁體中文美股晨間重點新聞 Podcast**,聚焦三大指數與當日 3-5 則重點,並發布為可在 **Apple Podcasts** 收聽的 RSS feed。全程自動化,不需人工介入(除首次提交 feed 至 Apple Podcasts Connect)。

## 範圍

### 包含
- 用 LLM(網路搜尋)抓取並摘要當日美股重點新聞,產出繁中播報稿。
- 將播報稿轉為自然語音 MP3。
- 將 MP3 與 podcast RSS feed 公開代管。
- 每日定時自動執行整條 pipeline。
- 本地手動執行 / dry-run 的開發工具。

### 不包含(YAGNI)
- 網頁前端 / 收聽介面(交給 Apple Podcasts 等既有 App)。
- 多語言版本(僅繁體中文)。
- 使用者帳號、訂閱管理、留言互動。
- 即時/盤中更新(僅每日一集)。

## 技術選擇(已確認)

| 面向 | 選擇 |
|------|------|
| 開發語言 | Python |
| 新聞來源 + 摘要 | Azure OpenAI(GPT 模型)+ Grounding with Bing Search |
| 文字轉語音 | Azure Speech(Text-to-Speech)神經語音,如 `zh-TW-HsiaoChenNeural` |
| 音檔 + feed 代管 | Azure Blob Storage(公開存取容器) |
| 排程執行 | Azure Functions(Timer Trigger) |
| Podcast 語言 | 繁體中文(公司名/術語可保留英文) |
| 每集長度 | 簡短 3-5 分鐘(三大指數 + 3-5 則重點) |

## 排程

- 觸發時間:**每日台灣時間(Asia/Taipei)06:00**。
- 美股約於台灣時間清晨 4:00 收盤,06:00 總結「前一個美股交易日」,適合早晨通勤收聽。
- 美股休市日(週末、假日)略過,不產出空集數。

## 架構總覽

一條 Python pipeline,部署為 Azure Functions Timer Trigger。每日定時依序執行:

```
Timer
  → news    (Azure OpenAI + Bing 抓新聞、摘要 → 播報稿 JSON)
  → script  (播報稿 JSON → SSML)
  → tts     (SSML → MP3,Azure Speech)
  → storage (上傳 MP3 到 Blob + 更新 episodes.json)
  → feed    (從 episodes.json 重建 feed.xml 並上傳)
```

設計原則:每個模組單一職責、透過明確介面溝通、可獨立理解與測試。

## 元件

| 模組 | 職責 | 依賴 |
|------|------|------|
| `function_app.py` | Timer 進入點,串接各階段、統籌錯誤處理 | Azure Functions |
| `news.py` | 用 Azure OpenAI + Grounding with Bing Search 抓當日美股新聞,產出繁中播報稿 JSON(標題、摘要、3-5 則重點、來源連結) | Azure OpenAI |
| `script.py` | 播報稿 JSON → SSML(停頓、中英混讀、數字與股票代號發音處理) | 無 |
| `tts.py` | SSML → MP3,Azure Speech 神經語音 | Azure Speech |
| `storage.py` | 上傳 MP3 到公開 Blob 容器;讀寫 `episodes.json`(episode 清單,feed 的真實來源) | Azure Blob |
| `feed.py` | 從 `episodes.json` 重建含 iTunes 標籤的 podcast RSS,上傳 `feed.xml` | 無 |
| `config.py` | 從環境變數讀設定(金鑰、容器名、語音、排程時間) | 無 |
| `cli.py` | 本地手動執行 / dry-run(跳過上傳),供開發測試 | 上述模組 |

## 資料模型

### 播報稿(news.py 輸出)
```json
{
  "date": "2026-06-08",
  "title": "美股晨間重點 | 2026-06-08",
  "summary": "一句話摘要,作為 episode description。",
  "indices": [
    {"name": "道瓊", "close": "...", "change_pct": "..."},
    {"name": "標普 500", "close": "...", "change_pct": "..."},
    {"name": "那斯達克", "close": "...", "change_pct": "..."}
  ],
  "stories": [
    {"headline": "...", "detail": "...", "source_url": "https://..."}
  ],
  "script_text": "完整繁中播報稿(供轉 SSML 用)。"
}
```

### Episode 清單(episodes.json,storage 維護)
以日期為 key,append 新集;同日重跑覆蓋。每筆含:
```json
{
  "date": "2026-06-08",
  "title": "...",
  "description": "...",
  "audio_url": "https://<blob>/episodes/2026-06-08.mp3",
  "audio_bytes": 1234567,
  "duration_seconds": 240,
  "pub_date": "RFC-2822 時間字串"
}
```
`feed.xml` 永遠從整份 `episodes.json` 重建,確保一致。

## 錯誤處理

- 任一階段失敗即**中止,不發布半成品**(不上傳不完整的 MP3、不更新 feed)。
- 失敗寫入 log;可選 email / 通知告警(設計保留掛勾,初版可僅 log)。
- **冪等性**:以日期為鍵。同日重跑會覆蓋當集 MP3 與 episodes.json 中該筆,不產生重複。
- 美股休市日:news 階段判斷無交易資料即正常結束,不產集。

## Apple Podcasts 整合

- `feed.py` 產出符合 Apple 規範的 RSS:`<itunes:*>` 標籤(author、category、explicit、image)、頻道封面圖、每集 `<enclosure>` 指向公開 MP3 URL。
- 封面圖:一張固定的頻道封面(JPEG/PNG,Apple 要求 1400×1400 至 3000×3000),預先放在 Blob,feed 引用其公開 URL。
- **一次性手動**:將 `feed.xml` 公開 URL 提交至 Apple Podcasts Connect 審核。之後每日自動更新 feed,Apple 定期重抓新集數。

## 測試策略

- 每個模組以 mock Azure client 做單元測試(news / tts / storage 不打真實 API)。
- `script.py`:驗證播報稿 → SSML 轉換(停頓、中英混讀、代號發音)。
- `feed.py`:驗證輸出 XML 結構與 iTunes 標籤正確、可被 podcast 驗證器接受。
- `cli.py` dry-run:本地跑全流程(真實或 mock LLM/TTS,但跳過上傳),供端到端檢查。

## 專案結構(初步)

```
usstock/
  function_app.py        # Azure Functions timer 進入點
  usstock/
    __init__.py
    config.py
    news.py
    script.py
    tts.py
    storage.py
    feed.py
    cli.py
  assets/
    cover.png            # 頻道封面圖
  tests/
    test_news.py
    test_script.py
    test_tts.py
    test_storage.py
    test_feed.py
  pyproject.toml
  host.json              # Azure Functions 設定
  local.settings.json    # 本地環境變數(不進版控)
  README.md
```

## 待實作時釐清的細節

- Azure OpenAI 具體 deployment 名稱與 Bing grounding 資源設定。
- 神經語音的最終選定(音色試聽)。
- 告警通知是否納入初版。
- 封面圖來源(自製 / 既有圖)。

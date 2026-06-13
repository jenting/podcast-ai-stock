# 美股晨間 Podcast

每日台灣時間 06:00 自動產出 3-5 分鐘繁中美股重點 podcast,發布為 Apple Podcasts 相容 RSS。

新聞來源為財經媒體 RSS(預設 CNBC Markets / CNBC Top News / Yahoo Finance,可用 `RSS_FEEDS` 環境變數覆寫,以逗號或換行分隔),再由 Azure OpenAI(gpt 模型)摘要成繁中播報稿,Azure Speech 轉語音,存到 Azure Blob 並更新 feed。

## 本地執行
1. `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`
2. 複製 `local.settings.json.example` 為 `local.settings.json` 並填入金鑰。
3. dry-run:`.venv/bin/python -m podcast_ai_stock.cli --dry-run`,把 MP3 與 feed 寫到本地 `out/`,**不上傳 Blob**。
   - 注意:dry-run 仍會呼叫真實 Azure OpenAI + Speech(需安裝完整套件與有效金鑰),只跳過上傳這一步。
4. 測試(不需任何 Azure 套件/金鑰):`.venv/bin/pytest`

## 封面圖
Apple Podcasts 要求頻道封面為 1400×1400 至 3000×3000 的 JPEG/PNG。請自備一張封面放到 `assets/cover.png`,並於部署時上傳到 Blob 容器根目錄(feed 會引用 `PUBLIC_BASE_URL/cover.png`)。**未提供有效封面前,Apple 會因封面 404 而退件。**

## 部署(Azure Functions)
- `func azure functionapp publish <app-name>`
- 在 Function App 設定上述環境變數。
- 將 `assets/cover.png` 上傳到 Blob 容器根目錄(供 feed 引用)。

## 排程與休市判斷
- Timer cron `0 0 22 * * *`(UTC)= 每日台灣 06:00 觸發。
- 休市判斷在程式端(`trading.py`,NYSE 週末 + 假日日曆),不依賴 LLM;集數日期取「最近一個已收盤的美股交易日」。同一交易日已發布則跳過,週末/重跑不會重複產製。

## 線上資源(已部署)
- Function App:`podcast-ai-stock-4e5136`(rg `jenting-resource-group`,japaneast)
- Feed URL:`https://podcastaistock4e5136.blob.core.windows.net/podcast/feed.xml`

## Apple Podcasts
將上述 Feed URL 提交至 Apple Podcasts Connect 審核。

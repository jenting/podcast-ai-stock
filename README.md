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

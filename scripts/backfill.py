"""回填歷史集數:用 Wayback Machine 封存的同來源 RSS。

對 [from,to] 內每個「有封存快照」的美股交易日,抓該日封存的 RSS、餵給
pipeline.run 產生集數並發布到正式 Blob。

用法:
  python scripts/backfill.py --from 2026-01-01 --to 2026-06-07 [--dry-run] [--limit N]

--dry-run:只抓 Wayback + 解析,印出每日可用來源與則數,不呼叫 Azure、不上傳。
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

from podcast_ai_stock import feeds, trading
from podcast_ai_stock.config import Settings
from podcast_ai_stock.storage import BlobStore
from podcast_ai_stock.news import make_azure_openai_client
from podcast_ai_stock.tts import synthesize, make_azure_synth_factory, azure_reason_ok
from podcast_ai_stock.pipeline import run

CDX = "http://web.archive.org/cdx/search/cdx"

# 回填用的來源(取 Wayback 封存版的聯集以最大化覆蓋)。
# MarketWatch Top Stories 在 Wayback 覆蓋幾乎每個交易日(封存為 gzip,已自動解壓)。
BACKFILL_SOURCES = [
    "http://feeds.marketwatch.com/marketwatch/topstories/",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
    "https://finance.yahoo.com/news/rssindex",
]


def _load_local_settings() -> None:
    path = "local.settings.json"
    if os.path.exists(path):
        vals = json.load(open(path))["Values"]
        os.environ.update({k: v for k, v in vals.items() if isinstance(v, str)})


def _cdx_days(feed_url: str, dfrom: str, dto: str) -> dict[str, str]:
    """回傳 {YYYYMMDD: timestamp} —— 該 feed 在每一天最早的快照時間戳。"""
    q = {
        "url": feed_url,
        "from": dfrom.replace("-", ""),
        "to": dto.replace("-", ""),
        "output": "json",
        "fl": "timestamp",
        "collapse": "timestamp:8",
    }
    url = CDX + "?" + urllib.parse.urlencode(q)
    last = None
    for _ in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as resp:
                rows = json.loads(resp.read())
            break
        except Exception as e:  # CDX 常逾時,重試
            last = e
            import time
            time.sleep(4)
    else:
        raise last
    rows = rows[1:] if rows and rows[0] == ["timestamp"] else rows
    out: dict[str, str] = {}
    for r in rows:
        ts = r[0]
        out.setdefault(ts[:8], ts)
    return out


def _wayback_raw(ts: str, url: str) -> str:
    return f"https://web.archive.org/web/{ts}id_/{url}"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--from", dest="dfrom", default="2026-01-01")
    p.add_argument("--to", dest="dto", default="2026-06-07")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for noisy in ("azure", "azure.core.pipeline.policies.http_logging_policy", "httpx", "openai", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    _load_local_settings()
    settings = Settings.from_env()

    # 每個 feed 的「日->時間戳」對照
    feed_days: dict[str, dict[str, str]] = {}
    for f in BACKFILL_SOURCES:
        try:
            feed_days[f] = _cdx_days(f, args.dfrom, args.dto)
            logging.info("CDX %s -> %d 天", f[:60], len(feed_days[f]))
        except Exception as e:
            logging.info("CDX 失敗 %s: %s", f[:60], e)
            feed_days[f] = {}

    # 聯集所有有快照的交易日
    all_days = sorted({d for m in feed_days.values() for d in m})
    targets: list[date] = []
    for ds in all_days:
        d = date(int(ds[:4]), int(ds[4:6]), int(ds[6:8]))
        if args.dfrom <= d.isoformat() <= args.dto and trading.is_trading_day(d):
            targets.append(d)
    if args.limit:
        targets = targets[: args.limit]
    logging.info("可回填交易日:%d 天", len(targets))

    done: set[str] = set()
    if not args.dry_run:
        store = BlobStore.from_connection_string(
            settings.blob_connection_string, settings.blob_container, settings.public_base_url
        )
        done = {e.date for e in store.load_episodes()}  # 預先讀,跳過時免抓 Wayback
        logging.info("已發布 %d 集,將跳過", len(done))
        news_client = make_azure_openai_client(settings)
        factory = make_azure_synth_factory(settings.speech_key, settings.speech_region, settings.speech_voice)
        reason_ok = azure_reason_ok()

    published = skipped = failed = 0
    for d in targets:
        if d.isoformat() in done:
            skipped += 1
            continue
        ds8 = d.strftime("%Y%m%d")
        archived = [_wayback_raw(feed_days[f][ds8], f) for f in BACKFILL_SOURCES if ds8 in feed_days[f]]
        items = feeds.fetch_items(archived, http_get=feeds.default_http_get)
        if args.dry_run:
            logging.info("%s | 來源 %d | 則數 %d", d, len(archived), len(items))
            continue
        try:
            ep = run(
                date=d.isoformat(),
                news_context=feeds.render_items(items),
                news_client=news_client,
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
                skipped += 1
                logging.info("%s 跳過(已發布)", d)
            else:
                published += 1
                logging.info("%s 發布 ✓ (%s)", d, ep.duration_seconds)
        except Exception as e:
            failed += 1
            logging.info("%s 失敗:%s", d, e)

    logging.info("完成:發布 %d / 跳過 %d / 失敗 %d", published, skipped, failed)


if __name__ == "__main__":
    main()

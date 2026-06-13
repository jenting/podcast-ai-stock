import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import azure.functions as func

from podcast_ai_stock.config import Settings
from podcast_ai_stock.storage import BlobStore
from podcast_ai_stock.news import make_azure_openai_client
from podcast_ai_stock.tts import synthesize, make_azure_synth_factory, azure_reason_ok
from podcast_ai_stock import feeds, trading
from podcast_ai_stock.pipeline import run

app = func.FunctionApp()

# 台灣 06:00 = UTC 22:00(前一日)。NCRONTAB 為 UTC。
@app.timer_trigger(schedule="0 0 22 * * *", arg_name="timer", run_on_startup=False)
def daily_podcast(timer: func.TimerRequest) -> None:
    settings = Settings.from_env()
    now_et = datetime.now(ZoneInfo("America/New_York"))
    date = trading.latest_session(now_et).isoformat()

    store = BlobStore.from_connection_string(
        settings.blob_connection_string, settings.blob_container, settings.public_base_url
    )
    factory = make_azure_synth_factory(settings.speech_key, settings.speech_region, settings.speech_voice)
    reason_ok = azure_reason_ok()
    items = feeds.fetch_items(list(settings.rss_feeds), http_get=feeds.default_http_get)
    logging.info("RSS 抓到 %s 則(來源 %s 個)", len(items), len(settings.rss_feeds))
    news_context = feeds.render_items(items)

    try:
        ep = run(
            date=date,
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
            logging.info("美股休市,%s 未產集", date)
        else:
            logging.info("已發布 episode:%s (%s 秒)", ep.date, ep.duration_seconds)
    except Exception:
        logging.exception("每日 podcast pipeline 失敗,未發布")
        raise

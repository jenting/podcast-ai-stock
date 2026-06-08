import json
import pytest
from usstock.models import NewsScript
from usstock.news import build_prompt, parse_response, fetch_news, NewsError, MarketClosed


def _valid_json() -> str:
    return json.dumps({
        "date": "2026-06-08",
        "title": "美股晨間重點 | 2026-06-08",
        "summary": "三大指數收紅。",
        "indices": [{"name": "道瓊", "close": "40000", "change_pct": "+1.2%"}],
        "stories": [{"headline": "頭條", "detail": "細節", "source_url": "https://x"}],
        "script_text": "各位早安,以下是今天的美股重點。",
    }, ensure_ascii=False)


def test_build_prompt_mentions_date_constraints_and_context():
    p = build_prompt("2026-06-08", "1. [CNBC] Stocks rally — S&P 500 up 1.2%")
    assert "2026-06-08" in p
    assert "繁體中文" in p
    assert "JSON" in p
    assert "Stocks rally" in p  # 新聞素材被嵌入 prompt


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


def test_parse_response_market_closed_raises():
    with pytest.raises(MarketClosed):
        parse_response('{"market_closed": true}')


def test_build_prompt_mentions_market_closed():
    assert "market_closed" in build_prompt("2026-06-08", "素材")


def test_fetch_news_uses_injected_client():
    captured = {}

    def fake_client(prompt: str) -> str:
        captured["prompt"] = prompt
        return _valid_json()

    s = fetch_news("2026-06-08", news_context="1. [CNBC] Fed in focus", client=fake_client)
    assert "2026-06-08" in captured["prompt"]
    assert "Fed in focus" in captured["prompt"]
    assert s.summary == "三大指數收紅。"

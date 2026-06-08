from __future__ import annotations

import json
from typing import Callable
from usstock.models import NewsScript

ClientFn = Callable[[str], str]  # prompt -> JSON 字串


class NewsError(Exception):
    pass


class MarketClosed(Exception):
    """美股休市日:無交易資料,當日不產集。"""


def build_prompt(date: str) -> str:
    return (
        f"你是美股財經編輯。請用網路搜尋查出 {date}(前一個美股交易日)"
        "收盤後的美股重點,並輸出一段 3-5 分鐘的繁體中文晨間 podcast 播報稿。\n"
        "要求:\n"
        "1. 涵蓋道瓊、標普 500、那斯達克三大指數收盤與漲跌幅。\n"
        "2. 挑選 3-5 則當日最重要新聞,每則附來源 URL。\n"
        "3. 公司名與專有術語可保留英文。\n"
        "4. 若該日美股休市(週末或美國假日)、無交易資料,僅輸出 "
        '{"market_closed": true},不要產生任何播報內容。\n'
        "5. 有交易資料時僅輸出 JSON(不要額外文字、不要 markdown 圍欄),格式如下:\n"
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
    if isinstance(data, dict) and data.get("market_closed") is True:
        raise MarketClosed()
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
        content = resp.choices[0].message.content
        if not content:
            raise NewsError("模型未回傳內容(可能僅工具呼叫或被拒答)")
        return content

    return call

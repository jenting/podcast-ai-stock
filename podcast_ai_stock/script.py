from __future__ import annotations

from xml.sax.saxutils import escape
from podcast_ai_stock.models import NewsScript

_SSML_NS = "http://www.w3.org/2001/10/synthesis"
_BREAK = '<break time="400ms"/>'
_RATE = "+6%"  # 略快的語速,讓 3-5 分鐘內容更緊湊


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
        f'<voice name="{escape(voice)}"><prosody rate="{_RATE}">{body}</prosody></voice>'
        f"</speak>"
    )


def _split_sentences(text: str) -> list[str]:
    out: list[str] = []
    buf = ""
    for ch in text:
        buf += ch
        if ch in "。!?！？；;":
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return out

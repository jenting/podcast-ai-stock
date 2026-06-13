import xml.etree.ElementTree as ET
from podcast_ai_stock.models import NewsScript
from podcast_ai_stock.script import build_ssml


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

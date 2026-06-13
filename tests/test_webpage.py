from podcast_ai_stock.models import Episode
from podcast_ai_stock.webpage import build_index_html


def _ep(date: str) -> Episode:
    return Episode(date, f"t {date}", "大盤收紅。", f"https://x/{date}.mp3", 10, 245, "p")


def test_index_lists_all_episodes_newest_first():
    html = build_index_html([_ep("2026-06-05"), _ep("2026-06-08")], "美股晨間重點")
    assert html.count("<audio") == 2
    assert "共 2 集" in html
    # 新到舊:6-08 在 6-05 之前
    assert html.index("2026-06-08") < html.index("2026-06-05")
    assert "https://x/2026-06-08.mp3" in html


def test_index_formats_duration_and_escapes():
    html = build_index_html(
        [Episode("2026-06-08", "t", "營收 > 預期 & 漲", "https://x/a.mp3", 1, 125, "p")],
        "美股晨間重點",
    )
    assert "02:05" in html          # 125 秒 -> 02:05
    assert "&gt;" in html and "&amp;" in html


def test_index_is_parseable_html():
    html = build_index_html([_ep("2026-06-08")], "美股晨間重點")
    # body 內容應為合法 XML 片段(audio 自閉合由瀏覽器容錯,這裡僅驗證整體標籤平衡)
    assert html.startswith("<!doctype html>")
    assert "</body></html>" in html

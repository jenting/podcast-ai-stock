from podcast_ai_stock.models import IndexQuote, NewsStory, NewsScript, Episode


def test_newsscript_roundtrip():
    s = NewsScript(
        date="2026-06-08",
        title="美股晨間重點 | 2026-06-08",
        summary="大盤收紅。",
        indices=[IndexQuote(name="道瓊", close="40000", change_pct="+1.2%")],
        stories=[NewsStory(headline="頭條", detail="細節", source_url="https://x")],
        script_text="各位早安,以下是今天的美股重點。",
    )
    d = s.to_dict()
    again = NewsScript.from_dict(d)
    assert again == s
    assert d["indices"][0]["name"] == "道瓊"


def test_episode_roundtrip():
    e = Episode(
        date="2026-06-08",
        title="美股晨間重點 | 2026-06-08",
        description="大盤收紅。",
        audio_url="https://blob/episodes/2026-06-08.mp3",
        audio_bytes=12345,
        duration_seconds=240,
        pub_date="Mon, 08 Jun 2026 06:00:00 +0800",
    )
    assert Episode.from_dict(e.to_dict()) == e

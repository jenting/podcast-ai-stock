import pytest
from podcast_ai_stock.tts import synthesize, TTSError


class FakeResult:
    def __init__(self, reason, audio=b"", duration_ticks=0, details=""):
        self.reason = reason
        self.audio_data = audio
        self.audio_duration = _Dur(duration_ticks)
        self.error_details = details


class _Dur:
    def __init__(self, ticks):
        # azure 的 audio_duration 是 timedelta;這裡用 total_seconds 模擬
        self._ticks = ticks

    def total_seconds(self):
        return self._ticks


class FakeSynth:
    def __init__(self, result):
        self._result = result

    def speak_ssml_async(self, ssml):
        return _FakeFuture(self._result)


class _FakeFuture:
    def __init__(self, result):
        self._result = result

    def get(self):
        return self._result


def test_synthesize_returns_bytes_and_duration():
    result = FakeResult(reason="ok", audio=b"\xff\xfbDATA", duration_ticks=240.0)
    mp3, dur = synthesize(
        "<speak/>", reason_ok="ok",
        synth_factory=lambda: FakeSynth(result),
    )
    assert mp3 == b"\xff\xfbDATA"
    assert dur == 240


def test_synthesize_raises_on_failure():
    result = FakeResult(reason="canceled", details="boom")
    with pytest.raises(TTSError) as e:
        synthesize("<speak/>", reason_ok="ok", synth_factory=lambda: FakeSynth(result))
    assert "boom" in str(e.value)

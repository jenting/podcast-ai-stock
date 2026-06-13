from __future__ import annotations

from typing import Callable


class TTSError(Exception):
    pass


def synthesize(ssml: str, *, reason_ok, synth_factory: Callable) -> tuple[bytes, int]:
    """合成 SSML 為 MP3。synth_factory() 回傳具 speak_ssml_async 的物件。

    reason_ok 為視為成功的 ResultReason(正式呼叫時傳入
    speechsdk.ResultReason.SynthesizingAudioCompleted)。
    """
    synth = synth_factory()
    result = synth.speak_ssml_async(ssml).get()
    if result.reason != reason_ok:
        raise TTSError(f"TTS 失敗:{getattr(result, 'error_details', '') or result.reason}")
    duration = int(round(result.audio_duration.total_seconds()))
    return bytes(result.audio_data), duration


def make_azure_synth_factory(speech_key: str, region: str, voice: str) -> Callable:
    """正式環境使用:回傳建立 Azure SpeechSynthesizer 的 factory。

    匯入延遲到呼叫時,讓單元測試免裝 SDK 也能跑。
    """
    import azure.cognitiveservices.speech as speechsdk

    def factory():
        cfg = speechsdk.SpeechConfig(subscription=speech_key, region=region)
        cfg.speech_synthesis_voice_name = voice
        cfg.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Audio24Khz48KBitRateMonoMp3
        )
        # 不寫檔,輸出到記憶體
        return speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)

    return factory


def azure_reason_ok():
    import azure.cognitiveservices.speech as speechsdk
    return speechsdk.ResultReason.SynthesizingAudioCompleted

# tests/test_config.py
import pytest
from usstock.config import Settings


def _env() -> dict:
    return {
        "AZURE_OPENAI_ENDPOINT": "https://oai.example/",
        "AZURE_OPENAI_API_KEY": "k1",
        "AZURE_OPENAI_DEPLOYMENT": "gpt-4o",
        "BING_CONNECTION_ID": "bing-conn",
        "SPEECH_KEY": "sk",
        "SPEECH_REGION": "eastus",
        "SPEECH_VOICE": "zh-TW-HsiaoChenNeural",
        "BLOB_CONNECTION_STRING": "DefaultEndpointsProtocol=https;...",
        "BLOB_CONTAINER": "podcast",
        "PUBLIC_BASE_URL": "https://blob.example/podcast",
        "PODCAST_TITLE": "美股晨間重點",
        "PODCAST_AUTHOR": "Jenting",
        "PODCAST_EMAIL": "a@b.com",
    }


def test_from_env_reads_all_fields():
    s = Settings.from_env(_env())
    assert s.openai_deployment == "gpt-4o"
    assert s.speech_voice == "zh-TW-HsiaoChenNeural"
    assert s.public_base_url == "https://blob.example/podcast"


def test_from_env_missing_required_raises():
    env = _env()
    del env["SPEECH_KEY"]
    with pytest.raises(KeyError):
        Settings.from_env(env)


def test_defaults_applied():
    env = _env()
    del env["SPEECH_VOICE"]
    s = Settings.from_env(env)
    assert s.speech_voice == "zh-TW-HsiaoChenNeural"

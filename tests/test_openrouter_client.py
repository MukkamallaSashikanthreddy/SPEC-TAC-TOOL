from __future__ import annotations

import json
import sys
from types import SimpleNamespace

from spec_tac_tool.config import settings
from spec_tac_tool.llm.client import LiteLLMClient


def test_openrouter_enabled_uses_configured_key(monkeypatch):
    monkeypatch.setattr(settings, "openrouter_api_key", "sk-or-test-key")
    client = LiteLLMClient(
        provider="openrouter",
        model="openrouter/google/gemma-4-26b-a4b-it:free",
    )
    assert client.enabled is True


def test_openrouter_completion_passes_key_and_base_url_explicitly(monkeypatch):
    monkeypatch.setattr(settings, "openrouter_api_key", "sk-or-test-key")
    monkeypatch.setattr(settings, "openrouter_api_base", "https://openrouter.ai/api/v1")

    captured = {}

    def fake_completion(**kwargs):
        captured.update(kwargs)
        message = SimpleNamespace(content=json.dumps({"api_working": True}))
        choice = SimpleNamespace(message=message)
        return SimpleNamespace(choices=[choice])

    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(completion=fake_completion))

    client = LiteLLMClient(
        provider="openrouter",
        model="openrouter/google/gemma-4-26b-a4b-it:free",
    )
    response = client.complete_json("system", "user")

    assert response == {"api_working": True}
    assert captured["model"] == "openrouter/google/gemma-4-26b-a4b-it:free"
    assert captured["api_key"] == "sk-or-test-key"
    assert captured["api_base"] == "https://openrouter.ai/api/v1"
    assert captured["response_format"] == {"type": "json_object"}


def test_openrouter_is_disabled_without_key(monkeypatch):
    monkeypatch.setattr(settings, "openrouter_api_key", "")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    client = LiteLLMClient(
        provider="openrouter",
        model="openrouter/google/gemma-4-26b-a4b-it:free",
    )
    assert client.enabled is False

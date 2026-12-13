"""Groq provider adapter: configuration and the OpenAI-compatible handle."""

from __future__ import annotations

from typing import Any

import pytest

from src.stores.llm.providers.GroqProvider import GROQ_BASE_URL, GroqProvider
from src.utils.exceptions import ConfigurationError


class TestConfiguration:
    def test_requires_an_api_key(self) -> None:
        with pytest.raises(ConfigurationError) as error:
            GroqProvider(api_key="  ", model="openai/gpt-oss-20b")
        assert error.value.context["provider"] == "groq"
        assert "GROQ_API_KEY" in str(error.value)

    def test_requires_a_model(self) -> None:
        with pytest.raises(ConfigurationError, match="GROQ_MODEL"):
            GroqProvider(api_key="test-key", model="")

    def test_describes_itself_without_secrets(self) -> None:
        provider = GroqProvider(api_key="test-key", model="openai/gpt-oss-20b")
        assert provider.describe() == {"provider": "groq", "model": "openai/gpt-oss-20b", "temperature": 0.0}


class TestAgentHandle:
    def test_builds_an_openai_compatible_handle_for_groq(self, monkeypatch: pytest.MonkeyPatch) -> None:
        captured: dict[str, Any] = {}

        class FakeLLM:
            def __init__(self, **kwargs: Any) -> None:
                captured.update(kwargs)

        import crewai

        monkeypatch.setattr(crewai, "LLM", FakeLLM)
        GroqProvider(api_key="test-key", model="openai/gpt-oss-20b").as_agent_llm()

        assert captured["model"] == "openai/openai/gpt-oss-20b"
        assert captured["base_url"] == GROQ_BASE_URL
        assert captured["custom_openai"] is True
        assert captured["api_key"] == "test-key"
        assert captured["reasoning_effort"] == "low"
        assert captured["max_completion_tokens"] == 4096

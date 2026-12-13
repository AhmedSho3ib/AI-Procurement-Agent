"""Groq LLM provider backed by ``crewai.LLM`` through Groq's OpenAI-compatible API."""

from __future__ import annotations

from typing import Any

from src.stores.llm.LLMEnums import LLMProvider
from src.stores.llm.providers.CrewLLMProvider import CrewLLMProvider

__all__ = ["GROQ_BASE_URL", "GroqProvider"]

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MAX_COMPLETION_TOKENS = 4096


class GroqProvider(CrewLLMProvider):
    """Groq adapter (e.g. ``openai/gpt-oss-20b``)."""

    provider = LLMProvider.GROQ
    key_variable = "GROQ_API_KEY"
    model_variable = "GROQ_MODEL"

    def _build_llm(self) -> Any:
        from crewai import LLM

        options: dict[str, Any] = {
            "api_key": self._api_key,
            "base_url": GROQ_BASE_URL,
            "custom_openai": True,
            "temperature": self._temperature,
            "max_completion_tokens": MAX_COMPLETION_TOKENS,
        }
        if "gpt-oss" in self._model:
            options["reasoning_effort"] = "low"
        return LLM(model=f"openai/{self._model}", **options)

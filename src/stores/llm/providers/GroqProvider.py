"""Groq LLM provider backed by ``crewai.LLM`` through Groq's OpenAI-compatible API.

Groq is not a native CrewAI provider (it would need ``litellm``). Its
OpenAI-compatible endpoint works with CrewAI's native OpenAI client instead, so
no extra dependency is required.
"""

from __future__ import annotations

from typing import Any

from src.stores.llm.LLMEnums import LLMProvider
from src.stores.llm.providers.CrewLLMProvider import CrewLLMProvider

__all__ = ["GROQ_BASE_URL", "GroqProvider"]

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class GroqProvider(CrewLLMProvider):
    """Groq adapter (e.g. ``openai/gpt-oss-20b``)."""

    provider = LLMProvider.GROQ
    key_variable = "GROQ_API_KEY"
    model_variable = "GROQ_MODEL"

    def _build_llm(self) -> Any:
        from crewai import LLM

        # The ``openai/`` routing prefix is stripped by CrewAI, so Groq model ids
        # that themselves contain a slash (``openai/gpt-oss-20b``) survive intact.
        # ``custom_openai`` is honoured by ``LLM.__new__`` but absent from its typed signature.
        options: dict[str, Any] = {
            "api_key": self._api_key,
            "base_url": GROQ_BASE_URL,
            "custom_openai": True,
            "temperature": self._temperature,
        }
        return LLM(model=f"openai/{self._model}", **options)

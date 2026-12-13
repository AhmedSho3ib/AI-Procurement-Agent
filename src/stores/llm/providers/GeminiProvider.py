"""Google Gemini LLM provider backed by ``crewai.LLM`` (native Gemini support)."""

from __future__ import annotations

from typing import Any

from src.stores.llm.LLMEnums import LLMProvider
from src.stores.llm.providers.CrewLLMProvider import CrewLLMProvider

__all__ = ["GeminiProvider"]


class GeminiProvider(CrewLLMProvider):
    """Gemini adapter (``crewai.LLM`` speaks the native Gemini API)."""

    provider = LLMProvider.GEMINI
    key_variable = "GOOGLE_API_KEY"
    model_variable = "GOOGLE_MODEL"

    def _build_llm(self) -> Any:
        from crewai import LLM

        return LLM(
            model=f"google/{self._model}",
            api_key=self._api_key,
            temperature=self._temperature,
        )

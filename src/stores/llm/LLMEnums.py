"""LLM provider identifiers."""

from __future__ import annotations

from enum import StrEnum

__all__ = ["LLMProvider"]


class LLMProvider(StrEnum):
    """Supported LLM providers."""

    GEMINI = "gemini"
    GROQ = "groq"
    MOCK = "mock"

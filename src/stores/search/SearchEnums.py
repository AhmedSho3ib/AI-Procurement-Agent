"""Search provider identifiers."""

from __future__ import annotations

from enum import StrEnum

__all__ = ["SearchProvider"]


class SearchProvider(StrEnum):
    """Supported search providers."""

    TAVILY = "tavily"
    MCP = "mcp"
    MOCK = "mock"

"""The search provider contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.schemas.search import SearchResult
from src.stores.search.SearchEnums import SearchProvider

__all__ = ["SearchInterface"]


class SearchInterface(ABC):
    """Executes a search query and returns normalised results."""

    provider: SearchProvider

    @abstractmethod
    def search(self, query: str, *, max_results: int = 10) -> list[SearchResult]:
        """Execute ``query`` and return at most ``max_results`` results."""

    def describe(self) -> dict[str, Any]:
        """Secret-free provider information for health checks and traces."""
        return {"provider": self.provider.value}

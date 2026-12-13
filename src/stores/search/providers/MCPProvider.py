"""Search provider backed by the ``tavily_search`` tool of a remote MCP server."""

from __future__ import annotations

import json
from typing import Any

from src.schemas.search import SearchResult
from src.stores.mcp import MCPClient
from src.stores.search.providers.TavilyProvider import _coerce_score
from src.stores.search.SearchEnums import SearchProvider
from src.stores.search.SearchInterface import SearchInterface
from src.utils.exceptions import (
    ProviderError,
    ProviderResponseError,
    SearchProviderError,
    classify_provider_error,
)
from src.utils.logging import get_logger
from src.utils.retry import RetryPolicy, run_with_retry

__all__ = ["MCPProvider"]

logger = get_logger(__name__)

_TOOL = "tavily_search"
_MAX_RESULTS_LIMIT = 10  # enforced by the server


class MCPProvider(SearchInterface):
    """Web search through MCP."""

    provider = SearchProvider.MCP

    def __init__(
        self,
        client: MCPClient,
        *,
        max_retries: int = 3,
        retry_backoff_seconds: float = 0.5,
    ) -> None:
        self._client = client
        self._retry_policy = RetryPolicy(attempts=max_retries, backoff_seconds=retry_backoff_seconds)

    def describe(self) -> dict[str, Any]:
        return {"provider": self.provider.value, "server": self._client.url, "tool": _TOOL}

    def search(self, query: str, *, max_results: int = 10) -> list[SearchResult]:
        if not query or not query.strip():
            raise SearchProviderError("Search query must not be empty", provider=self.provider.value)
        limit = max(1, min(max_results, _MAX_RESULTS_LIMIT))

        def _call() -> str:
            try:
                return self._client.call_tool(_TOOL, {"query": query, "max_results": limit})
            except Exception as error:
                raise classify_provider_error(
                    error, provider=self.provider.value, operation="search", context={"query": query}
                ) from error

        try:
            text = run_with_retry(_call, self._retry_policy, description=f"search.mcp[{query[:60]}]")
        except ProviderError as error:
            raise SearchProviderError(str(error), context=dict(error.context), cause=error) from error

        try:
            payload = json.loads(text)
        except json.JSONDecodeError as error:
            raise SearchProviderError(
                "MCP search returned a non-JSON payload", provider=self.provider.value, cause=error
            ) from error
        return self._map_results(payload, query=query, limit=limit)

    def _map_results(self, payload: Any, *, query: str, limit: int) -> list[SearchResult]:
        raw = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(raw, list):
            raise ProviderResponseError(
                "MCP search payload has no 'results' list", provider=self.provider.value
            )
        mapped: list[SearchResult] = []
        for item in raw[:limit]:
            if not isinstance(item, dict):
                continue
            try:
                mapped.append(
                    SearchResult(
                        title=str(item.get("title") or ""),
                        url=str(item.get("url") or ""),
                        content=str(item.get("content") or ""),
                        score=_coerce_score(item.get("score")),
                        search_query=query,
                    )
                )
            except Exception:  # noqa: BLE001 - one bad row must not fail the batch
                logger.debug("search_result_skipped", extra={"provider": self.provider.value})
        return mapped

"""Scraping provider backed by the ``web_scraping_tool`` of a remote MCP server."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from src.schemas.products import ScrapedProduct
from src.stores.mcp import MCPClient
from src.stores.scraping.ScraperEnums import ScraperProvider
from src.stores.scraping.ScraperInterface import ScraperInterface
from src.utils.exceptions import (
    ProviderError,
    ScrapingError,
    classify_provider_error,
)
from src.utils.retry import RetryPolicy, run_with_retry

__all__ = ["MCPProvider"]

_TOOL = "web_scraping_tool"


class MCPProvider(ScraperInterface):
    """Single-product-page extraction through MCP."""

    provider = ScraperProvider.MCP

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

    def extract_product(self, url: str) -> ScrapedProduct:
        if not url or not url.strip():
            raise ScrapingError("A page URL is required for extraction", provider=self.provider.value)

        def _call() -> str:
            try:
                return self._client.call_tool(_TOOL, {"page_url": url})
            except Exception as error:
                raise classify_provider_error(
                    error, provider=self.provider.value, operation="extract_product", context={"url": url}
                ) from error

        try:
            text = run_with_retry(_call, self._retry_policy, description="scraping.mcp")
        except ProviderError as error:
            raise ScrapingError(str(error), context=dict(error.context), cause=error) from error

        return self._map_result(text, url=url)

    def _map_result(self, text: str, *, url: str) -> ScrapedProduct:
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as error:
            raise ScrapingError(
                "MCP scraping returned a non-JSON payload",
                provider=self.provider.value,
                context={"url": url},
                cause=error,
            ) from error

        details = payload.get("details") if isinstance(payload, dict) else None
        if not isinstance(details, dict):
            raise ScrapingError(
                "MCP scraping payload has no 'details' object",
                provider=self.provider.value,
                context={"url": url},
            )

        data = dict(details)
        # The server reports missing values as null; the local schema uses defaults instead.
        for field in ("product_url", "product_current_price"):
            if data.get(field) is None:
                data.pop(field, None)
        data["page_url"] = url
        data.setdefault("product_url", url)
        try:
            return ScrapedProduct.model_validate(data)
        except ValidationError as error:
            raise ScrapingError(
                "Scraped payload did not satisfy the product schema",
                provider=self.provider.value,
                context={"url": url, "validation_errors": error.error_count()},
                cause=error,
            ) from error

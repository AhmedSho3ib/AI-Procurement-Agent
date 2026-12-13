"""MCP-backed search and scraping providers (HTTP mocked, no network)."""

from __future__ import annotations

import json

import httpx
import pytest

from src.stores.mcp import MCPClient
from src.stores.scraping import ScraperFactory
from src.stores.scraping.providers.MCPProvider import MCPProvider as MCPScraper
from src.stores.search import SearchFactory
from src.stores.search.providers.MCPProvider import MCPProvider as MCPSearch
from src.utils.exceptions import ConfigurationError, ScrapingError, SearchProviderError
from tests.conftest import make_settings

URL = "https://mcp.example.test/mcp"


def _server(tool_outputs: dict[str, object], seen: list[dict] | None = None, sse: bool = False):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer secret"
        body = json.loads(request.content)
        if seen is not None:
            seen.append(body)
        if "id" not in body:
            return httpx.Response(202)
        if body["method"] == "initialize":
            result: dict = {"protocolVersion": "2025-03-26", "capabilities": {}}
        else:
            out = tool_outputs[body["params"]["name"]]
            result = (
                {"content": [{"type": "text", "text": out["error"]}], "isError": True}
                if isinstance(out, dict) and "error" in out
                else {"content": [{"type": "text", "text": json.dumps(out)}]}
            )
        message = {"jsonrpc": "2.0", "id": body["id"], "result": result}
        if sse:
            return httpx.Response(
                200, headers={"content-type": "text/event-stream"}, text=f"event: message\ndata: {json.dumps(message)}\n\n"
            )
        return httpx.Response(200, json=message)

    return MCPClient(URL, "secret", transport=httpx.MockTransport(handler))


class TestMCPSearch:
    @pytest.mark.parametrize("sse", [False, True])
    def test_maps_results_and_initializes_once(self, sse: bool) -> None:
        seen: list[dict] = []
        payload = {"results": [{"title": "T", "url": "https://a.test/p", "content": "c", "score": 0.9}]}
        provider = MCPSearch(_server({"tavily_search": payload}, seen, sse=sse))
        provider.search("laptop", max_results=50)
        results = provider.search("laptop")
        assert results[0].url == "https://a.test/p" and results[0].search_query == "laptop"
        methods = [m["method"] for m in seen]
        assert methods.count("initialize") == 1
        call = next(m for m in seen if m["method"] == "tools/call")
        assert call["params"]["arguments"] == {"query": "laptop", "max_results": 10}  # clamped

    def test_tool_error_becomes_search_error(self) -> None:
        provider = MCPSearch(_server({"tavily_search": {"error": "Tavily rate limit"}}), max_retries=1)
        with pytest.raises(SearchProviderError):
            provider.search("x")


class TestMCPScraper:
    def test_maps_details_and_tolerates_nulls(self) -> None:
        payload = {
            "page_url": "https://a.test/p",
            "details": {
                "page_url": "https://a.test/p",
                "product_title": "Laptop",
                "product_url": None,
                "product_current_price": None,
                "product_specs": [{"specification_name": "RAM", "specification_value": "16GB"}],
            },
        }
        product = MCPScraper(_server({"web_scraping_tool": payload})).extract_product("https://a.test/p")
        assert product.product_title == "Laptop"
        assert product.product_current_price == 0.0
        assert product.product_url == "https://a.test/p"

    def test_missing_details_is_an_error(self) -> None:
        provider = MCPScraper(_server({"web_scraping_tool": {"page_url": "u"}}), max_retries=1)
        with pytest.raises(ScrapingError):
            provider.extract_product("https://a.test/p")


class TestWiring:
    def test_factories_build_mcp_providers(self) -> None:
        settings = make_settings(search_provider="mcp", scraper_provider="mcp", mcp_api_key="k")
        assert SearchFactory.create(settings).provider.value == "mcp"
        assert ScraperFactory.create(settings).provider.value == "mcp"

    def test_mcp_requires_api_key(self) -> None:
        with pytest.raises(ValueError):
            make_settings(search_provider="mcp")

    def test_client_requires_key(self) -> None:
        with pytest.raises(ConfigurationError):
            MCPClient(URL, None)

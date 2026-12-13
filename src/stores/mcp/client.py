"""Minimal synchronous MCP client over Streamable HTTP (JSON-RPC 2.0).

Only what the procurement agent needs: ``initialize`` + ``tools/call``. It works
with stateless deployments (e.g. Vercel, no session id) and stateful ones (the
``Mcp-Session-Id`` header is captured and echoed when the server issues one).
"""

from __future__ import annotations

import json
import threading
from typing import Any

import httpx
from pydantic import SecretStr

from src.utils.exceptions import ConfigurationError, ProviderResponseError
from src.utils.logging import get_logger

__all__ = ["MCPClient", "MCPToolError"]

logger = get_logger(__name__)

_PROTOCOL_VERSION = "2025-03-26"


class MCPToolError(ProviderResponseError):
    """The MCP server executed the tool and reported ``isError``."""

    code = "mcp_tool_error"


class MCPClient:
    """Call tools on a remote MCP server with bearer authentication."""

    def __init__(
        self,
        url: str,
        api_key: SecretStr | str | None,
        *,
        timeout_seconds: float = 60.0,
        provider: str = "mcp",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        key = api_key.get_secret_value() if isinstance(api_key, SecretStr) else api_key
        if not url or not url.strip():
            raise ConfigurationError(
                "MCP_SERVER_URL is required for the mcp provider", context={"provider": provider}
            )
        if not key or not key.strip():
            raise ConfigurationError(
                "MCP_API_KEY is required for the mcp provider", context={"provider": provider}
            )

        self._url = url.strip()
        self._provider = provider
        self._headers = {
            "Authorization": f"Bearer {key.strip()}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        self._http = httpx.Client(timeout=timeout_seconds, transport=transport)
        self._lock = threading.Lock()
        self._session_id: str | None = None
        self._protocol_version: str = _PROTOCOL_VERSION
        self._initialized = False
        self._next_id = 0

    @property
    def url(self) -> str:
        return self._url

    def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        """Invoke ``name`` and return its concatenated text content."""
        self._ensure_initialized()
        result = self._rpc("tools/call", {"name": name, "arguments": arguments})
        text = "".join(
            str(block.get("text", ""))
            for block in (result.get("content") or [])
            if isinstance(block, dict) and block.get("type") == "text"
        )
        if result.get("isError"):
            raise MCPToolError(
                text or f"MCP tool '{name}' failed",
                provider=self._provider,
                context={"tool": name},
            )
        return text

    # -- protocol -----------------------------------------------------------------

    def _ensure_initialized(self) -> None:
        with self._lock:
            if self._initialized:
                return
            result = self._rpc(
                "initialize",
                {
                    "protocolVersion": _PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "ai-procurement-agent", "version": "1.0"},
                },
            )
            self._protocol_version = str(result.get("protocolVersion") or _PROTOCOL_VERSION)
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
            self._initialized = True

    def _rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self._next_id += 1
        request_id = self._next_id
        response = self._post({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        message = self._decode(response, request_id)
        if "error" in message:
            error = message["error"] or {}
            raise ProviderResponseError(
                f"MCP server returned an error for {method}: {error.get('message', 'unknown error')}",
                provider=self._provider,
                context={"method": method, "code": error.get("code")},
            )
        result = message.get("result")
        if not isinstance(result, dict):
            raise ProviderResponseError(
                f"MCP server returned no result for {method}",
                provider=self._provider,
                context={"method": method},
            )
        return result

    def _post(self, payload: dict[str, Any]) -> httpx.Response:
        headers = dict(self._headers)
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        if self._initialized or payload.get("method") == "notifications/initialized":
            headers["MCP-Protocol-Version"] = self._protocol_version
        response = self._http.post(self._url, json=payload, headers=headers)
        response.raise_for_status()
        session_id = response.headers.get("mcp-session-id")
        if session_id:
            self._session_id = session_id
        return response

    def _decode(self, response: httpx.Response, request_id: int) -> dict[str, Any]:
        """Parse either a JSON body or an SSE stream into the matching JSON-RPC reply."""
        body = response.text
        if "text/event-stream" in response.headers.get("content-type", ""):
            lines = (line[5:].strip() for line in body.splitlines() if line.startswith("data:"))
            candidates = [line for line in lines if line]
        else:
            candidates = [body]
        for raw in candidates:
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(message, dict) and message.get("id") == request_id:
                return message
        raise ProviderResponseError(
            "MCP server returned an unparsable response",
            provider=self._provider,
            context={"status_code": response.status_code},
        )

    def close(self) -> None:
        self._http.close()

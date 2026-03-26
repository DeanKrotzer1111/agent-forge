"""Generic HTTP API caller tool."""

from __future__ import annotations

import json
from typing import Any

import httpx

from .base import BaseTool


class APICallerTool(BaseTool):
    """Make HTTP requests to external APIs.

    Supports GET, POST, PUT, PATCH, DELETE methods with
    custom headers and JSON/form body.
    """

    @property
    def name(self) -> str:
        return "api_caller"

    @property
    def description(self) -> str:
        return (
            "Make an HTTP request to an API endpoint. "
            "Supports GET, POST, PUT, PATCH, DELETE methods. "
            "Returns the response status code, headers, and body."
        )

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "method": {
                    "type": "string",
                    "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"],
                    "description": "HTTP method",
                },
                "url": {
                    "type": "string",
                    "description": "Full URL to call",
                },
                "headers": {
                    "type": "object",
                    "description": "Request headers (key-value pairs)",
                    "additionalProperties": {"type": "string"},
                    "default": {},
                },
                "body": {
                    "type": "object",
                    "description": "Request body (sent as JSON)",
                    "default": {},
                },
                "params": {
                    "type": "object",
                    "description": "URL query parameters",
                    "additionalProperties": {"type": "string"},
                    "default": {},
                },
            },
            "required": ["method", "url"],
        }

    @property
    def timeout(self) -> float:
        return 30.0

    async def execute(self, **kwargs: Any) -> str:
        method: str = kwargs["method"].upper()
        url: str = kwargs["url"]
        headers: dict[str, str] = kwargs.get("headers", {})
        body: dict[str, Any] = kwargs.get("body", {})
        params: dict[str, str] = kwargs.get("params", {})

        # Safety: block requests to private IPs
        blocked_prefixes = ("http://127.", "http://localhost", "http://0.", "http://10.", "http://192.168.")
        if any(url.lower().startswith(p) for p in blocked_prefixes):
            return "Error: Requests to private/local addresses are blocked for security."

        try:
            async with httpx.AsyncClient(timeout=25.0, follow_redirects=True) as client:
                response = await client.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=body if body and method in ("POST", "PUT", "PATCH") else None,
                    params=params,
                )

            # Format response
            response_body = response.text[:5000]  # Limit response size
            try:
                parsed = response.json()
                response_body = json.dumps(parsed, indent=2)[:5000]
            except (json.JSONDecodeError, ValueError):
                pass

            return (
                f"HTTP {response.status_code} {response.reason_phrase}\n"
                f"Content-Type: {response.headers.get('content-type', 'unknown')}\n\n"
                f"{response_body}"
            )

        except httpx.TimeoutException:
            return f"Error: Request to {url} timed out"
        except httpx.RequestError as exc:
            return f"Error: Request failed - {exc}"

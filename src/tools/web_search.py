"""Web search tool using DuckDuckGo or SerpAPI."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote_plus

import httpx

from .base import BaseTool


class WebSearchTool(BaseTool):
    """Search the web using DuckDuckGo Instant Answer API or SerpAPI.

    If SERPAPI_KEY is set, uses SerpAPI for richer results.
    Otherwise, falls back to DuckDuckGo's free API.
    """

    @property
    def name(self) -> str:
        return "web_search"

    @property
    def description(self) -> str:
        return "Search the web for information. Returns a list of relevant results with titles, URLs, and snippets."

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query",
                },
                "num_results": {
                    "type": "integer",
                    "description": "Number of results to return (default 5)",
                    "default": 5,
                },
            },
            "required": ["query"],
        }

    @property
    def timeout(self) -> float:
        return 15.0

    async def execute(self, **kwargs: Any) -> str:
        query: str = kwargs["query"]
        num_results: int = kwargs.get("num_results", 5)

        serpapi_key = os.environ.get("SERPAPI_KEY")
        if serpapi_key:
            return await self._search_serpapi(query, num_results, serpapi_key)
        return await self._search_duckduckgo(query, num_results)

    async def _search_duckduckgo(self, query: str, num_results: int) -> str:
        """Search using DuckDuckGo's HTML endpoint and parse results."""
        url = "https://html.duckduckgo.com/html/"
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            response = await client.post(url, data={"q": query})
            response.raise_for_status()

        # Parse results from HTML (simple extraction)
        html = response.text
        results: list[str] = []
        # Extract result snippets between class="result__snippet"
        parts = html.split('class="result__snippet"')
        for i, part in enumerate(parts[1 : num_results + 1], 1):
            # Get snippet text
            snippet_end = part.find("</a>")
            if snippet_end == -1:
                snippet_end = part.find("</td>")
            snippet = part[:snippet_end] if snippet_end != -1 else part[:200]
            # Clean HTML tags
            import re
            snippet = re.sub(r"<[^>]+>", "", snippet).strip()

            # Try to get title and URL from earlier in the result block
            title_part = parts[i - 1] if i - 1 < len(parts) else ""
            title_match = re.search(r'class="result__a"[^>]*>([^<]+)', title_part)
            url_match = re.search(r'href="([^"]+)"', title_part)
            title = title_match.group(1) if title_match else f"Result {i}"
            link = url_match.group(1) if url_match else ""

            results.append(f"{i}. {title}\n   URL: {link}\n   {snippet}")

        if not results:
            return f"No results found for: {query}"

        return f"Search results for '{query}':\n\n" + "\n\n".join(results)

    async def _search_serpapi(self, query: str, num_results: int, api_key: str) -> str:
        """Search using SerpAPI for structured results."""
        url = "https://serpapi.com/search.json"
        params = {
            "q": query,
            "api_key": api_key,
            "num": num_results,
            "engine": "google",
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

        results: list[str] = []
        for i, item in enumerate(data.get("organic_results", [])[:num_results], 1):
            title = item.get("title", "No title")
            link = item.get("link", "")
            snippet = item.get("snippet", "No description")
            results.append(f"{i}. {title}\n   URL: {link}\n   {snippet}")

        if not results:
            return f"No results found for: {query}"

        return f"Search results for '{query}':\n\n" + "\n\n".join(results)

"""Tool execution engine with validation, timeout, and error handling."""

from __future__ import annotations

import asyncio
import time
import traceback
from typing import Any

from .types import ToolCall, ToolResult
from ..tools.registry import ToolRegistry
from ..observability.logger import get_logger

logger = get_logger(__name__)

DEFAULT_TIMEOUT_SECONDS = 30.0


class Executor:
    """Executes tool calls by looking them up in the registry,
    validating arguments, and handling timeouts and errors."""

    def __init__(
        self,
        registry: ToolRegistry,
        default_timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self.registry = registry
        self.default_timeout = default_timeout

    async def execute(self, tool_call: ToolCall) -> ToolResult:
        """Execute a single tool call and return the result.

        Validates arguments against the tool's JSON schema, runs the
        tool with a timeout, and wraps any errors.
        """
        start = time.monotonic()

        # Look up tool
        tool = self.registry.get(tool_call.name)
        if tool is None:
            return ToolResult(
                tool_call_id=tool_call.id,
                tool_name=tool_call.name,
                output="",
                error=f"Unknown tool: {tool_call.name}",
                latency_ms=(time.monotonic() - start) * 1000,
            )

        # Validate arguments
        validation_error = self.registry.validate_args(tool_call.name, tool_call.arguments)
        if validation_error:
            return ToolResult(
                tool_call_id=tool_call.id,
                tool_name=tool_call.name,
                output="",
                error=f"Argument validation failed: {validation_error}",
                latency_ms=(time.monotonic() - start) * 1000,
            )

        # Execute with timeout
        timeout = getattr(tool, "timeout", self.default_timeout)
        try:
            output = await asyncio.wait_for(
                tool.execute(**tool_call.arguments),
                timeout=timeout,
            )
            latency = (time.monotonic() - start) * 1000
            logger.info(
                "Tool %s executed in %.1fms",
                tool_call.name,
                latency,
            )
            return ToolResult(
                tool_call_id=tool_call.id,
                tool_name=tool_call.name,
                output=str(output),
                latency_ms=latency,
            )

        except asyncio.TimeoutError:
            latency = (time.monotonic() - start) * 1000
            logger.warning("Tool %s timed out after %.1fs", tool_call.name, timeout)
            return ToolResult(
                tool_call_id=tool_call.id,
                tool_name=tool_call.name,
                output="",
                error=f"Tool execution timed out after {timeout}s",
                latency_ms=latency,
            )

        except Exception as exc:
            latency = (time.monotonic() - start) * 1000
            tb = traceback.format_exc()
            logger.error("Tool %s failed: %s\n%s", tool_call.name, exc, tb)
            return ToolResult(
                tool_call_id=tool_call.id,
                tool_name=tool_call.name,
                output="",
                error=f"{type(exc).__name__}: {exc}",
                latency_ms=latency,
            )

    async def execute_batch(
        self,
        tool_calls: list[ToolCall],
        parallel: bool = False,
    ) -> list[ToolResult]:
        """Execute multiple tool calls, optionally in parallel."""
        if parallel:
            tasks = [self.execute(tc) for tc in tool_calls]
            return await asyncio.gather(*tasks)
        results = []
        for tc in tool_calls:
            results.append(await self.execute(tc))
        return results

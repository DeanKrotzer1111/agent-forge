"""Shared pytest fixtures for Agent Forge tests."""

from __future__ import annotations

import os
import sys
import tempfile
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

# Ensure src is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.core.types import AgentConfig, ToolCall, ToolResult, TokenUsage
from src.tools.base import BaseTool
from src.tools.registry import ToolRegistry
from src.memory.short_term import ShortTermMemory
from src.memory.long_term import LongTermMemory


class EchoTool(BaseTool):
    """A simple tool that echoes its input, used for testing."""

    @property
    def name(self) -> str:
        return "echo"

    @property
    def description(self) -> str:
        return "Echoes the input message back."

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "Message to echo"},
            },
            "required": ["message"],
        }

    async def execute(self, **kwargs: Any) -> str:
        return f"Echo: {kwargs['message']}"


class FailTool(BaseTool):
    """A tool that always fails, used for error handling tests."""

    @property
    def name(self) -> str:
        return "fail"

    @property
    def description(self) -> str:
        return "Always raises an error."

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {},
        }

    async def execute(self, **kwargs: Any) -> str:
        raise RuntimeError("Intentional test failure")


class SlowTool(BaseTool):
    """A tool that takes a long time, used for timeout tests."""

    @property
    def name(self) -> str:
        return "slow"

    @property
    def description(self) -> str:
        return "A slow tool for timeout testing."

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {},
        }

    @property
    def timeout(self) -> float:
        return 0.1  # Very short timeout for tests

    async def execute(self, **kwargs: Any) -> str:
        import asyncio
        await asyncio.sleep(10)  # Will be killed by timeout
        return "should not reach here"


@pytest.fixture
def echo_tool() -> EchoTool:
    return EchoTool()


@pytest.fixture
def fail_tool() -> FailTool:
    return FailTool()


@pytest.fixture
def slow_tool() -> SlowTool:
    return SlowTool()


@pytest.fixture
def registry(echo_tool: EchoTool, fail_tool: FailTool, slow_tool: SlowTool) -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(echo_tool)
    reg.register(fail_tool)
    reg.register(slow_tool)
    return reg


@pytest.fixture
def agent_config() -> AgentConfig:
    return AgentConfig(
        name="test-agent",
        max_steps=5,
        token_budget=10_000,
    )


@pytest.fixture
def short_term_memory() -> ShortTermMemory:
    return ShortTermMemory(max_messages=10)


@pytest.fixture
def long_term_memory(tmp_path: Any) -> LongTermMemory:
    db_path = str(tmp_path / "test_memory.db")
    mem = LongTermMemory(db_path=db_path)
    yield mem
    mem.close()

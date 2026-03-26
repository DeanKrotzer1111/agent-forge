"""Tests for the core Agent class."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Any

import pytest

from src.core.agent import Agent
from src.core.types import AgentConfig, AgentState, AgentResult, TokenUsage
from src.tools.registry import ToolRegistry


def _make_mock_response(
    text: str = "Done.",
    tool_use: list[dict[str, Any]] | None = None,
    stop_reason: str = "end_turn",
    input_tokens: int = 100,
    output_tokens: int = 50,
) -> MagicMock:
    """Create a mock Anthropic API response."""
    response = MagicMock()
    content = []

    if text:
        text_block = MagicMock()
        text_block.type = "text"
        text_block.text = text
        content.append(text_block)

    for tu in (tool_use or []):
        tool_block = MagicMock()
        tool_block.type = "tool_use"
        tool_block.id = tu.get("id", "tool_123")
        tool_block.name = tu.get("name", "echo")
        tool_block.input = tu.get("input", {})
        content.append(tool_block)

    response.content = content
    response.stop_reason = stop_reason
    response.usage = MagicMock()
    response.usage.input_tokens = input_tokens
    response.usage.output_tokens = output_tokens
    return response


@pytest.fixture
def agent(registry: ToolRegistry, agent_config: AgentConfig) -> Agent:
    return Agent(config=agent_config, tool_registry=registry)


class TestAgentRun:
    """Tests for the agent run loop."""

    @pytest.mark.asyncio
    async def test_simple_text_response(self, agent: Agent) -> None:
        """Agent should return text when LLM responds without tool calls."""
        mock_resp = _make_mock_response(text="Hello! I can help you.")

        with patch.object(agent._client.messages, "create", new_callable=AsyncMock, return_value=mock_resp):
            result = await agent.run("Say hello")

        assert result.output == "Hello! I can help you."
        assert result.steps_taken == 1
        assert result.state == AgentState.COMPLETE
        assert result.error is None

    @pytest.mark.asyncio
    async def test_tool_call_and_response(self, agent: Agent) -> None:
        """Agent should execute tool calls and then return final text."""
        # First response: tool call
        tool_resp = _make_mock_response(
            text="Let me echo that.",
            tool_use=[{"id": "tc_1", "name": "echo", "input": {"message": "test"}}],
        )
        # Second response: final text
        final_resp = _make_mock_response(text="The echo returned: test")

        call_count = 0

        async def mock_create(**kwargs: Any) -> MagicMock:
            nonlocal call_count
            call_count += 1
            return tool_resp if call_count == 1 else final_resp

        with patch.object(agent._client.messages, "create", side_effect=mock_create):
            result = await agent.run("Echo the word test")

        assert result.output == "The echo returned: test"
        assert result.steps_taken == 2
        assert len(result.tool_calls) == 1
        assert result.tool_calls[0].name == "echo"

    @pytest.mark.asyncio
    async def test_max_steps_limit(self, agent: Agent) -> None:
        """Agent should stop when max_steps is reached."""
        # Always respond with a tool call to force looping
        tool_resp = _make_mock_response(
            text="Calling tool...",
            tool_use=[{"id": "tc_loop", "name": "echo", "input": {"message": "loop"}}],
        )

        with patch.object(agent._client.messages, "create", new_callable=AsyncMock, return_value=tool_resp):
            result = await agent.run("Loop forever")

        assert result.steps_taken == agent.config.max_steps

    @pytest.mark.asyncio
    async def test_error_handling(self, agent: Agent) -> None:
        """Agent should handle tool execution errors gracefully."""
        # First response: call the failing tool
        tool_resp = _make_mock_response(
            text="Trying fail tool.",
            tool_use=[{"id": "tc_fail", "name": "fail", "input": {}}],
        )
        # Second response: acknowledge the error
        final_resp = _make_mock_response(text="The tool failed, sorry.")

        call_count = 0

        async def mock_create(**kwargs: Any) -> MagicMock:
            nonlocal call_count
            call_count += 1
            return tool_resp if call_count == 1 else final_resp

        with patch.object(agent._client.messages, "create", side_effect=mock_create):
            result = await agent.run("Try the fail tool")

        assert result.state == AgentState.COMPLETE
        # The tool result should have an error
        assert any(not tr.success for tr in result.tool_results)

    @pytest.mark.asyncio
    async def test_tool_timeout(self, agent: Agent) -> None:
        """Agent should handle tool timeouts."""
        tool_resp = _make_mock_response(
            text="Calling slow tool.",
            tool_use=[{"id": "tc_slow", "name": "slow", "input": {}}],
        )
        final_resp = _make_mock_response(text="Tool timed out.")

        call_count = 0

        async def mock_create(**kwargs: Any) -> MagicMock:
            nonlocal call_count
            call_count += 1
            return tool_resp if call_count == 1 else final_resp

        with patch.object(agent._client.messages, "create", side_effect=mock_create):
            result = await agent.run("Call the slow tool")

        assert result.state == AgentState.COMPLETE
        timeout_results = [tr for tr in result.tool_results if "timed out" in (tr.error or "")]
        assert len(timeout_results) == 1

    @pytest.mark.asyncio
    async def test_token_tracking(self, agent: Agent) -> None:
        """Agent should track token usage."""
        mock_resp = _make_mock_response(
            text="Hello!",
            input_tokens=200,
            output_tokens=50,
        )

        with patch.object(agent._client.messages, "create", new_callable=AsyncMock, return_value=mock_resp):
            result = await agent.run("Hi")

        assert result.total_tokens.input_tokens == 200
        assert result.total_tokens.output_tokens == 50
        assert result.total_tokens.total == 250

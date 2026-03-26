"""Main Agent class implementing the think-act-observe loop."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Callable, Optional

import anthropic

from .types import (
    AgentConfig,
    AgentEvent,
    AgentResult,
    AgentState,
    Message,
    Role,
    Task,
    TokenUsage,
    ToolCall,
    ToolResult,
)
from .executor import Executor
from ..memory.short_term import ShortTermMemory
from ..observability.tracer import Tracer
from ..observability.metrics import MetricsCollector
from ..observability.logger import get_logger
from ..tools.registry import ToolRegistry

logger = get_logger(__name__)


class Agent:
    """Multi-tool AI agent with a think-act-observe loop.

    Uses Anthropic's tool_use API to decide which tools to call,
    executes them, and feeds results back to the LLM until the
    task is complete or limits are hit.
    """

    def __init__(
        self,
        config: AgentConfig,
        tool_registry: ToolRegistry,
        memory: Optional[ShortTermMemory] = None,
        tracer: Optional[Tracer] = None,
        metrics: Optional[MetricsCollector] = None,
        event_callback: Optional[Callable[[AgentEvent], Any]] = None,
    ) -> None:
        self.config = config
        self.tool_registry = tool_registry
        self.memory = memory or ShortTermMemory(max_messages=50)
        self.tracer = tracer or Tracer(agent_id=config.id)
        self.metrics = metrics or MetricsCollector()
        self.executor = Executor(tool_registry)
        self._event_callback = event_callback
        self._state = AgentState.IDLE
        self._client = anthropic.AsyncAnthropic()
        self._total_tokens = TokenUsage()

    @property
    def state(self) -> AgentState:
        return self._state

    async def _emit_event(self, event_type: str, task_id: str, data: dict[str, Any] | None = None) -> None:
        """Emit an agent event for observability / streaming."""
        event = AgentEvent(
            event_type=event_type,
            agent_id=self.config.id,
            task_id=task_id,
            data=data or {},
        )
        self.tracer.record_event(event)
        if self._event_callback:
            result = self._event_callback(event)
            if asyncio.iscoroutine(result):
                await result

    def _set_state(self, new_state: AgentState, task_id: str) -> None:
        old = self._state
        self._state = new_state
        logger.info("Agent %s state: %s -> %s", self.config.id, old.value, new_state.value)
        asyncio.ensure_future(
            self._emit_event("state_change", task_id, {"old": old.value, "new": new_state.value})
        )

    def _build_anthropic_messages(self) -> list[dict[str, Any]]:
        """Convert internal messages to Anthropic API format."""
        api_messages: list[dict[str, Any]] = []
        for msg in self.memory.get_context():
            if msg.role == Role.USER:
                api_messages.append({"role": "user", "content": msg.content})
            elif msg.role == Role.ASSISTANT:
                content_blocks: list[dict[str, Any]] = []
                if msg.content:
                    content_blocks.append({"type": "text", "text": msg.content})
                for tc in msg.tool_calls:
                    content_blocks.append({
                        "type": "tool_use",
                        "id": tc.id,
                        "name": tc.name,
                        "input": tc.arguments,
                    })
                api_messages.append({"role": "assistant", "content": content_blocks})
            elif msg.role == Role.TOOL:
                tool_results = []
                for tr in msg.tool_results:
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tr.tool_call_id,
                        "content": tr.output if tr.success else f"Error: {tr.error}",
                        "is_error": not tr.success,
                    })
                api_messages.append({"role": "user", "content": tool_results})
        return api_messages

    def _get_tool_schemas(self) -> list[dict[str, Any]]:
        """Get tool schemas for the Anthropic API."""
        schemas = []
        for tool in self.tool_registry.list_tools():
            if self.config.tool_names and tool["name"] not in self.config.tool_names:
                continue
            schemas.append({
                "name": tool["name"],
                "description": tool["description"],
                "input_schema": tool["parameters_schema"],
            })
        return schemas

    async def _think(self, task_id: str) -> tuple[str, list[ToolCall], TokenUsage]:
        """Call the LLM and parse its response into text + tool calls."""
        self._set_state(AgentState.THINKING, task_id)
        messages = self._build_anthropic_messages()
        tools = self._get_tool_schemas()

        start = time.monotonic()
        response = await self._client.messages.create(
            model=self.config.model,
            max_tokens=4096,
            temperature=self.config.temperature,
            system=self.config.system_prompt,
            messages=messages,
            tools=tools if tools else anthropic.NOT_GIVEN,
        )
        latency = (time.monotonic() - start) * 1000

        usage = TokenUsage(
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
        self._total_tokens.input_tokens += usage.input_tokens
        self._total_tokens.output_tokens += usage.output_tokens
        self.metrics.record_llm_call(usage, latency)

        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(
                    id=block.id,
                    name=block.name,
                    arguments=block.input if isinstance(block.input, dict) else {},
                ))

        text = "\n".join(text_parts)
        stop_reason = response.stop_reason

        await self._emit_event("message", task_id, {
            "text": text,
            "tool_calls": [tc.model_dump() for tc in tool_calls],
            "stop_reason": stop_reason,
            "tokens": usage.model_dump(),
            "latency_ms": latency,
        })

        return text, tool_calls, usage

    async def _act(self, tool_calls: list[ToolCall], task_id: str) -> list[ToolResult]:
        """Execute all tool calls."""
        self._set_state(AgentState.EXECUTING, task_id)
        results: list[ToolResult] = []
        for tc in tool_calls:
            await self._emit_event("tool_call", task_id, {
                "tool_call_id": tc.id,
                "name": tc.name,
                "arguments": tc.arguments,
            })
            result = await self.executor.execute(tc)
            results.append(result)
            self.metrics.record_tool_call(tc.name, result.latency_ms, result.success)
            await self._emit_event("tool_result", task_id, {
                "tool_call_id": tc.id,
                "name": tc.name,
                "output": result.output[:500],
                "error": result.error,
                "latency_ms": result.latency_ms,
            })
        return results

    async def run(self, task: str, task_id: str | None = None) -> AgentResult:
        """Execute the agent loop for the given task.

        The loop is: think (LLM call) -> act (tool execution) -> observe (feed results back).
        Continues until the LLM stops requesting tools, or limits are hit.
        """
        import uuid as _uuid

        task_id = task_id or _uuid.uuid4().hex
        started_at = datetime.now(timezone.utc)
        start_time = time.monotonic()
        all_tool_calls: list[ToolCall] = []
        all_tool_results: list[ToolResult] = []
        steps = 0
        error_msg: str | None = None
        final_output = ""

        self._total_tokens = TokenUsage()
        self.memory.add(Message(role=Role.USER, content=task))
        await self._emit_event("state_change", task_id, {"new": "running"})

        try:
            while steps < self.config.max_steps:
                if self._total_tokens.total > self.config.token_budget:
                    logger.warning("Token budget exhausted (%d/%d)", self._total_tokens.total, self.config.token_budget)
                    break

                # Think
                retries = 0
                while True:
                    try:
                        text, tool_calls, usage = await self._think(task_id)
                        break
                    except (anthropic.APIError, anthropic.APIConnectionError) as exc:
                        retries += 1
                        if retries > self.config.max_retries:
                            raise
                        logger.warning("LLM call failed (attempt %d/%d): %s", retries, self.config.max_retries, exc)
                        await asyncio.sleep(self.config.retry_delay * retries)

                # Record assistant message
                assistant_msg = Message(role=Role.ASSISTANT, content=text, tool_calls=tool_calls)
                self.memory.add(assistant_msg)
                steps += 1

                # If no tool calls, the agent is done
                if not tool_calls:
                    final_output = text
                    break

                all_tool_calls.extend(tool_calls)

                # Act
                results = await self._act(tool_calls, task_id)
                all_tool_results.extend(results)

                # Observe - feed results back
                tool_msg = Message(role=Role.TOOL, tool_results=results)
                self.memory.add(tool_msg)

                final_output = text

            self._set_state(AgentState.COMPLETE, task_id)

        except Exception as exc:
            error_msg = str(exc)
            logger.error("Agent %s error: %s", self.config.id, error_msg, exc_info=True)
            self._set_state(AgentState.ERROR, task_id)
            final_output = f"Error: {error_msg}"

        elapsed = (time.monotonic() - start_time) * 1000
        result = AgentResult(
            task_id=task_id,
            agent_id=self.config.id,
            output=final_output,
            steps_taken=steps,
            total_tokens=self._total_tokens,
            messages=self.memory.get_context(),
            tool_calls=all_tool_calls,
            tool_results=all_tool_results,
            state=self._state,
            error=error_msg,
            latency_ms=elapsed,
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
        )
        await self._emit_event("complete", task_id, {
            "output": final_output[:500],
            "steps": steps,
            "tokens": self._total_tokens.model_dump(),
            "latency_ms": elapsed,
        })
        return result

    async def run_stream(self, task: str) -> AsyncIterator[AgentEvent]:
        """Run the agent and yield events as they happen."""
        events: list[AgentEvent] = []
        original_cb = self._event_callback

        async def capture(event: AgentEvent) -> None:
            events.append(event)
            if original_cb:
                result = original_cb(event)
                if asyncio.iscoroutine(result):
                    await result

        self._event_callback = capture
        run_task = asyncio.create_task(self.run(task))

        yielded = 0
        while not run_task.done():
            await asyncio.sleep(0.05)
            while yielded < len(events):
                yield events[yielded]
                yielded += 1

        # Yield remaining events
        await run_task
        while yielded < len(events):
            yield events[yielded]
            yielded += 1

        self._event_callback = original_cb

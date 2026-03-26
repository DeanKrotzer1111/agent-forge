"""Task decomposition and planning using LLM."""

from __future__ import annotations

import json
import time
from typing import Any, Optional

import anthropic

from .types import AgentConfig, Step, StepStatus, Task, TokenUsage
from ..observability.logger import get_logger
from ..tools.registry import ToolRegistry

logger = get_logger(__name__)

PLANNING_SYSTEM_PROMPT = """You are a planning agent. Given a complex task, decompose it into a list of ordered steps.

Each step should be a concrete action. If a step requires a tool, specify the tool name and arguments.

Available tools:
{tools}

Respond with a JSON array of steps. Each step has:
- "description": what this step does
- "tool_name": tool to use (null if no tool needed, e.g. pure reasoning)
- "tool_args": arguments for the tool (empty dict if no tool)
- "dependencies": list of step indices (0-based) this step depends on

Example:
[
  {{"description": "Search for information about X", "tool_name": "web_search", "tool_args": {{"query": "X"}}, "dependencies": []}},
  {{"description": "Analyze the search results", "tool_name": null, "tool_args": {{}}, "dependencies": [0]}},
  {{"description": "Write a summary", "tool_name": "file_write", "tool_args": {{"path": "summary.txt"}}, "dependencies": [1]}}
]

Only output the JSON array. No additional text."""


class Planner:
    """Decomposes complex tasks into ordered steps using LLM reasoning."""

    def __init__(
        self,
        config: Optional[AgentConfig] = None,
        tool_registry: Optional[ToolRegistry] = None,
    ) -> None:
        self.config = config or AgentConfig(name="planner")
        self.tool_registry = tool_registry or ToolRegistry()
        self._client = anthropic.AsyncAnthropic()

    def _build_tools_description(self) -> str:
        tools = self.tool_registry.list_tools()
        if not tools:
            return "No tools available."
        lines = []
        for t in tools:
            params = json.dumps(t["parameters_schema"].get("properties", {}), indent=2)
            lines.append(f"- {t['name']}: {t['description']}\n  Parameters: {params}")
        return "\n".join(lines)

    async def plan(self, task_description: str) -> Task:
        """Create an execution plan for the given task.

        Calls the LLM to decompose the task into ordered steps with
        tool assignments and dependencies.
        """
        tools_desc = self._build_tools_description()
        system = PLANNING_SYSTEM_PROMPT.format(tools=tools_desc)

        start = time.monotonic()
        response = await self._client.messages.create(
            model=self.config.model,
            max_tokens=4096,
            temperature=0.0,
            system=system,
            messages=[{"role": "user", "content": task_description}],
        )
        latency = (time.monotonic() - start) * 1000

        raw_text = ""
        for block in response.content:
            if block.type == "text":
                raw_text += block.text

        logger.info("Planning completed in %.1fms, tokens: %d", latency, response.usage.input_tokens + response.usage.output_tokens)

        steps = self._parse_steps(raw_text)
        task = Task(description=task_description, steps=steps)
        return task

    def _parse_steps(self, raw: str) -> list[Step]:
        """Parse JSON step list from LLM output."""
        raw = raw.strip()
        # Try to extract JSON array from the response
        start_idx = raw.find("[")
        end_idx = raw.rfind("]")
        if start_idx == -1 or end_idx == -1:
            logger.warning("Could not find JSON array in planner output, creating single step")
            return [Step(description="Execute the full task as a single step")]

        json_str = raw[start_idx : end_idx + 1]
        try:
            parsed = json.loads(json_str)
        except json.JSONDecodeError as exc:
            logger.warning("Failed to parse planner JSON: %s", exc)
            return [Step(description="Execute the full task as a single step")]

        steps: list[Step] = []
        step_ids: list[str] = []
        for item in parsed:
            step = Step(
                description=item.get("description", "Unknown step"),
                tool_name=item.get("tool_name"),
                tool_args=item.get("tool_args", {}),
                status=StepStatus.PENDING,
            )
            step_ids.append(step.id)
            steps.append(step)

        # Resolve dependency indices to step IDs
        for i, item in enumerate(parsed):
            dep_indices = item.get("dependencies", [])
            steps[i].dependencies = [
                step_ids[idx] for idx in dep_indices if 0 <= idx < len(step_ids)
            ]

        return steps

    async def replan(self, task: Task, error_context: str) -> Task:
        """Re-plan a task after a failure, incorporating error context."""
        completed = [s for s in task.steps if s.status == StepStatus.COMPLETE]
        failed = [s for s in task.steps if s.status == StepStatus.FAILED]

        context = f"""Original task: {task.description}

Completed steps:
{chr(10).join(f'- {s.description}' for s in completed) or 'None'}

Failed steps:
{chr(10).join(f'- {s.description}' for s in failed) or 'None'}

Error: {error_context}

Please create a revised plan to complete the remaining work, accounting for the error."""

        return await self.plan(context)

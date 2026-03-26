"""Agent-to-agent task delegation."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from ..core.agent import Agent
from ..core.types import AgentConfig, AgentResult, AgentState
from ..observability.logger import get_logger
from ..tools.base import BaseTool
from ..tools.registry import ToolRegistry

logger = get_logger(__name__)


class DelegationManager:
    """Manages spawning sub-agents for task delegation.

    Allows a parent agent to delegate subtasks to child agents
    with specific configurations and tools.
    """

    def __init__(self, tool_registry: ToolRegistry) -> None:
        self._registry = tool_registry
        self._children: dict[str, Agent] = {}
        self._results: dict[str, AgentResult] = {}

    async def delegate(
        self,
        task: str,
        agent_config: Optional[AgentConfig] = None,
        tool_names: list[str] | None = None,
    ) -> AgentResult:
        """Spawn a sub-agent to handle a subtask.

        Args:
            task: The subtask description.
            agent_config: Config for the child agent. Uses defaults if None.
            tool_names: Which tools the child agent can use.

        Returns:
            The AgentResult from the child agent.
        """
        config = agent_config or AgentConfig(
            name="delegate",
            max_steps=10,
            token_budget=50_000,
        )
        if tool_names:
            config.tool_names = tool_names

        child = Agent(config=config, tool_registry=self._registry)
        self._children[config.id] = child

        logger.info("Delegating task to child agent %s: %s", config.id, task[:100])
        result = await child.run(task)
        self._results[config.id] = result

        logger.info(
            "Child agent %s completed: state=%s, steps=%d",
            config.id,
            result.state.value,
            result.steps_taken,
        )
        return result

    async def delegate_parallel(
        self,
        tasks: list[str],
        agent_config: Optional[AgentConfig] = None,
    ) -> list[AgentResult]:
        """Delegate multiple tasks in parallel, each to its own sub-agent."""
        coros = [self.delegate(task, agent_config) for task in tasks]
        return await asyncio.gather(*coros)

    def get_child_results(self) -> dict[str, AgentResult]:
        """Get results from all child agents."""
        return dict(self._results)

    def clear(self) -> None:
        """Clear all child agents and results."""
        self._children.clear()
        self._results.clear()


class DelegateToolFactory:
    """Creates a tool that allows an agent to delegate tasks to sub-agents."""

    @staticmethod
    def create(delegation_manager: DelegationManager) -> BaseTool:
        """Create a delegation tool backed by the given manager."""

        class DelegateTool(BaseTool):
            @property
            def name(self) -> str:
                return "delegate_task"

            @property
            def description(self) -> str:
                return (
                    "Delegate a subtask to a specialized sub-agent. "
                    "Use this when a task is complex and can be broken into independent parts."
                )

            @property
            def parameters_schema(self) -> dict[str, Any]:
                return {
                    "type": "object",
                    "properties": {
                        "task": {
                            "type": "string",
                            "description": "The subtask to delegate",
                        },
                        "agent_name": {
                            "type": "string",
                            "description": "Name for the sub-agent",
                            "default": "delegate",
                        },
                    },
                    "required": ["task"],
                }

            async def execute(self, **kwargs: Any) -> str:
                task = kwargs["task"]
                name = kwargs.get("agent_name", "delegate")
                config = AgentConfig(name=name, max_steps=10)
                result = await delegation_manager.delegate(task, config)
                return result.output

        return DelegateTool()

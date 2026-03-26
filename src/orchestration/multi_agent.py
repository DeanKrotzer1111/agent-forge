"""Multi-agent orchestrator for running multiple agents in parallel or sequence."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from ..core.agent import Agent
from ..core.types import AgentConfig, AgentResult, AgentEvent
from ..observability.logger import get_logger
from ..tools.registry import ToolRegistry

logger = get_logger(__name__)


class MultiAgentOrchestrator:
    """Manages multiple Agent instances and coordinates their execution.

    Supports running agents in parallel or sequential mode, and
    collecting their results.
    """

    def __init__(self) -> None:
        self._agents: dict[str, Agent] = {}
        self._results: dict[str, AgentResult] = {}
        self._events: list[AgentEvent] = []

    def add_agent(self, agent: Agent) -> None:
        """Register an agent with the orchestrator."""
        self._agents[agent.config.id] = agent
        logger.info("Added agent: %s (%s)", agent.config.name, agent.config.id)

    def remove_agent(self, agent_id: str) -> None:
        """Remove an agent from the orchestrator."""
        if agent_id in self._agents:
            del self._agents[agent_id]

    def get_agent(self, agent_id: str) -> Optional[Agent]:
        """Get an agent by ID."""
        return self._agents.get(agent_id)

    def list_agents(self) -> list[dict[str, Any]]:
        """List all registered agents."""
        return [
            {
                "id": a.config.id,
                "name": a.config.name,
                "state": a.state.value,
                "model": a.config.model,
            }
            for a in self._agents.values()
        ]

    async def _event_collector(self, event: AgentEvent) -> None:
        self._events.append(event)

    async def run_parallel(
        self,
        tasks: dict[str, str],
    ) -> dict[str, AgentResult]:
        """Run multiple agents in parallel, each with their own task.

        Args:
            tasks: Mapping of agent_id -> task description.

        Returns:
            Mapping of agent_id -> AgentResult.
        """
        async def run_one(agent_id: str, task: str) -> tuple[str, AgentResult]:
            agent = self._agents.get(agent_id)
            if agent is None:
                raise ValueError(f"Agent not found: {agent_id}")
            result = await agent.run(task)
            return agent_id, result

        coros = [run_one(aid, task) for aid, task in tasks.items()]
        completed = await asyncio.gather(*coros, return_exceptions=True)

        results: dict[str, AgentResult] = {}
        for item in completed:
            if isinstance(item, Exception):
                logger.error("Parallel agent failed: %s", item)
                continue
            agent_id, result = item
            results[agent_id] = result

        self._results.update(results)
        return results

    async def run_sequential(
        self,
        task_chain: list[tuple[str, str]],
        pass_output: bool = True,
    ) -> list[AgentResult]:
        """Run agents sequentially, optionally passing output to next agent.

        Args:
            task_chain: List of (agent_id, task_template) tuples.
                       Use {previous_output} in task_template to inject prior result.
            pass_output: If True, inject previous agent's output into next task.

        Returns:
            List of AgentResults in execution order.
        """
        results: list[AgentResult] = []
        previous_output = ""

        for agent_id, task_template in task_chain:
            agent = self._agents.get(agent_id)
            if agent is None:
                raise ValueError(f"Agent not found: {agent_id}")

            task = task_template
            if pass_output and previous_output:
                task = task_template.replace("{previous_output}", previous_output)

            result = await agent.run(task)
            results.append(result)
            previous_output = result.output
            self._results[agent_id] = result

        return results

    async def run_debate(
        self,
        agent_ids: list[str],
        topic: str,
        rounds: int = 3,
    ) -> list[AgentResult]:
        """Run agents in a debate format, each responding to the previous.

        All agents discuss the same topic, taking turns to build on
        each other's responses.
        """
        all_results: list[AgentResult] = []
        context = f"Topic: {topic}\n\n"

        for round_num in range(rounds):
            for agent_id in agent_ids:
                agent = self._agents.get(agent_id)
                if agent is None:
                    continue

                prompt = (
                    f"{context}"
                    f"Round {round_num + 1}/{rounds}. "
                    f"You are {agent.config.name}. Please provide your perspective."
                )
                result = await agent.run(prompt)
                all_results.append(result)
                context += f"\n{agent.config.name}: {result.output}\n"

        return all_results

    def get_results(self) -> dict[str, AgentResult]:
        """Get all collected results."""
        return dict(self._results)

    def clear(self) -> None:
        """Clear all agents, results, and events."""
        self._agents.clear()
        self._results.clear()
        self._events.clear()

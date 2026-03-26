"""Tests for multi-agent orchestration and delegation."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.core.agent import Agent
from src.core.types import AgentConfig, AgentResult, AgentState, TokenUsage
from src.orchestration.multi_agent import MultiAgentOrchestrator
from src.orchestration.delegation import DelegationManager
from src.tools.registry import ToolRegistry


def _mock_agent_result(output: str = "mock output", agent_id: str = "test") -> AgentResult:
    return AgentResult(
        task_id="task-1",
        agent_id=agent_id,
        output=output,
        steps_taken=1,
        total_tokens=TokenUsage(input_tokens=100, output_tokens=50),
        state=AgentState.COMPLETE,
    )


@pytest.fixture
def orchestrator() -> MultiAgentOrchestrator:
    return MultiAgentOrchestrator()


@pytest.fixture
def mock_agent(registry: ToolRegistry) -> Agent:
    config = AgentConfig(name="mock-agent", max_steps=3)
    agent = Agent(config=config, tool_registry=registry)
    return agent


class TestMultiAgentOrchestrator:
    """Tests for multi-agent coordination."""

    def test_add_and_list_agents(self, orchestrator: MultiAgentOrchestrator, mock_agent: Agent) -> None:
        orchestrator.add_agent(mock_agent)
        agents = orchestrator.list_agents()
        assert len(agents) == 1
        assert agents[0]["name"] == "mock-agent"

    def test_remove_agent(self, orchestrator: MultiAgentOrchestrator, mock_agent: Agent) -> None:
        orchestrator.add_agent(mock_agent)
        orchestrator.remove_agent(mock_agent.config.id)
        assert len(orchestrator.list_agents()) == 0

    @pytest.mark.asyncio
    async def test_run_parallel(self, orchestrator: MultiAgentOrchestrator, registry: ToolRegistry) -> None:
        agents = []
        for i in range(3):
            config = AgentConfig(name=f"agent-{i}", max_steps=2)
            agent = Agent(config=config, tool_registry=registry)
            agents.append(agent)
            orchestrator.add_agent(agent)

        # Mock all agents' run methods
        for i, agent in enumerate(agents):
            mock_result = _mock_agent_result(f"result-{i}", agent.config.id)
            agent.run = AsyncMock(return_value=mock_result)

        tasks = {agent.config.id: f"Task for agent {i}" for i, agent in enumerate(agents)}
        results = await orchestrator.run_parallel(tasks)

        assert len(results) == 3
        for agent in agents:
            assert agent.config.id in results

    @pytest.mark.asyncio
    async def test_run_sequential(self, orchestrator: MultiAgentOrchestrator, registry: ToolRegistry) -> None:
        agent1 = Agent(config=AgentConfig(name="first"), tool_registry=registry)
        agent2 = Agent(config=AgentConfig(name="second"), tool_registry=registry)

        agent1.run = AsyncMock(return_value=_mock_agent_result("step-1 output", agent1.config.id))
        agent2.run = AsyncMock(return_value=_mock_agent_result("step-2 output", agent2.config.id))

        orchestrator.add_agent(agent1)
        orchestrator.add_agent(agent2)

        chain = [
            (agent1.config.id, "Do step 1"),
            (agent2.config.id, "Using {previous_output}, do step 2"),
        ]
        results = await orchestrator.run_sequential(chain, pass_output=True)

        assert len(results) == 2
        # Verify previous output was injected
        call_args = agent2.run.call_args
        assert "step-1 output" in call_args[0][0]

    def test_clear(self, orchestrator: MultiAgentOrchestrator, mock_agent: Agent) -> None:
        orchestrator.add_agent(mock_agent)
        orchestrator.clear()
        assert len(orchestrator.list_agents()) == 0


class TestDelegation:
    """Tests for agent-to-agent delegation."""

    @pytest.mark.asyncio
    async def test_delegate_task(self, registry: ToolRegistry) -> None:
        manager = DelegationManager(tool_registry=registry)

        # We need to mock the Agent.run method since it calls the Anthropic API
        with patch.object(Agent, "run", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = _mock_agent_result("delegated result")
            result = await manager.delegate("do something")

        assert result.output == "delegated result"
        assert len(manager.get_child_results()) == 1

    @pytest.mark.asyncio
    async def test_delegate_parallel(self, registry: ToolRegistry) -> None:
        manager = DelegationManager(tool_registry=registry)

        with patch.object(Agent, "run", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = _mock_agent_result("parallel result")
            results = await manager.delegate_parallel(["task1", "task2", "task3"])

        assert len(results) == 3
        assert all(r.output == "parallel result" for r in results)

    def test_clear_delegation(self, registry: ToolRegistry) -> None:
        manager = DelegationManager(tool_registry=registry)
        manager.clear()
        assert len(manager.get_child_results()) == 0

"""Agent CRUD and execution endpoints."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ...core.agent import Agent
from ...core.types import AgentConfig, AgentState
from ...observability.tracer import Tracer
from ...observability.metrics import MetricsCollector
from ..main import app_state

router = APIRouter()


class CreateAgentRequest(BaseModel):
    name: str = "agent"
    model: str = "claude-sonnet-4-20250514"
    system_prompt: str = "You are a helpful AI assistant with access to tools."
    max_steps: int = 25
    token_budget: int = 100_000
    tool_names: list[str] = Field(default_factory=list)


class RunTaskRequest(BaseModel):
    task: str


class AgentResponse(BaseModel):
    id: str
    name: str
    model: str
    state: str
    tools: list[str]


@router.post("", response_model=AgentResponse)
async def create_agent(req: CreateAgentRequest) -> dict[str, Any]:
    """Create a new agent configuration."""
    config = AgentConfig(
        name=req.name,
        model=req.model,
        system_prompt=req.system_prompt,
        max_steps=req.max_steps,
        token_budget=req.token_budget,
        tool_names=req.tool_names,
    )
    registry = app_state["registry"]
    tracer = Tracer(agent_id=config.id)
    metrics = MetricsCollector(model=config.model)

    agent = Agent(
        config=config,
        tool_registry=registry,
        tracer=tracer,
        metrics=metrics,
    )
    app_state["agents"][config.id] = agent
    app_state["tracers"][config.id] = tracer

    return {
        "id": config.id,
        "name": config.name,
        "model": config.model,
        "state": agent.state.value,
        "tools": registry.list_names() if not req.tool_names else req.tool_names,
    }


@router.get("")
async def list_agents() -> list[dict[str, Any]]:
    """List all registered agents."""
    agents = app_state.get("agents", {})
    return [
        {
            "id": a.config.id,
            "name": a.config.name,
            "model": a.config.model,
            "state": a.state.value,
        }
        for a in agents.values()
    ]


@router.get("/{agent_id}")
async def get_agent(agent_id: str) -> dict[str, Any]:
    """Get agent details."""
    agent: Agent | None = app_state.get("agents", {}).get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return {
        "id": agent.config.id,
        "name": agent.config.name,
        "model": agent.config.model,
        "state": agent.state.value,
        "max_steps": agent.config.max_steps,
        "token_budget": agent.config.token_budget,
    }


@router.post("/{agent_id}/run")
async def run_agent(agent_id: str, req: RunTaskRequest) -> dict[str, Any]:
    """Execute a task with the specified agent."""
    agent: Agent | None = app_state.get("agents", {}).get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    if agent.state == AgentState.EXECUTING or agent.state == AgentState.THINKING:
        raise HTTPException(status_code=409, detail="Agent is already running")

    result = await agent.run(req.task)
    app_state.setdefault("results", {})[agent_id] = result

    return {
        "task_id": result.task_id,
        "agent_id": result.agent_id,
        "output": result.output,
        "state": result.state.value,
        "steps_taken": result.steps_taken,
        "total_tokens": result.total_tokens.model_dump(),
        "latency_ms": round(result.latency_ms, 1),
        "error": result.error,
    }


@router.get("/{agent_id}/status")
async def get_agent_status(agent_id: str) -> dict[str, Any]:
    """Get agent status and last result summary."""
    agent: Agent | None = app_state.get("agents", {}).get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    last_result = app_state.get("results", {}).get(agent_id)
    return {
        "id": agent.config.id,
        "state": agent.state.value,
        "has_result": last_result is not None,
        "last_output": last_result.output[:200] if last_result else None,
        "last_steps": last_result.steps_taken if last_result else None,
    }


@router.delete("/{agent_id}")
async def delete_agent(agent_id: str) -> dict[str, str]:
    """Remove an agent."""
    if agent_id not in app_state.get("agents", {}):
        raise HTTPException(status_code=404, detail="Agent not found")
    del app_state["agents"][agent_id]
    app_state.get("tracers", {}).pop(agent_id, None)
    app_state.get("results", {}).pop(agent_id, None)
    return {"status": "deleted"}

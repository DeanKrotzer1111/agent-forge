"""Observability trace endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from ..main import app_state

router = APIRouter()


@router.get("/{agent_id}")
async def get_trace(agent_id: str) -> dict[str, Any]:
    """Get the full execution trace for an agent."""
    tracer = app_state.get("tracers", {}).get(agent_id)
    if tracer is None:
        raise HTTPException(status_code=404, detail="No trace found for this agent")
    return tracer.export_dict()


@router.get("/{agent_id}/summary")
async def get_trace_summary(agent_id: str) -> dict[str, Any]:
    """Get a summary of the agent's execution trace."""
    tracer = app_state.get("tracers", {}).get(agent_id)
    if tracer is None:
        raise HTTPException(status_code=404, detail="No trace found for this agent")
    return tracer.summary()


@router.get("/{agent_id}/metrics")
async def get_metrics(agent_id: str) -> dict[str, Any]:
    """Get metrics for an agent's execution."""
    agent = app_state.get("agents", {}).get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent.metrics.summary()


@router.get("/{agent_id}/tool-calls")
async def get_tool_calls(agent_id: str) -> list[dict[str, Any]]:
    """Get all tool call entries from an agent's trace."""
    tracer = app_state.get("tracers", {}).get(agent_id)
    if tracer is None:
        raise HTTPException(status_code=404, detail="No trace found for this agent")
    entries = tracer.get_tool_calls()
    return [e.to_dict() for e in entries]


@router.delete("/{agent_id}")
async def clear_trace(agent_id: str) -> dict[str, str]:
    """Clear the trace for an agent."""
    tracer = app_state.get("tracers", {}).get(agent_id)
    if tracer is None:
        raise HTTPException(status_code=404, detail="No trace found for this agent")
    tracer.clear()
    return {"status": "cleared"}

"""Task management endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...core.types import AgentConfig
from ...core.agent import Agent
from ...core.planner import Planner
from ..main import app_state

router = APIRouter()


class PlanRequest(BaseModel):
    description: str
    agent_id: str | None = None


class PlanResponse(BaseModel):
    task_id: str
    description: str
    steps: list[dict[str, Any]]


@router.post("/plan", response_model=PlanResponse)
async def create_plan(req: PlanRequest) -> dict[str, Any]:
    """Create an execution plan for a task."""
    registry = app_state["registry"]
    planner = Planner(tool_registry=registry)
    task = await planner.plan(req.description)

    # Store for later execution
    app_state.setdefault("tasks", {})[task.id] = task

    return {
        "task_id": task.id,
        "description": task.description,
        "steps": [
            {
                "id": s.id,
                "description": s.description,
                "tool_name": s.tool_name,
                "tool_args": s.tool_args,
                "dependencies": s.dependencies,
                "status": s.status.value,
            }
            for s in task.steps
        ],
    }


@router.get("/{task_id}")
async def get_task(task_id: str) -> dict[str, Any]:
    """Get task details and status."""
    task = app_state.get("tasks", {}).get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    return {
        "task_id": task.id,
        "description": task.description,
        "status": task.status.value,
        "steps": [
            {
                "id": s.id,
                "description": s.description,
                "status": s.status.value,
                "tool_name": s.tool_name,
            }
            for s in task.steps
        ],
        "created_at": task.created_at.isoformat(),
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
    }


@router.get("")
async def list_tasks() -> list[dict[str, Any]]:
    """List all tasks."""
    tasks = app_state.get("tasks", {})
    return [
        {
            "task_id": t.id,
            "description": t.description[:100],
            "status": t.status.value,
            "step_count": len(t.steps),
        }
        for t in tasks.values()
    ]


@router.post("/{task_id}/execute")
async def execute_task(task_id: str, agent_id: str | None = None) -> dict[str, Any]:
    """Execute a planned task with an agent."""
    task = app_state.get("tasks", {}).get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    # Use specified agent or create a default one
    if agent_id:
        agent = app_state.get("agents", {}).get(agent_id)
        if agent is None:
            raise HTTPException(status_code=404, detail="Agent not found")
    else:
        registry = app_state["registry"]
        agent = Agent(config=AgentConfig(name="task_executor"), tool_registry=registry)

    # Build a comprehensive prompt from the plan
    step_desc = "\n".join(
        f"{i+1}. {s.description}" + (f" (use tool: {s.tool_name})" if s.tool_name else "")
        for i, s in enumerate(task.steps)
    )
    prompt = f"""Execute the following task by following the plan step by step.

Task: {task.description}

Plan:
{step_desc}

Execute each step in order and provide the final result."""

    result = await agent.run(prompt, task_id=task_id)
    return {
        "task_id": task_id,
        "output": result.output,
        "state": result.state.value,
        "steps_taken": result.steps_taken,
        "latency_ms": round(result.latency_ms, 1),
    }

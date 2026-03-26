"""WebSocket endpoint for streaming agent events in real-time."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..core.agent import Agent
from ..core.types import AgentConfig, AgentEvent
from .main import app_state
from ..observability.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self) -> None:
        self._connections: dict[str, list[WebSocket]] = {}  # agent_id -> connections

    async def connect(self, websocket: WebSocket, agent_id: str) -> None:
        await websocket.accept()
        self._connections.setdefault(agent_id, []).append(websocket)
        logger.info("WebSocket connected for agent %s", agent_id)

    def disconnect(self, websocket: WebSocket, agent_id: str) -> None:
        conns = self._connections.get(agent_id, [])
        if websocket in conns:
            conns.remove(websocket)
        logger.info("WebSocket disconnected for agent %s", agent_id)

    async def broadcast(self, agent_id: str, data: dict[str, Any]) -> None:
        """Send data to all connections watching this agent."""
        conns = self._connections.get(agent_id, [])
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            conns.remove(ws)


manager = ConnectionManager()


@router.websocket("/ws/agents/{agent_id}")
async def agent_websocket(websocket: WebSocket, agent_id: str) -> None:
    """WebSocket endpoint that streams agent events.

    Connect to receive real-time events. Send a JSON message
    with {"action": "run", "task": "..."} to start execution.
    """
    await manager.connect(websocket, agent_id)

    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")

            if action == "run":
                task_text = data.get("task", "")
                if not task_text:
                    await websocket.send_json({"error": "No task provided"})
                    continue

                agent: Agent | None = app_state.get("agents", {}).get(agent_id)
                if agent is None:
                    # Create a default agent
                    registry = app_state["registry"]
                    config = AgentConfig(id=agent_id, name="ws_agent")
                    agent = Agent(config=config, tool_registry=registry)
                    app_state.setdefault("agents", {})[agent_id] = agent

                # Set up event callback to broadcast via WebSocket
                async def on_event(event: AgentEvent) -> None:
                    await manager.broadcast(agent_id, {
                        "event_type": event.event_type,
                        "agent_id": event.agent_id,
                        "task_id": event.task_id,
                        "data": event.data,
                        "timestamp": event.timestamp.isoformat(),
                    })

                agent._event_callback = on_event

                # Run agent in background
                asyncio.create_task(_run_agent(websocket, agent, task_text, agent_id))

            elif action == "ping":
                await websocket.send_json({"action": "pong"})

    except WebSocketDisconnect:
        manager.disconnect(websocket, agent_id)


async def _run_agent(
    websocket: WebSocket,
    agent: Agent,
    task: str,
    agent_id: str,
) -> None:
    """Run an agent task and send the final result over WebSocket."""
    try:
        result = await agent.run(task)
        await manager.broadcast(agent_id, {
            "event_type": "final_result",
            "output": result.output,
            "state": result.state.value,
            "steps_taken": result.steps_taken,
            "tokens": result.total_tokens.model_dump(),
            "latency_ms": round(result.latency_ms, 1),
        })
    except Exception as exc:
        await manager.broadcast(agent_id, {
            "event_type": "error",
            "error": str(exc),
        })

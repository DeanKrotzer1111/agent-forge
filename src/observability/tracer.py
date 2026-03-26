"""Execution trace recording for observability."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from ..core.types import AgentEvent


class TraceEntry:
    """A single entry in an execution trace."""

    __slots__ = ("timestamp", "event_type", "agent_id", "task_id", "data")

    def __init__(
        self,
        timestamp: datetime,
        event_type: str,
        agent_id: str,
        task_id: str,
        data: dict[str, Any],
    ) -> None:
        self.timestamp = timestamp
        self.event_type = event_type
        self.agent_id = agent_id
        self.task_id = task_id
        self.data = data

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "event_type": self.event_type,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "data": self.data,
        }


class Tracer:
    """Records every step of agent execution for observability.

    Collects events with timestamps, actions, tool calls, results,
    token counts, and latencies. Can export as JSON.
    """

    def __init__(self, agent_id: str = "") -> None:
        self.agent_id = agent_id
        self._entries: list[TraceEntry] = []

    @property
    def entries(self) -> list[TraceEntry]:
        return list(self._entries)

    @property
    def size(self) -> int:
        return len(self._entries)

    def record_event(self, event: AgentEvent) -> None:
        """Record an agent event."""
        entry = TraceEntry(
            timestamp=event.timestamp,
            event_type=event.event_type,
            agent_id=event.agent_id,
            task_id=event.task_id,
            data=event.data,
        )
        self._entries.append(entry)

    def record(
        self,
        event_type: str,
        task_id: str = "",
        data: dict[str, Any] | None = None,
    ) -> None:
        """Record a custom trace entry."""
        entry = TraceEntry(
            timestamp=datetime.now(timezone.utc),
            event_type=event_type,
            agent_id=self.agent_id,
            task_id=task_id,
            data=data or {},
        )
        self._entries.append(entry)

    def get_by_type(self, event_type: str) -> list[TraceEntry]:
        """Get all entries of a specific type."""
        return [e for e in self._entries if e.event_type == event_type]

    def get_by_task(self, task_id: str) -> list[TraceEntry]:
        """Get all entries for a specific task."""
        return [e for e in self._entries if e.task_id == task_id]

    def get_tool_calls(self) -> list[TraceEntry]:
        """Get all tool call entries."""
        return self.get_by_type("tool_call")

    def get_tool_results(self) -> list[TraceEntry]:
        """Get all tool result entries."""
        return self.get_by_type("tool_result")

    def export_json(self) -> str:
        """Export the full trace as a JSON string."""
        return json.dumps(
            {
                "agent_id": self.agent_id,
                "entries": [e.to_dict() for e in self._entries],
                "total_entries": len(self._entries),
            },
            indent=2,
            default=str,
        )

    def export_dict(self) -> dict[str, Any]:
        """Export the full trace as a dictionary."""
        return {
            "agent_id": self.agent_id,
            "entries": [e.to_dict() for e in self._entries],
            "total_entries": len(self._entries),
        }

    def clear(self) -> None:
        """Clear all trace entries."""
        self._entries.clear()

    def summary(self) -> dict[str, Any]:
        """Return a summary of the trace."""
        event_types: dict[str, int] = {}
        for e in self._entries:
            event_types[e.event_type] = event_types.get(e.event_type, 0) + 1

        total_latency = sum(
            e.data.get("latency_ms", 0)
            for e in self._entries
            if "latency_ms" in e.data
        )

        return {
            "agent_id": self.agent_id,
            "total_entries": len(self._entries),
            "event_types": event_types,
            "total_latency_ms": total_latency,
        }

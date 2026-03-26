"""Core types for the Agent Forge framework."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class AgentState(str, Enum):
    """Current state of an agent."""

    IDLE = "idle"
    THINKING = "thinking"
    EXECUTING = "executing"
    COMPLETE = "complete"
    ERROR = "error"


class Role(str, Enum):
    """Message role."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class ToolCall(BaseModel):
    """Represents a single tool invocation requested by the LLM."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ToolResult(BaseModel):
    """Result of executing a tool."""

    tool_call_id: str
    tool_name: str
    output: str
    error: Optional[str] = None
    latency_ms: float = 0.0
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def success(self) -> bool:
        return self.error is None


class Message(BaseModel):
    """A message in the conversation."""

    role: Role
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_results: list[ToolResult] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StepStatus(str, Enum):
    """Status of a plan step."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    SKIPPED = "skipped"


class Step(BaseModel):
    """A single step within a task plan."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    description: str
    tool_name: Optional[str] = None
    tool_args: dict[str, Any] = Field(default_factory=dict)
    dependencies: list[str] = Field(default_factory=list)
    status: StepStatus = StepStatus.PENDING
    result: Optional[ToolResult] = None
    retry_count: int = 0
    max_retries: int = 2


class Task(BaseModel):
    """A task to be executed by an agent."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    description: str
    steps: list[Step] = Field(default_factory=list)
    status: StepStatus = StepStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentConfig(BaseModel):
    """Configuration for an Agent."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = "agent"
    model: str = "claude-sonnet-4-20250514"
    system_prompt: str = "You are a helpful AI assistant with access to tools."
    max_steps: int = 25
    token_budget: int = 100_000
    max_retries: int = 3
    retry_delay: float = 1.0
    temperature: float = 0.0
    tool_names: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class TokenUsage(BaseModel):
    """Token usage for a single LLM call."""

    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens


class AgentResult(BaseModel):
    """Final result of an agent run."""

    task_id: str
    agent_id: str
    output: str
    steps_taken: int = 0
    total_tokens: TokenUsage = Field(default_factory=TokenUsage)
    messages: list[Message] = Field(default_factory=list)
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_results: list[ToolResult] = Field(default_factory=list)
    state: AgentState = AgentState.COMPLETE
    error: Optional[str] = None
    latency_ms: float = 0.0
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None


class AgentEvent(BaseModel):
    """An event emitted by the agent during execution."""

    event_type: str  # "state_change", "tool_call", "tool_result", "message", "error", "complete"
    agent_id: str
    task_id: str
    data: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

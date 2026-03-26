"""Token usage, cost, and latency metrics collection."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from ..core.types import TokenUsage

# Pricing per 1M tokens (approximate, as of 2025)
MODEL_PRICING: dict[str, dict[str, float]] = {
    "claude-sonnet-4-20250514": {"input": 3.0, "output": 15.0},
    "claude-opus-4-20250514": {"input": 15.0, "output": 75.0},
    "claude-haiku-3-20250514": {"input": 0.25, "output": 1.25},
}


@dataclass
class LLMCallMetric:
    """Metrics for a single LLM call."""

    input_tokens: int
    output_tokens: int
    latency_ms: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ToolCallMetric:
    """Metrics for a single tool call."""

    tool_name: str
    latency_ms: float
    success: bool
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class MetricsCollector:
    """Collects and aggregates metrics for agent execution.

    Tracks token usage, estimated cost, latency, and tool call statistics.
    """

    def __init__(self, model: str = "claude-sonnet-4-20250514") -> None:
        self.model = model
        self._llm_calls: list[LLMCallMetric] = []
        self._tool_calls: list[ToolCallMetric] = []

    def record_llm_call(self, usage: TokenUsage, latency_ms: float) -> None:
        """Record metrics from an LLM call."""
        self._llm_calls.append(
            LLMCallMetric(
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                latency_ms=latency_ms,
            )
        )

    def record_tool_call(self, tool_name: str, latency_ms: float, success: bool) -> None:
        """Record metrics from a tool call."""
        self._tool_calls.append(
            ToolCallMetric(
                tool_name=tool_name,
                latency_ms=latency_ms,
                success=success,
            )
        )

    @property
    def total_input_tokens(self) -> int:
        return sum(c.input_tokens for c in self._llm_calls)

    @property
    def total_output_tokens(self) -> int:
        return sum(c.output_tokens for c in self._llm_calls)

    @property
    def total_tokens(self) -> int:
        return self.total_input_tokens + self.total_output_tokens

    @property
    def estimated_cost_usd(self) -> float:
        """Estimate cost based on model pricing."""
        pricing = MODEL_PRICING.get(self.model, {"input": 3.0, "output": 15.0})
        input_cost = (self.total_input_tokens / 1_000_000) * pricing["input"]
        output_cost = (self.total_output_tokens / 1_000_000) * pricing["output"]
        return round(input_cost + output_cost, 6)

    @property
    def avg_llm_latency_ms(self) -> float:
        if not self._llm_calls:
            return 0.0
        return sum(c.latency_ms for c in self._llm_calls) / len(self._llm_calls)

    @property
    def avg_tool_latency_ms(self) -> float:
        if not self._tool_calls:
            return 0.0
        return sum(c.latency_ms for c in self._tool_calls) / len(self._tool_calls)

    @property
    def tool_success_rate(self) -> float:
        if not self._tool_calls:
            return 1.0
        return sum(1 for c in self._tool_calls if c.success) / len(self._tool_calls)

    def tool_call_counts(self) -> dict[str, int]:
        """Count tool calls by tool name."""
        counts: dict[str, int] = {}
        for c in self._tool_calls:
            counts[c.tool_name] = counts.get(c.tool_name, 0) + 1
        return counts

    def summary(self) -> dict[str, Any]:
        """Return a full metrics summary."""
        return {
            "llm_calls": len(self._llm_calls),
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_tokens,
            "estimated_cost_usd": self.estimated_cost_usd,
            "avg_llm_latency_ms": round(self.avg_llm_latency_ms, 1),
            "tool_calls": len(self._tool_calls),
            "tool_call_counts": self.tool_call_counts(),
            "avg_tool_latency_ms": round(self.avg_tool_latency_ms, 1),
            "tool_success_rate": round(self.tool_success_rate, 3),
        }

    def reset(self) -> None:
        """Reset all collected metrics."""
        self._llm_calls.clear()
        self._tool_calls.clear()

"""Abstract base class for all tools."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseTool(ABC):
    """Abstract base class that all tools must inherit from.

    Subclasses define their name, description, JSON Schema for
    parameters, and the async execute method.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique tool name (snake_case)."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description of what the tool does."""
        ...

    @property
    @abstractmethod
    def parameters_schema(self) -> dict[str, Any]:
        """JSON Schema describing the tool's input parameters.

        Example:
            {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"}
                },
                "required": ["query"]
            }
        """
        ...

    @property
    def timeout(self) -> float:
        """Execution timeout in seconds. Override in subclasses."""
        return 30.0

    @abstractmethod
    async def execute(self, **kwargs: Any) -> str:
        """Execute the tool with the given arguments and return a string result."""
        ...

    def to_schema(self) -> dict[str, Any]:
        """Return the full tool schema for LLM consumption."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters_schema": self.parameters_schema,
        }

"""Tool registry with JSON schema validation."""

from __future__ import annotations

from typing import Any, Optional

import jsonschema

from .base import BaseTool
from ..observability.logger import get_logger

logger = get_logger(__name__)


class ToolRegistry:
    """Central registry for all available tools.

    Handles registration, lookup, schema listing, and argument validation.
    """

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool. Raises ValueError if name already taken."""
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' is already registered")
        self._tools[tool.name] = tool
        logger.info("Registered tool: %s", tool.name)

    def unregister(self, name: str) -> None:
        """Remove a tool from the registry."""
        if name in self._tools:
            del self._tools[name]
            logger.info("Unregistered tool: %s", name)

    def get(self, name: str) -> Optional[BaseTool]:
        """Get a tool by name, or None if not found."""
        return self._tools.get(name)

    def list_tools(self) -> list[dict[str, Any]]:
        """Return list of tool schemas for LLM consumption."""
        return [tool.to_schema() for tool in self._tools.values()]

    def list_names(self) -> list[str]:
        """Return list of registered tool names."""
        return list(self._tools.keys())

    def validate_args(self, tool_name: str, args: dict[str, Any]) -> Optional[str]:
        """Validate tool arguments against the tool's JSON schema.

        Returns None if valid, or an error string if invalid.
        """
        tool = self.get(tool_name)
        if tool is None:
            return f"Unknown tool: {tool_name}"

        schema = tool.parameters_schema
        try:
            jsonschema.validate(instance=args, schema=schema)
            return None
        except jsonschema.ValidationError as exc:
            return exc.message
        except jsonschema.SchemaError as exc:
            return f"Invalid tool schema: {exc.message}"

    def create_default_registry(self) -> "ToolRegistry":
        """Create a registry with all built-in tools registered."""
        from .web_search import WebSearchTool
        from .code_executor import CodeExecutorTool
        from .file_io import FileReadTool, FileWriteTool
        from .api_caller import APICallerTool

        self.register(WebSearchTool())
        self.register(CodeExecutorTool())
        self.register(FileReadTool())
        self.register(FileWriteTool())
        self.register(APICallerTool())
        return self

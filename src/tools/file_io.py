"""File read and write tools with sandboxed directory restrictions."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .base import BaseTool

DEFAULT_SANDBOX_DIR = "/tmp/agent-forge-sandbox"
MAX_FILE_SIZE = 1_048_576  # 1MB


def _ensure_sandbox(sandbox_dir: str) -> Path:
    """Ensure the sandbox directory exists and return its resolved path."""
    p = Path(sandbox_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p.resolve()


def _safe_path(sandbox_dir: str, filepath: str) -> Path:
    """Resolve a filepath within the sandbox, preventing directory traversal."""
    sandbox = _ensure_sandbox(sandbox_dir)
    resolved = (sandbox / filepath).resolve()
    if not str(resolved).startswith(str(sandbox)):
        raise PermissionError(f"Path escapes sandbox: {filepath}")
    return resolved


class FileReadTool(BaseTool):
    """Read a file from the sandboxed workspace directory."""

    def __init__(self, sandbox_dir: str = DEFAULT_SANDBOX_DIR) -> None:
        self._sandbox_dir = sandbox_dir

    @property
    def name(self) -> str:
        return "file_read"

    @property
    def description(self) -> str:
        return "Read the contents of a file from the workspace. Paths are relative to the workspace root."

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path of the file to read",
                },
            },
            "required": ["path"],
        }

    async def execute(self, **kwargs: Any) -> str:
        path = kwargs["path"]
        try:
            resolved = _safe_path(self._sandbox_dir, path)
            if not resolved.exists():
                return f"Error: File not found: {path}"
            if resolved.stat().st_size > MAX_FILE_SIZE:
                return f"Error: File too large (>{MAX_FILE_SIZE} bytes): {path}"
            return resolved.read_text(encoding="utf-8")
        except PermissionError as exc:
            return f"PermissionError: {exc}"
        except Exception as exc:
            return f"Error reading file: {exc}"


class FileWriteTool(BaseTool):
    """Write content to a file in the sandboxed workspace directory."""

    def __init__(self, sandbox_dir: str = DEFAULT_SANDBOX_DIR) -> None:
        self._sandbox_dir = sandbox_dir

    @property
    def name(self) -> str:
        return "file_write"

    @property
    def description(self) -> str:
        return "Write content to a file in the workspace. Creates parent directories as needed. Paths are relative to the workspace root."

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path of the file to write",
                },
                "content": {
                    "type": "string",
                    "description": "Content to write to the file",
                },
                "append": {
                    "type": "boolean",
                    "description": "Append to existing file instead of overwriting (default false)",
                    "default": False,
                },
            },
            "required": ["path", "content"],
        }

    async def execute(self, **kwargs: Any) -> str:
        path = kwargs["path"]
        content = kwargs["content"]
        append = kwargs.get("append", False)

        try:
            resolved = _safe_path(self._sandbox_dir, path)
            resolved.parent.mkdir(parents=True, exist_ok=True)

            if len(content.encode("utf-8")) > MAX_FILE_SIZE:
                return f"Error: Content too large (>{MAX_FILE_SIZE} bytes)"

            mode = "a" if append else "w"
            resolved.write_text(content, encoding="utf-8") if not append else resolved.open(mode).write(content)
            return f"Successfully wrote {len(content)} characters to {path}"
        except PermissionError as exc:
            return f"PermissionError: {exc}"
        except Exception as exc:
            return f"Error writing file: {exc}"

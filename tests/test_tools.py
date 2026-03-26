"""Tests for tools and the tool registry."""

from __future__ import annotations

import os
import tempfile
from typing import Any

import pytest

from src.tools.registry import ToolRegistry
from src.tools.base import BaseTool
from src.tools.file_io import FileReadTool, FileWriteTool
from src.tools.code_executor import CodeExecutorTool
from src.core.types import ToolCall
from src.core.executor import Executor


class TestToolRegistry:
    """Tests for ToolRegistry."""

    def test_register_and_get(self, registry: ToolRegistry) -> None:
        tool = registry.get("echo")
        assert tool is not None
        assert tool.name == "echo"

    def test_register_duplicate_raises(self, registry: ToolRegistry, echo_tool: BaseTool) -> None:
        with pytest.raises(ValueError, match="already registered"):
            registry.register(echo_tool)

    def test_unregister(self, registry: ToolRegistry) -> None:
        registry.unregister("echo")
        assert registry.get("echo") is None

    def test_list_tools(self, registry: ToolRegistry) -> None:
        tools = registry.list_tools()
        names = [t["name"] for t in tools]
        assert "echo" in names
        assert "fail" in names

    def test_validate_args_valid(self, registry: ToolRegistry) -> None:
        err = registry.validate_args("echo", {"message": "hello"})
        assert err is None

    def test_validate_args_missing_required(self, registry: ToolRegistry) -> None:
        err = registry.validate_args("echo", {})
        assert err is not None
        assert "message" in err.lower() or "required" in err.lower()

    def test_validate_args_wrong_type(self, registry: ToolRegistry) -> None:
        err = registry.validate_args("echo", {"message": 123})
        assert err is not None

    def test_validate_unknown_tool(self, registry: ToolRegistry) -> None:
        err = registry.validate_args("nonexistent", {})
        assert err is not None
        assert "Unknown" in err


class TestExecutor:
    """Tests for the Executor."""

    @pytest.mark.asyncio
    async def test_execute_success(self, registry: ToolRegistry) -> None:
        executor = Executor(registry)
        tc = ToolCall(name="echo", arguments={"message": "hello"})
        result = await executor.execute(tc)
        assert result.success
        assert "Echo: hello" in result.output

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self, registry: ToolRegistry) -> None:
        executor = Executor(registry)
        tc = ToolCall(name="nonexistent", arguments={})
        result = await executor.execute(tc)
        assert not result.success
        assert "Unknown" in (result.error or "")

    @pytest.mark.asyncio
    async def test_execute_validation_error(self, registry: ToolRegistry) -> None:
        executor = Executor(registry)
        tc = ToolCall(name="echo", arguments={"message": 123})
        result = await executor.execute(tc)
        assert not result.success
        assert "validation" in (result.error or "").lower()

    @pytest.mark.asyncio
    async def test_execute_tool_error(self, registry: ToolRegistry) -> None:
        executor = Executor(registry)
        tc = ToolCall(name="fail", arguments={})
        result = await executor.execute(tc)
        assert not result.success
        assert "RuntimeError" in (result.error or "")

    @pytest.mark.asyncio
    async def test_execute_timeout(self, registry: ToolRegistry) -> None:
        executor = Executor(registry)
        tc = ToolCall(name="slow", arguments={})
        result = await executor.execute(tc)
        assert not result.success
        assert "timed out" in (result.error or "").lower()

    @pytest.mark.asyncio
    async def test_execute_batch(self, registry: ToolRegistry) -> None:
        executor = Executor(registry)
        calls = [
            ToolCall(name="echo", arguments={"message": "a"}),
            ToolCall(name="echo", arguments={"message": "b"}),
        ]
        results = await executor.execute_batch(calls)
        assert len(results) == 2
        assert all(r.success for r in results)


class TestFileIO:
    """Tests for file read/write tools."""

    @pytest.mark.asyncio
    async def test_write_and_read(self, tmp_path: Any) -> None:
        sandbox = str(tmp_path)
        writer = FileWriteTool(sandbox_dir=sandbox)
        reader = FileReadTool(sandbox_dir=sandbox)

        result = await writer.execute(path="test.txt", content="hello world")
        assert "Successfully" in result

        content = await reader.execute(path="test.txt")
        assert content == "hello world"

    @pytest.mark.asyncio
    async def test_read_nonexistent(self, tmp_path: Any) -> None:
        reader = FileReadTool(sandbox_dir=str(tmp_path))
        result = await reader.execute(path="missing.txt")
        assert "not found" in result.lower()

    @pytest.mark.asyncio
    async def test_directory_traversal_blocked(self, tmp_path: Any) -> None:
        reader = FileReadTool(sandbox_dir=str(tmp_path))
        result = await reader.execute(path="../../etc/passwd")
        assert "PermissionError" in result or "escapes" in result.lower()

    @pytest.mark.asyncio
    async def test_nested_directory_creation(self, tmp_path: Any) -> None:
        writer = FileWriteTool(sandbox_dir=str(tmp_path))
        result = await writer.execute(path="a/b/c/deep.txt", content="deep")
        assert "Successfully" in result


class TestCodeExecutor:
    """Tests for the code executor tool."""

    @pytest.mark.asyncio
    async def test_simple_execution(self) -> None:
        tool = CodeExecutorTool()
        result = await tool.execute(code="print('hello from sandbox')")
        assert "hello from sandbox" in result

    @pytest.mark.asyncio
    async def test_error_capture(self) -> None:
        tool = CodeExecutorTool()
        result = await tool.execute(code="raise ValueError('test error')")
        assert "ValueError" in result

    @pytest.mark.asyncio
    async def test_forbidden_import(self) -> None:
        tool = CodeExecutorTool()
        result = await tool.execute(code="import subprocess; subprocess.run(['ls'])")
        assert "Forbidden" in result or "SecurityError" in result

    @pytest.mark.asyncio
    async def test_timeout(self) -> None:
        tool = CodeExecutorTool()
        result = await tool.execute(
            code="import time; time.sleep(60)",
            timeout=1,
        )
        assert "Timeout" in result or "timed out" in result.lower()

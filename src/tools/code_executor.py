"""Sandboxed Python code execution tool."""

from __future__ import annotations

import asyncio
import os
import resource
import sys
import tempfile
from typing import Any

from .base import BaseTool

# Modules forbidden in sandboxed execution
FORBIDDEN_MODULES = {
    "os.system",
    "subprocess",
    "shutil.rmtree",
    "ctypes",
    "importlib",
}

MEMORY_LIMIT_MB = 256
MAX_OUTPUT_CHARS = 10_000


class CodeExecutorTool(BaseTool):
    """Execute Python code in a sandboxed subprocess with resource limits.

    Safety measures:
    - Runs in a subprocess with memory and time limits
    - Restricts dangerous imports
    - Captures stdout and stderr separately
    """

    @property
    def name(self) -> str:
        return "code_executor"

    @property
    def description(self) -> str:
        return (
            "Execute Python code and return the output. "
            "The code runs in a sandboxed environment with memory limits. "
            "Use print() to produce output."
        )

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Python code to execute",
                },
                "timeout": {
                    "type": "number",
                    "description": "Timeout in seconds (default 10, max 30)",
                    "default": 10,
                },
            },
            "required": ["code"],
        }

    @property
    def timeout(self) -> float:
        return 35.0

    def _check_forbidden(self, code: str) -> str | None:
        """Check for forbidden imports/calls. Returns error message or None."""
        for forbidden in FORBIDDEN_MODULES:
            if forbidden in code:
                return f"Forbidden: use of '{forbidden}' is not allowed in sandboxed execution"
        return None

    async def execute(self, **kwargs: Any) -> str:
        code: str = kwargs["code"]
        timeout: float = min(kwargs.get("timeout", 10), 30)

        # Check for forbidden patterns
        err = self._check_forbidden(code)
        if err:
            return f"SecurityError: {err}"

        # Write code to a temp file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            # Prepend resource limits (Unix only)
            preamble = ""
            if sys.platform != "win32":
                preamble = f"""
import resource
# Limit memory to {MEMORY_LIMIT_MB}MB
resource.setrlimit(resource.RLIMIT_AS, ({MEMORY_LIMIT_MB * 1024 * 1024}, {MEMORY_LIMIT_MB * 1024 * 1024}))
"""
            f.write(preamble + code)
            tmp_path = f.name

        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, tmp_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(), timeout=timeout
                )
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
                return f"TimeoutError: Code execution exceeded {timeout}s limit"

            stdout = stdout_bytes.decode("utf-8", errors="replace")[:MAX_OUTPUT_CHARS]
            stderr = stderr_bytes.decode("utf-8", errors="replace")[:MAX_OUTPUT_CHARS]

            parts: list[str] = []
            if stdout.strip():
                parts.append(f"STDOUT:\n{stdout.strip()}")
            if stderr.strip():
                parts.append(f"STDERR:\n{stderr.strip()}")
            if proc.returncode != 0:
                parts.append(f"Exit code: {proc.returncode}")

            return "\n\n".join(parts) if parts else "(no output)"

        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

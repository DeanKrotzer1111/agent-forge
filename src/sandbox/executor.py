"""Docker-based sandboxed code execution."""

from __future__ import annotations

import asyncio
import tempfile
import os
from pathlib import Path
from typing import Any

from ..observability.logger import get_logger

logger = get_logger(__name__)

DEFAULT_IMAGE = "python:3.12-slim"
MEMORY_LIMIT = "256m"
CPU_LIMIT = "1.0"
NETWORK_DISABLED = True


class DockerSandbox:
    """Execute code inside a Docker container for full isolation.

    Features:
    - Memory and CPU limits
    - Network isolation (optional)
    - Timeout enforcement
    - Automatic cleanup
    """

    def __init__(
        self,
        image: str = DEFAULT_IMAGE,
        memory_limit: str = MEMORY_LIMIT,
        cpu_limit: str = CPU_LIMIT,
        network_disabled: bool = NETWORK_DISABLED,
        work_dir: str | None = None,
    ) -> None:
        self.image = image
        self.memory_limit = memory_limit
        self.cpu_limit = cpu_limit
        self.network_disabled = network_disabled
        self.work_dir = work_dir or tempfile.mkdtemp(prefix="agent-forge-sandbox-")

    async def execute(
        self,
        code: str,
        language: str = "python",
        timeout: float = 30.0,
        env_vars: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Execute code in a Docker container.

        Args:
            code: Source code to execute.
            language: Programming language (currently only python).
            timeout: Execution timeout in seconds.
            env_vars: Additional environment variables.

        Returns:
            Dict with keys: stdout, stderr, exit_code, timed_out.
        """
        if language != "python":
            return {
                "stdout": "",
                "stderr": f"Unsupported language: {language}",
                "exit_code": 1,
                "timed_out": False,
            }

        # Write code to a temp file
        code_file = Path(self.work_dir) / "run.py"
        code_file.write_text(code, encoding="utf-8")

        # Build docker run command
        cmd = [
            "docker", "run",
            "--rm",
            f"--memory={self.memory_limit}",
            f"--cpus={self.cpu_limit}",
            "--pids-limit=50",
            "--read-only",
            "--tmpfs=/tmp:size=64m",
            "-v", f"{self.work_dir}:/code:ro",
            "-w", "/code",
        ]

        if self.network_disabled:
            cmd.append("--network=none")

        if env_vars:
            for key, val in env_vars.items():
                cmd.extend(["-e", f"{key}={val}"])

        cmd.extend([self.image, "python", "/code/run.py"])

        logger.info("Executing in Docker sandbox: %s", " ".join(cmd[:10]))

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(), timeout=timeout
                )
                return {
                    "stdout": stdout_bytes.decode("utf-8", errors="replace")[:10_000],
                    "stderr": stderr_bytes.decode("utf-8", errors="replace")[:10_000],
                    "exit_code": proc.returncode or 0,
                    "timed_out": False,
                }
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
                return {
                    "stdout": "",
                    "stderr": f"Execution timed out after {timeout}s",
                    "exit_code": -1,
                    "timed_out": True,
                }

        except FileNotFoundError:
            return {
                "stdout": "",
                "stderr": "Docker is not installed or not available on PATH",
                "exit_code": -1,
                "timed_out": False,
            }
        except Exception as exc:
            return {
                "stdout": "",
                "stderr": f"Sandbox error: {exc}",
                "exit_code": -1,
                "timed_out": False,
            }
        finally:
            # Clean up code file
            try:
                code_file.unlink(missing_ok=True)
            except OSError:
                pass

    async def check_available(self) -> bool:
        """Check if Docker is available."""
        try:
            proc = await asyncio.create_subprocess_exec(
                "docker", "version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return proc.returncode == 0
        except (FileNotFoundError, OSError):
            return False

"""Example: Coding agent that writes and tests Python code."""

import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.core.agent import Agent
from src.core.types import AgentConfig
from src.tools.registry import ToolRegistry
from src.tools.code_executor import CodeExecutorTool
from src.tools.file_io import FileReadTool, FileWriteTool
from src.observability.logger import configure_logging


async def main() -> None:
    configure_logging(level="INFO")

    sandbox = "/tmp/agent-forge-coding"

    # Set up tools
    registry = ToolRegistry()
    registry.register(CodeExecutorTool())
    registry.register(FileReadTool(sandbox_dir=sandbox))
    registry.register(FileWriteTool(sandbox_dir=sandbox))

    # Configure the agent
    config = AgentConfig(
        name="coding-agent",
        system_prompt=(
            "You are an expert Python developer. When given a coding task:\n"
            "1. Write clean, well-documented Python code\n"
            "2. Save it to a file using file_write\n"
            "3. Test it using code_executor\n"
            "4. If tests fail, fix the code and re-test\n"
            "Always include type hints and docstrings."
        ),
        max_steps=15,
        token_budget=60_000,
    )

    agent = Agent(config=config, tool_registry=registry)

    # Run the agent
    task = (
        "Write a Python function that implements a binary search tree with insert, "
        "search, delete, and in-order traversal methods. Include a test that verifies "
        "all operations work correctly. Save the code to 'bst.py' and run the tests."
    )

    print(f"Task: {task}\n")
    result = await agent.run(task)

    print(f"\n{'='*60}")
    print(f"Result: {result.output[:1500]}")
    print(f"\nSteps: {result.steps_taken}")
    print(f"Tokens: {result.total_tokens.total}")
    print(f"Tool calls: {len(result.tool_calls)}")
    for tc in result.tool_calls:
        print(f"  - {tc.name}({', '.join(f'{k}=...' for k in tc.arguments)})")


if __name__ == "__main__":
    asyncio.run(main())

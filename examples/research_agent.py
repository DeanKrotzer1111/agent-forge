"""Example: Research agent that investigates a topic using web search and file writing."""

import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.core.agent import Agent
from src.core.types import AgentConfig
from src.tools.registry import ToolRegistry
from src.tools.web_search import WebSearchTool
from src.tools.file_io import FileWriteTool
from src.observability.logger import configure_logging


async def main() -> None:
    configure_logging(level="INFO")

    # Set up tools
    registry = ToolRegistry()
    registry.register(WebSearchTool())
    registry.register(FileWriteTool(sandbox_dir="/tmp/agent-forge-research"))

    # Configure the agent
    config = AgentConfig(
        name="research-agent",
        system_prompt=(
            "You are a research assistant. When given a topic, you should:\n"
            "1. Search the web for relevant information\n"
            "2. Synthesize the findings into a clear summary\n"
            "3. Save the summary to a file\n"
            "Be thorough but concise."
        ),
        max_steps=10,
        token_budget=50_000,
    )

    agent = Agent(config=config, tool_registry=registry)

    # Run the agent
    topic = "latest advancements in quantum computing 2025"
    if len(sys.argv) > 1:
        topic = " ".join(sys.argv[1:])

    print(f"Researching: {topic}\n")
    result = await agent.run(f"Research the following topic and save a summary to 'research.md': {topic}")

    print(f"\n{'='*60}")
    print(f"Result: {result.output[:1000]}")
    print(f"\nSteps: {result.steps_taken}")
    print(f"Tokens: {result.total_tokens.total}")
    print(f"Latency: {result.latency_ms:.0f}ms")
    if result.error:
        print(f"Error: {result.error}")


if __name__ == "__main__":
    asyncio.run(main())

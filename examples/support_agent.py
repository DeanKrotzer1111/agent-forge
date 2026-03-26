"""Example: Customer support bot with memory and API tools."""

import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.core.agent import Agent
from src.core.types import AgentConfig
from src.tools.registry import ToolRegistry
from src.tools.api_caller import APICallerTool
from src.tools.web_search import WebSearchTool
from src.memory.short_term import ShortTermMemory
from src.memory.long_term import LongTermMemory
from src.observability.logger import configure_logging


async def main() -> None:
    configure_logging(level="INFO")

    # Set up tools
    registry = ToolRegistry()
    registry.register(WebSearchTool())
    registry.register(APICallerTool())

    # Set up memory
    short_term = ShortTermMemory(max_messages=30)
    long_term = LongTermMemory(db_path="/tmp/agent-forge-support/memory.db")

    # Store some FAQ entries in long-term memory
    long_term.store("faq:refund", "Refunds are processed within 5-7 business days after approval.", {"category": "billing"})
    long_term.store("faq:pricing", "We offer Basic ($10/mo), Pro ($25/mo), and Enterprise (custom) plans.", {"category": "billing"})
    long_term.store("faq:hours", "Support is available Monday-Friday, 9 AM - 6 PM EST.", {"category": "general"})

    # Configure the agent
    config = AgentConfig(
        name="support-agent",
        system_prompt=(
            "You are a friendly and helpful customer support agent for TechCorp.\n\n"
            "Guidelines:\n"
            "- Be empathetic and professional\n"
            "- Answer questions using available knowledge\n"
            "- If you don't know something, search the web for help\n"
            "- Use the API caller to check service status if asked\n"
            "- Keep responses concise but thorough\n\n"
            "Known FAQ:\n"
            f"- Refunds: {long_term.retrieve('faq:refund')['value']}\n"
            f"- Pricing: {long_term.retrieve('faq:pricing')['value']}\n"
            f"- Hours: {long_term.retrieve('faq:hours')['value']}\n"
        ),
        max_steps=8,
        token_budget=30_000,
    )

    agent = Agent(config=config, tool_registry=registry, memory=short_term)

    # Simulate a conversation
    queries = [
        "Hi! I was charged twice for my Pro subscription last month. Can I get a refund?",
        "How long will the refund take to process?",
        "Also, I'm thinking of upgrading to Enterprise. What's included?",
    ]

    for query in queries:
        print(f"\nCustomer: {query}")
        result = await agent.run(query)
        print(f"\nAgent: {result.output[:500]}")
        print(f"  [Steps: {result.steps_taken}, Tokens: {result.total_tokens.total}]")

    # Clean up
    long_term.close()


if __name__ == "__main__":
    asyncio.run(main())

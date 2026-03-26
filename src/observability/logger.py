"""Structured logging configuration."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any


class StructuredFormatter(logging.Formatter):
    """JSON-based structured log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info and record.exc_info[1]:
            log_entry["exception"] = {
                "type": type(record.exc_info[1]).__name__,
                "message": str(record.exc_info[1]),
            }

        # Include extra fields
        for key in ("agent_id", "task_id", "tool_name", "latency_ms", "tokens"):
            if hasattr(record, key):
                log_entry[key] = getattr(record, key)

        return json.dumps(log_entry, default=str)


class HumanFormatter(logging.Formatter):
    """Human-readable formatter for development."""

    COLORS = {
        "DEBUG": "\033[36m",
        "INFO": "\033[32m",
        "WARNING": "\033[33m",
        "ERROR": "\033[31m",
        "CRITICAL": "\033[35m",
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, "")
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3]
        msg = record.getMessage()
        return f"{color}{ts} [{record.levelname:>7}] {record.name}: {msg}{self.RESET}"


_configured = False


def configure_logging(
    level: str = "INFO",
    structured: bool = False,
) -> None:
    """Configure the root agent-forge logger."""
    global _configured
    if _configured:
        return

    root_logger = logging.getLogger("agent_forge")
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    handler = logging.StreamHandler(sys.stderr)
    if structured:
        handler.setFormatter(StructuredFormatter())
    else:
        handler.setFormatter(HumanFormatter())

    root_logger.addHandler(handler)
    root_logger.propagate = False
    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Get a logger within the agent_forge namespace."""
    configure_logging()
    if name.startswith("src."):
        name = name.replace("src.", "agent_forge.", 1)
    elif not name.startswith("agent_forge"):
        name = f"agent_forge.{name}"
    return logging.getLogger(name)

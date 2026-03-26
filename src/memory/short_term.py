"""Sliding-window conversation buffer memory."""

from __future__ import annotations

from collections import deque
from typing import Optional

from ..core.types import Message


class ShortTermMemory:
    """Conversation buffer that keeps the most recent N messages.

    Provides a sliding window over the conversation history
    to stay within context length limits.
    """

    def __init__(self, max_messages: int = 50) -> None:
        self._max = max_messages
        self._messages: deque[Message] = deque(maxlen=max_messages)

    @property
    def size(self) -> int:
        return len(self._messages)

    def add(self, message: Message) -> None:
        """Add a message to the buffer."""
        self._messages.append(message)

    def add_many(self, messages: list[Message]) -> None:
        """Add multiple messages to the buffer."""
        for m in messages:
            self._messages.append(m)

    def get_context(self) -> list[Message]:
        """Return all messages in the current window."""
        return list(self._messages)

    def get_last(self, n: int = 1) -> list[Message]:
        """Return the last n messages."""
        items = list(self._messages)
        return items[-n:]

    def clear(self) -> None:
        """Clear all messages."""
        self._messages.clear()

    def pop_oldest(self) -> Optional[Message]:
        """Remove and return the oldest message."""
        if self._messages:
            return self._messages.popleft()
        return None

    def search(self, keyword: str) -> list[Message]:
        """Search messages containing a keyword."""
        keyword_lower = keyword.lower()
        return [m for m in self._messages if keyword_lower in m.content.lower()]

    def to_dict_list(self) -> list[dict]:
        """Export messages as list of dicts."""
        return [m.model_dump() for m in self._messages]

"""Tests for memory subsystems."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from src.core.types import Message, Role
from src.memory.short_term import ShortTermMemory
from src.memory.long_term import LongTermMemory
from src.memory.vector import VectorMemory


class TestShortTermMemory:
    """Tests for the sliding window conversation buffer."""

    def test_add_and_get(self, short_term_memory: ShortTermMemory) -> None:
        msg = Message(role=Role.USER, content="hello")
        short_term_memory.add(msg)
        context = short_term_memory.get_context()
        assert len(context) == 1
        assert context[0].content == "hello"

    def test_sliding_window(self) -> None:
        mem = ShortTermMemory(max_messages=3)
        for i in range(5):
            mem.add(Message(role=Role.USER, content=f"msg-{i}"))
        context = mem.get_context()
        assert len(context) == 3
        assert context[0].content == "msg-2"
        assert context[-1].content == "msg-4"

    def test_clear(self, short_term_memory: ShortTermMemory) -> None:
        short_term_memory.add(Message(role=Role.USER, content="test"))
        short_term_memory.clear()
        assert short_term_memory.size == 0

    def test_get_last(self, short_term_memory: ShortTermMemory) -> None:
        for i in range(5):
            short_term_memory.add(Message(role=Role.USER, content=f"msg-{i}"))
        last_two = short_term_memory.get_last(2)
        assert len(last_two) == 2
        assert last_two[0].content == "msg-3"

    def test_search(self, short_term_memory: ShortTermMemory) -> None:
        short_term_memory.add(Message(role=Role.USER, content="I like Python"))
        short_term_memory.add(Message(role=Role.USER, content="I like Rust"))
        short_term_memory.add(Message(role=Role.USER, content="Python is great"))
        results = short_term_memory.search("python")
        assert len(results) == 2

    def test_pop_oldest(self, short_term_memory: ShortTermMemory) -> None:
        short_term_memory.add(Message(role=Role.USER, content="first"))
        short_term_memory.add(Message(role=Role.USER, content="second"))
        oldest = short_term_memory.pop_oldest()
        assert oldest is not None
        assert oldest.content == "first"
        assert short_term_memory.size == 1


class TestLongTermMemory:
    """Tests for SQLite-backed persistent memory."""

    def test_store_and_retrieve(self, long_term_memory: LongTermMemory) -> None:
        long_term_memory.store("key1", "value1", {"tag": "test"})
        result = long_term_memory.retrieve("key1")
        assert result is not None
        assert result["value"] == "value1"
        assert result["metadata"]["tag"] == "test"

    def test_retrieve_missing(self, long_term_memory: LongTermMemory) -> None:
        result = long_term_memory.retrieve("nonexistent")
        assert result is None

    def test_update_existing(self, long_term_memory: LongTermMemory) -> None:
        long_term_memory.store("key1", "original")
        long_term_memory.store("key1", "updated")
        result = long_term_memory.retrieve("key1")
        assert result is not None
        assert result["value"] == "updated"

    def test_search_by_key(self, long_term_memory: LongTermMemory) -> None:
        long_term_memory.store("user:alice", "Alice data")
        long_term_memory.store("user:bob", "Bob data")
        long_term_memory.store("config:theme", "dark")
        results = long_term_memory.search_by_key("user:%")
        assert len(results) == 2

    def test_search_by_metadata(self, long_term_memory: LongTermMemory) -> None:
        long_term_memory.store("a", "1", {"category": "billing"})
        long_term_memory.store("b", "2", {"category": "support"})
        long_term_memory.store("c", "3", {"category": "billing"})
        results = long_term_memory.search_by_metadata({"category": "billing"})
        assert len(results) == 2

    def test_delete(self, long_term_memory: LongTermMemory) -> None:
        long_term_memory.store("key1", "value1")
        assert long_term_memory.delete("key1") is True
        assert long_term_memory.retrieve("key1") is None
        assert long_term_memory.delete("key1") is False

    def test_count(self, long_term_memory: LongTermMemory) -> None:
        assert long_term_memory.count() == 0
        long_term_memory.store("a", "1")
        long_term_memory.store("b", "2")
        assert long_term_memory.count() == 2

    def test_list_recent(self, long_term_memory: LongTermMemory) -> None:
        for i in range(5):
            long_term_memory.store(f"key-{i}", f"val-{i}")
        recent = long_term_memory.list_recent(limit=3)
        assert len(recent) == 3

    def test_access_count(self, long_term_memory: LongTermMemory) -> None:
        long_term_memory.store("key1", "value1")
        long_term_memory.retrieve("key1")
        long_term_memory.retrieve("key1")
        result = long_term_memory.retrieve("key1")
        assert result is not None
        assert result["access_count"] == 3


class TestVectorMemory:
    """Tests for in-memory vector store."""

    def test_add_and_search(self) -> None:
        mem = VectorMemory(embedding_dim=64)
        mem.add("Python is a programming language")
        mem.add("JavaScript runs in browsers")
        mem.add("Rust is a systems language")
        results = mem.search("programming language", top_k=2)
        assert len(results) == 2
        assert results[0]["score"] > 0

    def test_search_with_custom_embedding(self) -> None:
        mem = VectorMemory(embedding_dim=3)
        mem.add("doc1", embedding=np.array([1.0, 0.0, 0.0]))
        mem.add("doc2", embedding=np.array([0.0, 1.0, 0.0]))
        mem.add("doc3", embedding=np.array([0.9, 0.1, 0.0]))

        results = mem.search(np.array([1.0, 0.0, 0.0]), top_k=2)
        assert len(results) == 2
        # doc1 should be most similar to query
        assert results[0]["text"] == "doc1"
        assert results[0]["score"] > results[1]["score"]

    def test_metadata_filter(self) -> None:
        mem = VectorMemory(embedding_dim=64)
        mem.add("A about cats", metadata={"category": "animals"})
        mem.add("B about dogs", metadata={"category": "animals"})
        mem.add("C about code", metadata={"category": "tech"})

        results = mem.search("animals", metadata_filter={"category": "animals"})
        assert len(results) == 2
        assert all(r["metadata"]["category"] == "animals" for r in results)

    def test_min_score_filter(self) -> None:
        mem = VectorMemory(embedding_dim=3)
        mem.add("close", embedding=np.array([1.0, 0.0, 0.0]))
        mem.add("far", embedding=np.array([-1.0, 0.0, 0.0]))

        results = mem.search(np.array([1.0, 0.0, 0.0]), min_score=0.5)
        assert len(results) == 1
        assert results[0]["text"] == "close"

    def test_delete(self) -> None:
        mem = VectorMemory(embedding_dim=64)
        eid = mem.add("test entry")
        assert mem.size == 1
        assert mem.delete(eid) is True
        assert mem.size == 0

    def test_clear(self) -> None:
        mem = VectorMemory(embedding_dim=64)
        mem.add("a")
        mem.add("b")
        mem.clear()
        assert mem.size == 0

    def test_empty_search(self) -> None:
        mem = VectorMemory(embedding_dim=64)
        results = mem.search("anything")
        assert results == []

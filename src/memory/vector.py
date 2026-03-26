"""In-memory vector store for semantic similarity search."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np


@dataclass
class VectorEntry:
    """A stored vector with its text and metadata."""

    id: str
    text: str
    embedding: np.ndarray
    metadata: dict[str, Any] = field(default_factory=dict)


class VectorMemory:
    """In-memory vector store using numpy for cosine similarity search.

    Stores text with their embeddings and allows semantic search
    to find the most similar entries.
    """

    def __init__(self, embedding_dim: int = 1536) -> None:
        self._dim = embedding_dim
        self._entries: dict[str, VectorEntry] = {}

    @property
    def size(self) -> int:
        return len(self._entries)

    @staticmethod
    def _text_to_id(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    @staticmethod
    def _simple_embedding(text: str, dim: int) -> np.ndarray:
        """Create a deterministic pseudo-embedding from text.

        This is a fallback when no external embedding model is available.
        For production use, replace with a real embedding model call.
        """
        # Use character-level hashing to create a reproducible vector
        rng = np.random.RandomState(
            int(hashlib.md5(text.encode()).hexdigest(), 16) % (2**31)
        )
        vec = rng.randn(dim).astype(np.float32)
        # Normalize
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm
        return vec

    def add(
        self,
        text: str,
        embedding: Optional[np.ndarray] = None,
        metadata: dict[str, Any] | None = None,
        entry_id: str | None = None,
    ) -> str:
        """Add a text with its embedding to the store.

        If no embedding is provided, generates a simple pseudo-embedding.
        Returns the entry ID.
        """
        entry_id = entry_id or self._text_to_id(text)
        if embedding is None:
            embedding = self._simple_embedding(text, self._dim)

        if embedding.shape[0] != self._dim:
            raise ValueError(f"Embedding dim {embedding.shape[0]} != expected {self._dim}")

        # Normalize
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm

        self._entries[entry_id] = VectorEntry(
            id=entry_id,
            text=text,
            embedding=embedding,
            metadata=metadata or {},
        )
        return entry_id

    def search(
        self,
        query: str | np.ndarray,
        top_k: int = 5,
        min_score: float = 0.0,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Search for the most similar entries to the query.

        Args:
            query: Query text or embedding vector.
            top_k: Number of results to return.
            min_score: Minimum cosine similarity score.
            metadata_filter: Only return entries matching these metadata key-value pairs.

        Returns:
            List of dicts with keys: id, text, score, metadata.
        """
        if not self._entries:
            return []

        if isinstance(query, str):
            query_vec = self._simple_embedding(query, self._dim)
        else:
            query_vec = query

        norm = np.linalg.norm(query_vec)
        if norm > 0:
            query_vec = query_vec / norm

        # Build matrix of all embeddings
        ids = list(self._entries.keys())
        entries = [self._entries[eid] for eid in ids]

        # Apply metadata filter first
        if metadata_filter:
            filtered = [
                (i, e) for i, e in enumerate(entries)
                if all(e.metadata.get(k) == v for k, v in metadata_filter.items())
            ]
        else:
            filtered = list(enumerate(entries))

        if not filtered:
            return []

        indices, filt_entries = zip(*filtered)
        matrix = np.stack([e.embedding for e in filt_entries])

        # Cosine similarity (vectors are already normalized)
        scores = matrix @ query_vec

        # Sort by score descending
        sorted_indices = np.argsort(-scores)

        results = []
        for idx in sorted_indices[:top_k]:
            score = float(scores[idx])
            if score < min_score:
                break
            entry = filt_entries[idx]
            results.append({
                "id": entry.id,
                "text": entry.text,
                "score": score,
                "metadata": entry.metadata,
            })

        return results

    def get(self, entry_id: str) -> Optional[VectorEntry]:
        """Get an entry by ID."""
        return self._entries.get(entry_id)

    def delete(self, entry_id: str) -> bool:
        """Delete an entry by ID."""
        if entry_id in self._entries:
            del self._entries[entry_id]
            return True
        return False

    def clear(self) -> None:
        """Remove all entries."""
        self._entries.clear()

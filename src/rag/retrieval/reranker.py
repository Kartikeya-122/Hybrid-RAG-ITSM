"""Cross-encoder reranking: slow but precise, so it only sees ~20 candidates."""

from __future__ import annotations

from typing import Protocol

from rag.ingestion.models import Chunk


class Reranker(Protocol):
    def score(self, query: str, chunks: list[Chunk]) -> list[float]: ...


class CrossEncoderReranker:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import CrossEncoder  # heavy, keep lazy

        from rag.hf import load_cached

        self._model = load_cached(CrossEncoder, model_name, max_length=512)

    def score(self, query: str, chunks: list[Chunk]) -> list[float]:
        if not chunks:
            return []
        # The model reads query and passage TOGETHER, so every word of the
        # query can attend to every word of the passage. That joint reading is
        # what makes it more accurate than comparing two separate vectors.
        pairs = [(query, c.indexed_text) for c in chunks]
        return [float(s) for s in self._model.predict(pairs, show_progress_bar=False)]


class WordOverlapReranker:
    """Test double: scores by the fraction of query words present in the chunk."""

    def score(self, query: str, chunks: list[Chunk]) -> list[float]:
        q = set(query.lower().split())
        return [len(q & set(c.indexed_text.lower().split())) / max(len(q), 1) for c in chunks]

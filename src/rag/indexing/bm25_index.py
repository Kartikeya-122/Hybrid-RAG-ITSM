"""Sparse keyword index (BM25) over the same chunks as the vector index."""

from __future__ import annotations

import re

from rank_bm25 import BM25Okapi

from rag.ingestion.models import Chunk

# Keep identifiers whole: 'sc_req_item', 'HTTP', '401', 'glide.ui.autoclose.time'.
_TOKEN = re.compile(r"[a-z0-9]+(?:[_.\-][a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Lowercase, keep snake_case / dotted / hyphenated identifiers as single tokens
    AND also emit their parts, so a query for 'req item' still finds 'sc_req_item'
    while a query for 'sc_req_item' matches exactly."""
    tokens: list[str] = []
    for tok in _TOKEN.findall(text.lower()):
        tokens.append(tok)
        parts = re.split(r"[_.\-]", tok)
        if len(parts) > 1:
            tokens.extend(p for p in parts if p)
    return tokens


class BM25Index:
    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks
        self._bm25 = BM25Okapi([tokenize(c.indexed_text) for c in chunks]) if chunks else None

    def search(self, query: str, k: int = 10) -> list[tuple[Chunk, float]]:
        if self._bm25 is None:
            return []
        scores = self._bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [(self.chunks[i], float(scores[i])) for i in ranked if scores[i] > 0]

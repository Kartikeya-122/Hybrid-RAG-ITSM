"""Retrieval metrics: did the right passages reach the top k? No LLM, no cost.

Relevance is decided by evidence, not chunk ids: a chunk counts as relevant
to an evidence quote when it comes from one of the item's source documents
and contains the quote (after normalising). That makes the same golden set
usable for all three chunkers.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence

from pydantic import BaseModel

from rag.eval.golden import GoldenItem, normalise
from rag.ingestion.models import Chunk

KS = (1, 3, 5, 10, 20)


def evidence_ranks(item: GoldenItem, ranked: Sequence[Chunk]) -> list[int | None]:
    """For each evidence entry, the 1-based rank of the first chunk containing it
    (or any of its alternatives); None if no chunk in `ranked` does."""
    texts = [(c.source, normalise(c.text)) for c in ranked]
    out: list[int | None] = []
    for alts in item.evidence_alternatives:
        needles = [normalise(q) for q in alts]
        rank = next(
            (
                r
                for r, (src, t) in enumerate(texts, 1)
                if src in item.sources and any(n in t for n in needles)
            ),
            None,
        )
        out.append(rank)
    return out


class ItemRetrieval(BaseModel):
    id: str
    type: str
    ranks: list[int | None]  # per evidence quote
    top_score: float | None = None  # best final score (rerank logit when reranking)

    def recall_at(self, k: int) -> float:
        """Share of this item's evidence quotes found in the top k."""
        return sum(1 for r in self.ranks if r is not None and r <= k) / len(self.ranks)

    def hit_at(self, k: int) -> bool:
        return any(r is not None and r <= k for r in self.ranks)

    def complete_at(self, k: int) -> bool:
        """All evidence present: what a multi-hop question actually needs."""
        return all(r is not None and r <= k for r in self.ranks)

    def reciprocal_rank(self, k: int = 10) -> float:
        found = [r for r in self.ranks if r is not None and r <= k]
        return 1.0 / min(found) if found else 0.0


class RetrievalSummary(BaseModel):
    n: int
    recall: dict[int, float]  # mean evidence recall@k
    hit: dict[int, float]
    complete: dict[int, float]
    mrr10: float


def summarise(rows: list[ItemRetrieval]) -> RetrievalSummary:
    n = len(rows)
    if n == 0:
        return RetrievalSummary(n=0, recall={}, hit={}, complete={}, mrr10=0.0)
    return RetrievalSummary(
        n=n,
        recall={k: round(statistics.fmean(r.recall_at(k) for r in rows), 4) for k in KS},
        hit={k: round(sum(r.hit_at(k) for r in rows) / n, 4) for k in KS},
        complete={k: round(sum(r.complete_at(k) for r in rows) / n, 4) for k in KS},
        mrr10=round(statistics.fmean(r.reciprocal_rank(10) for r in rows), 4),
    )

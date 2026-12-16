"""Reciprocal Rank Fusion (Cormack, Clarke & Buettcher, 2009).

score(d) = sum over lists L of  weight_L / (k + rank_L(d))

Only RANKS are used, never raw scores. That is the whole point: a BM25 score
of 22.5 and a cosine of 0.90 live on unrelated scales, so adding them is
meaningless, but "1st in both lists" means the same thing in both.
"""

from __future__ import annotations

from rag.retrieval.models import ScoredChunk


def rrf(
    rankings: dict[str, list[ScoredChunk]],
    k: int = 60,
    weights: dict[str, float] | None = None,
) -> list[ScoredChunk]:
    weights = weights or {}
    scores: dict[str, float] = {}
    chunks = {}
    for name, ranked in rankings.items():
        w = weights.get(name, 1.0)
        for item in ranked:
            cid = item.chunk.id
            # A document missing from a list simply gets no contribution from it.
            scores[cid] = scores.get(cid, 0.0) + w / (k + item.rank)
            chunks[cid] = item.chunk
    # Ties broken by id so results are deterministic run to run.
    ordered = sorted(scores, key=lambda cid: (-scores[cid], cid))
    return [
        ScoredChunk(chunk=chunks[cid], score=scores[cid], rank=i)
        for i, cid in enumerate(ordered, start=1)
    ]

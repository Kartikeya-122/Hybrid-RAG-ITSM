"""Combine three signals into one confidence score.

HONEST LABEL: this is a hand-weighted heuristic, not a probability. The
weights are a starting point; Phase 4 checks whether high-confidence answers
are actually right more often than low-confidence ones.
"""

from __future__ import annotations

import math

from rag.generation.models import Claim, Confidence

W_RETRIEVAL, W_SUPPORT, W_COVERAGE = 0.25, 0.55, 0.20
_CREDIT = {"supported": 1.0, "partial": 0.5, "unsupported": 0.0, "unverified": 0.0}


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def score_confidence(top_rerank: float | None, claims: list[Claim]) -> Confidence:
    """top_rerank is None when reranking is off; retrieval then counts as neutral 0.5."""
    retrieval = sigmoid(top_rerank) if top_rerank is not None else 0.5
    checked = [c for c in claims if not c.is_gap]  # gap sentences aren't claims about facts
    if checked:
        # a sentence the output guard blocked earns nothing, whatever the verifier said
        support = sum(0.0 if c.blocked else _CREDIT[c.verdict] for c in checked) / len(checked)
        coverage = sum(1 for c in checked if c.citations) / len(checked)
    else:
        support = coverage = 0.0
    score = W_RETRIEVAL * retrieval + W_SUPPORT * support + W_COVERAGE * coverage
    label = "high" if score >= 0.8 else "medium" if score >= 0.6 else "low"
    return Confidence(
        score=round(score, 4),
        label=label,
        retrieval=round(retrieval, 4),
        support=round(support, 4),
        coverage=round(coverage, 4),
    )

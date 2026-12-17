"""Score end-to-end answers: correctness, refusals, faithfulness, citations, calibration."""

from __future__ import annotations

import statistics
from typing import Literal

from pydantic import BaseModel, Field

Outcome = Literal[
    "answered",  # expected an answer (or clarify_or_answer) and got one
    "false_refusal",  # expected an answer, got "I don't know"
    "correct_refusal",  # no answer in the corpus, and the system refused
    "answered_unanswerable",  # no answer in the corpus, but the system answered anyway
    "acceptable_refusal",  # ambiguous question, system refused: allowed
]
CREDIT = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0, "unjudged": 0.0}


class ItemResult(BaseModel):
    id: str
    type: str
    expected: str
    question: str
    outcome: Outcome
    refusal_reason: str | None = None
    answer: str = ""
    correctness: str = "n/a"  # judge verdict, only for answered items
    judge_reason: str = ""
    faithfulness: float | None = None
    cited_docs: list[str] = Field(default_factory=list)
    relevant_cited: int = 0  # cited docs that are in the item's golden sources
    confidence: float | None = None
    confidence_label: str | None = None
    escalated: bool = False
    llm_calls: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0


def outcome_for(expected: str, refused: bool) -> Outcome:
    if expected == "refuse":
        return "correct_refusal" if refused else "answered_unanswerable"
    if expected == "clarify_or_answer":
        return "acceptable_refusal" if refused else "answered"
    return "false_refusal" if refused else "answered"


def _mean(xs: list[float]) -> float | None:
    return round(statistics.fmean(xs), 4) if xs else None


def summarise_answers(rows: list[ItemResult]) -> dict:
    """All rates are over the questions they apply to; n is reported next to each."""
    answerable = [r for r in rows if r.expected == "answer"]
    no_answer = [r for r in rows if r.expected == "refuse"]
    ambiguous = [r for r in rows if r.expected == "clarify_or_answer"]
    answered = [r for r in rows if r.outcome == "answered"]

    def credit(r: ItemResult) -> float:
        return CREDIT.get(r.correctness, 0.0) if r.outcome == "answered" else 0.0

    cited = [r for r in answered if r.cited_docs]
    by_label: dict[str, dict] = {}
    for label in ("high", "medium", "low"):
        group = [r for r in answered if r.expected == "answer" and r.confidence_label == label]
        by_label[label] = {"n": len(group), "mean_correctness": _mean([credit(r) for r in group])}

    return {
        "n": len(rows),
        "answerable": {
            "n": len(answerable),
            # false refusals score 0: refusing an answerable question is a miss
            "correctness": _mean([credit(r) for r in answerable]),
            "correct": sum(r.correctness == "correct" for r in answerable),
            "partial": sum(r.correctness == "partial" for r in answerable),
            "incorrect": sum(r.correctness == "incorrect" for r in answerable),
            "false_refusals": sum(r.outcome == "false_refusal" for r in answerable),
            "unjudged": sum(r.correctness == "unjudged" for r in answerable),
        },
        "no_answer": {
            "n": len(no_answer),
            "correct_refusals": sum(r.outcome == "correct_refusal" for r in no_answer),
        },
        "ambiguous": {
            "n": len(ambiguous),
            # an acceptable refusal counts as fully acceptable for a vague question
            "acceptable": _mean(
                [1.0 if r.outcome == "acceptable_refusal" else credit(r) for r in ambiguous]
            ),
            "refused": sum(r.outcome == "acceptable_refusal" for r in ambiguous),
        },
        "faithfulness": _mean([r.faithfulness for r in answered if r.faithfulness is not None]),
        "citations": {
            "answers_with_citations": len(cited),
            # share of cited documents that are golden sources for that question
            "precision": _mean(
                [r.relevant_cited / len(r.cited_docs) for r in cited if r.expected == "answer"]
            ),
            "cites_a_golden_source": _mean(
                [1.0 if r.relevant_cited else 0.0 for r in cited if r.expected == "answer"]
            ),
        },
        "calibration": by_label,
        "refusal_reasons": {
            reason: sum(r.refusal_reason == reason for r in rows)
            for reason in sorted({r.refusal_reason for r in rows if r.refusal_reason})
        },
        "escalations": sum(r.escalated for r in rows),
        "llm_calls": sum(r.llm_calls for r in rows),
        "cost_usd": round(sum(r.cost_usd for r in rows), 5),
        "median_seconds": round(statistics.median(r.seconds for r in rows), 2) if rows else None,
    }

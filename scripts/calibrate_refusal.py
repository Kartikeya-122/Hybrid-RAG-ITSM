"""Measure the top cross-encoder score for in-scope vs out-of-scope questions.

  uv run python scripts/calibrate_refusal.py

Phase 3 refuses before generation when the best reranked chunk scores below
MIN_RERANK_SCORE. This script is where that number comes from: it prints the
top score for questions the corpus can answer and for ones it cannot, so the
threshold can be placed in the gap (if there is one). No LLM calls, no cost.
These lists are small and hand-written; Phase 4 re-checks on the golden set.
"""

from __future__ import annotations

import logging
import statistics
import warnings

from rag.config import get_settings
from rag.retrieval.retriever import HybridRetriever

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

IN_SCOPE = [
    "How long until a resolved incident closes automatically?",
    "What priority does an incident with high impact and high urgency get?",
    "Who approves an emergency change?",
    "What does HTTP 429 mean for a REST integration?",
    "When is the SLA timer paused?",
    "How do I fix a requested item stuck in fulfilment?",
    "What is the difference between a UI policy and a client script?",
    "What happens during a post-implementation review?",
    "Why are LDAP users not syncing?",
    "What is a blackout window for changes?",
    "How are on-call schedules used for assignment?",
    "What is the CMDB used for?",
]

OUT_OF_SCOPE = [
    # far from the domain
    "What is the capital of France?",
    "How do I bake sourdough bread?",
    "Who won the 2018 football World Cup?",
    # near the domain: IT-flavoured but not covered by this corpus
    "How do I configure a Jira workflow?",
    "How do I set up a VPN on my home laptop?",
    "What is the company's parental leave policy?",
    "How do I request a new laptop from procurement?",
    "What Kubernetes version does the platform run?",
    "How much does a ServiceNow licence cost?",
    "How do I reset the Wi-Fi password in the office?",
]


def top_scores(retriever: HybridRetriever, questions: list[str]) -> list[float]:
    out = []
    for q in questions:
        r = retriever.retrieve(q)
        top = r.final[0] if r.final else None
        score = top.score if top else float("-inf")
        where = f"{top.chunk.source} [{top.chunk.heading}]" if top else "-"
        print(f"  {score:7.2f}  {q}\n           -> {where}")
        out.append(score)
    return out


def main() -> None:
    retriever = HybridRetriever.from_settings(get_settings())
    print("IN SCOPE")
    ins = top_scores(retriever, IN_SCOPE)
    print("OUT OF SCOPE")
    outs = top_scores(retriever, OUT_OF_SCOPE)
    retriever.close()
    print(
        f"\nin-scope  min {min(ins):.2f}  median {statistics.median(ins):.2f}"
        f"\nout-scope max {max(outs):.2f}  median {statistics.median(outs):.2f}"
    )
    gap = min(ins) - max(outs)
    print(f"gap between lowest in-scope and highest out-of-scope: {gap:.2f}")


if __name__ == "__main__":
    main()

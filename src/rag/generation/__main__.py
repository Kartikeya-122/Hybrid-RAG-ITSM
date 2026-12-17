"""CLI: uv run python -m rag.generation "question" [--debug] [--no-cache]"""

from __future__ import annotations

import argparse
import logging
import warnings

from rag.config import get_settings
from rag.generation.answerer import Answerer
from rag.generation.models import Answer
from rag.llm import LLMRouter


def render(a: Answer, debug: bool) -> str:
    lines = [a.text, ""]
    if a.status == "answered":
        lines.append("Sources:")
        lines += [f"  [{s.number}] {s.label}" for s in a.cited_sources]
    else:
        lines.append(f"(refused: {a.refusal_reason})")
        if a.error:
            lines.append(f"(error: {a.error[:200]})")
    if a.confidence:
        c = a.confidence
        lines.append(
            f"\nConfidence {c.score:.2f} ({c.label})  "
            f"retrieval {c.retrieval:.2f} | support {c.support:.2f} | coverage {c.coverage:.2f}"
        )
    if a.dropped_claims:
        lines.append(f"Dropped {len(a.dropped_claims)} unsupported sentence(s); see --debug.")
    model = f"{a.model}{' (escalated)' if a.escalated else ''}" if a.model else "none"
    lines.append(f"Model {model}  |  LLM calls {a.llm_calls}  |  cost ${a.cost_usd:.5f}")
    if debug:
        lines.append("\n--- retrieved sources (sent to the model only if it was called) ---")
        lines += [f"  [{s.number}] {s.rerank_score:6.2f}  {s.label}" for s in a.sources]
        if a.draft:
            lines += ["\n--- raw draft ---", a.draft]
        if a.claims:
            lines.append("\n--- claim checks ---")
            for c in a.claims:
                cites = ",".join(map(str, c.citations)) or "-"
                bad = f" INVALID{c.invalid_citations}" if c.invalid_citations else ""
                lines.append(f"  {c.index}. [{c.verdict:11}] cites {cites}{bad}  {c.text}")
                if c.reason:
                    lines.append(f"       why: {c.reason}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Answer a question from the indexed corpus.")
    ap.add_argument("question")
    ap.add_argument("--strategy", choices=["fixed", "structure", "semantic"], default=None)
    ap.add_argument("--debug", action="store_true", help="show draft, sources and claim checks")
    ap.add_argument("--no-cache", action="store_true", help="force fresh LLM calls")
    args = ap.parse_args()

    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    settings = get_settings()
    answerer = Answerer.from_settings(settings, args.strategy)
    if args.no_cache:
        answerer.router = LLMRouter(settings, use_cache=False)
    try:
        print(render(answerer.ask(args.question), args.debug))
    finally:
        answerer.close()


if __name__ == "__main__":
    main()

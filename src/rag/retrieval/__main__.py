"""CLI: uv run python -m rag.retrieval "query" [--mode hybrid|dense|sparse] [--debug]"""

from __future__ import annotations

import argparse
import logging
import warnings

from rag.config import get_settings
from rag.retrieval.debug import format_trace
from rag.retrieval.retriever import HybridRetriever


def main() -> None:
    ap = argparse.ArgumentParser(description="Retrieve chunks for a query.")
    ap.add_argument("query")
    ap.add_argument("--mode", choices=["hybrid", "dense", "sparse"], default=None)
    ap.add_argument("--strategy", choices=["fixed", "structure", "semantic"], default=None)
    ap.add_argument("--no-rerank", action="store_true")
    ap.add_argument("--debug", action="store_true", help="show every stage's ranking")
    ap.add_argument("--show", type=int, default=8)
    args = ap.parse_args()

    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    settings = get_settings()
    retriever = HybridRetriever.from_settings(settings, args.strategy)
    result = retriever.retrieve(args.query, mode=args.mode, rerank=not args.no_rerank)
    retriever.close()
    if args.debug:
        print(format_trace(result, args.show))
    else:
        for sc in result.final:
            print(f"{sc.rank}. {sc.score:.4f}  {sc.chunk.source}  [{sc.chunk.heading}]")


if __name__ == "__main__":
    main()

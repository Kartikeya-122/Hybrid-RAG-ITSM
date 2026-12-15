"""CLI: uv run python -m rag.ingestion --strategy structure"""

from __future__ import annotations

import argparse

from rag.config import get_settings
from rag.indexing.embedder import SentenceTransformerEmbedder
from rag.ingestion.pipeline import ingest
from rag.logging_setup import configure_logging


def main() -> None:
    ap = argparse.ArgumentParser(description="Ingest the corpus into the indexes.")
    ap.add_argument("--strategy", choices=["fixed", "structure", "semantic", "all"], default=None)
    args = ap.parse_args()

    settings = get_settings()
    configure_logging(settings.log_level)
    embedder = SentenceTransformerEmbedder(settings.embedding_model)
    strategies = ["fixed", "structure", "semantic"] if args.strategy == "all" else [args.strategy]
    for s in strategies:
        report = ingest(settings, embedder, strategy=s)
        print(report.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

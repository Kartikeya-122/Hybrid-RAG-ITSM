"""Build the search indexes so the API has something to serve.

    uv run python scripts/seed.py                 # the configured chunker (default: semantic)
    uv run python scripts/seed.py --strategy all  # all three
    uv run python scripts/seed.py --force         # rebuild even if an index exists

Idempotent: if the chunk file exists and the vector store holds the same number of
points, the strategy is skipped, so `docker compose up` can run it on every start.
With QDRANT_URL set (Docker), it first waits for the Qdrant server to accept requests.
"""

from __future__ import annotations

import argparse
import sys
import time

from rag.config import get_settings
from rag.indexing.vector_store import VectorStore
from rag.ingestion.pipeline import chunks_path, ingest, load_chunks
from rag.logging_setup import configure_logging


def wait_for_qdrant(url: str, timeout_s: float = 60.0) -> None:
    from qdrant_client import QdrantClient

    deadline = time.monotonic() + timeout_s
    while True:
        try:
            QdrantClient(url=url, timeout=3).get_collections()
            return
        except Exception as e:  # connection refused while the container starts
            if time.monotonic() > deadline:
                sys.exit(f"Qdrant at {url} not reachable after {timeout_s:.0f} s: {e}")
            print(f"waiting for Qdrant at {url} ...", flush=True)
            time.sleep(2)


def already_built(settings, strategy: str) -> bool:
    path = chunks_path(settings.index_dir, strategy)
    if not path.exists():
        return False
    store = VectorStore(settings.qdrant_path, strategy, dim=1, url=settings.qdrant_url)
    try:
        if not store.client.collection_exists(strategy):
            return False
        return store.count() == len(load_chunks(path))
    finally:
        store.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="Build indexes for the API.")
    ap.add_argument("--strategy", choices=["fixed", "structure", "semantic", "all"])
    ap.add_argument("--force", action="store_true", help="rebuild even if up to date")
    args = ap.parse_args()

    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.qdrant_url:
        wait_for_qdrant(settings.qdrant_url)

    if args.strategy == "all":
        strategies = ["fixed", "structure", "semantic"]
    else:
        strategies = [args.strategy or settings.chunk_strategy]
    todo = [s for s in strategies if args.force or not already_built(settings, s)]
    for s in sorted(set(strategies) - set(todo)):
        print(f"{s}: index up to date, skipping (use --force to rebuild)")
    if not todo:
        return

    from rag.indexing.embedder import SentenceTransformerEmbedder

    embedder = SentenceTransformerEmbedder(settings.embedding_model)
    for s in todo:
        r = ingest(settings, embedder, strategy=s)
        print(
            f"{s}: {r.documents} documents -> {r.chunks_indexed} chunks "
            f"({len(r.duplicates_dropped)} near-duplicates dropped), hash {r.chunks_hash}"
        )


if __name__ == "__main__":
    main()

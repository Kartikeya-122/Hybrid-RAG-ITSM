"""End-to-end ingestion: load -> chunk -> embed -> dedup -> index (vector + BM25)."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import numpy as np
from pydantic import BaseModel

from rag.config import Settings
from rag.indexing.bm25_index import BM25Index
from rag.indexing.embedder import Embedder
from rag.indexing.vector_store import VectorStore
from rag.ingestion.chunking import get_chunker
from rag.ingestion.dedup import deduplicate
from rag.ingestion.loaders import load_corpus
from rag.ingestion.models import Chunk

log = logging.getLogger(__name__)


class IngestReport(BaseModel):
    strategy: str
    documents: int
    chunks_before_dedup: int
    chunks_indexed: int
    duplicates_dropped: list[dict]
    avg_words_per_chunk: float
    chunks_hash: str  # fingerprint shared by both indexes: proof they are in sync


def chunks_path(index_dir: Path, strategy: str) -> Path:
    return index_dir / strategy / "chunks.jsonl"


def save_chunks(chunks: list[Chunk], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(c.model_dump_json() for c in chunks) + "\n", "utf-8")


def load_chunks(path: Path) -> list[Chunk]:
    return [Chunk.model_validate_json(ln) for ln in path.read_text("utf-8").splitlines() if ln]


def fingerprint(chunks: list[Chunk]) -> str:
    return hashlib.sha1("|".join(c.id for c in chunks).encode()).hexdigest()[:12]


def ingest(
    settings: Settings,
    embedder: Embedder,
    strategy: str | None = None,
    corpus_dir: Path | None = None,
    qdrant_path: Path | None | str = "default",
) -> IngestReport:
    strategy = strategy or settings.chunk_strategy
    corpus_dir = corpus_dir or settings.corpus_dir
    path = settings.qdrant_path if qdrant_path == "default" else qdrant_path

    docs = load_corpus(corpus_dir)
    chunker = get_chunker(strategy, settings, embedder)
    chunks = [c for d in docs for c in chunker.chunk(d)]
    log.info("loaded %d docs -> %d chunks (%s)", len(docs), len(chunks), strategy)

    vectors = embedder.embed_documents([c.indexed_text for c in chunks])
    result = deduplicate(chunks, vectors, settings.dedup_threshold)
    for dropped, twin, sim in result.dropped:
        log.info("dedup: dropped %s (%.3f similar to %s)", dropped.source, sim, twin.source)

    # Both indexes are built from the SAME kept list in one pass.
    save_chunks(result.kept, chunks_path(settings.index_dir, strategy))
    # A Qdrant server (settings.qdrant_url) wins over the on-disk path, except when a
    # caller passes qdrant_path=None explicitly for an in-memory test index.
    url = settings.qdrant_url if qdrant_path == "default" else None
    store = VectorStore(path, collection=strategy, dim=embedder.dim, url=url)
    store.reset()
    store.upsert(result.kept, result.kept_vectors)
    store.close()
    BM25Index(
        result.kept
    )  # BM25 is rebuilt from chunks.jsonl at load time; built here to fail fast

    words = [len(c.text.split()) for c in result.kept]
    return IngestReport(
        strategy=strategy,
        documents=len(docs),
        chunks_before_dedup=len(chunks),
        chunks_indexed=len(result.kept),
        duplicates_dropped=[
            {"dropped": d.source, "twin": t.source, "similarity": round(s, 4)}
            for d, t, s in result.dropped
        ],
        avg_words_per_chunk=round(float(np.mean(words)), 1) if words else 0.0,
        chunks_hash=fingerprint(result.kept),
    )

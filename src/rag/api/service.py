"""The pipeline behind the API: built once at start-up, shared by every request.

Loading the embedder, reranker and indexes takes ~12 s, so it happens once in the
app's lifespan, never per request. The heavy work (retrieval, LLM calls, ingestion)
is synchronous and runs in a worker thread; a lock lets only one of them run at a
time, because the GPU serves one local model call at a time anyway and the embedded
Qdrant store must not be rebuilt while a question is being answered.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Protocol

import httpx

from rag.api.schemas import (
    AskResponse,
    DocumentOut,
    DocumentsResponse,
    HealthResponse,
    IngestResponse,
)
from rag.config import RetrievalMode, Settings
from rag.generation.answerer import Answerer
from rag.ingestion.pipeline import chunks_path, ingest, load_chunks

log = logging.getLogger(__name__)
TASKS = ("generate", "verify", "escalate", "judge")


class IndexNotReady(RuntimeError):
    """No index on disk / in Qdrant yet: run the seed script or POST /v1/ingest."""


class Service(Protocol):
    """What the HTTP layer needs. Tests provide a fake with the same methods."""

    settings: Settings

    def ask(self, question: str, mode: RetrievalMode | None) -> AskResponse: ...
    def ingest(self, strategy: str | None) -> IngestResponse: ...
    def documents(self) -> DocumentsResponse: ...
    def health(self) -> HealthResponse: ...


class RagService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._answerer: Answerer | None = None
        self._lock = threading.Lock()

    # --- lifecycle -------------------------------------------------------------
    def load(self) -> None:
        """Build the pipeline. A missing index is not fatal: the API starts, reports
        itself as degraded, and answers 503 until an ingest succeeds."""
        with self._lock:
            self._load_locked()

    def _load_locked(self) -> None:
        path = chunks_path(self.settings.index_dir, self.settings.chunk_strategy)
        if not path.exists():
            log.warning("no index at %s; POST /v1/ingest or run scripts/seed.py", path)
            self._answerer = None
            return
        self._answerer = Answerer.from_settings(self.settings)

    def close(self) -> None:
        with self._lock:
            if self._answerer:
                self._answerer.close()
                self._answerer = None

    # --- operations --------------------------------------------------------------
    def ask(self, question: str, mode: RetrievalMode | None = None) -> AskResponse:
        with self._lock:
            if self._answerer is None:
                raise IndexNotReady("index not built")
            t0 = time.perf_counter()
            answer = self._answerer.ask(question, mode=mode)
            ms = int((time.perf_counter() - t0) * 1000)
        return AskResponse.from_answer(answer, self.settings.chunk_strategy, ms)

    def ingest(self, strategy: str | None = None) -> IngestResponse:
        from rag.indexing.embedder import SentenceTransformerEmbedder

        strategy = strategy or self.settings.chunk_strategy
        with self._lock:
            t0 = time.perf_counter()
            # Reuse the loaded embedder (saves ~10 s), then release the store: embedded
            # Qdrant holds a file lock that the rebuild needs.
            embedder = getattr(getattr(self._answerer, "retriever", None), "embedder", None)
            if self._answerer:
                self._answerer.close()
                self._answerer = None
            embedder = embedder or SentenceTransformerEmbedder(self.settings.embedding_model)
            try:
                report = ingest(self.settings, embedder, strategy=strategy)
            finally:
                self._load_locked()  # serve again, from the new index if it was ours
            seconds = round(time.perf_counter() - t0, 1)
        return IngestResponse(**report.model_dump(), seconds=seconds)

    def documents(self) -> DocumentsResponse:
        path = chunks_path(self.settings.index_dir, self.settings.chunk_strategy)
        if not path.exists():
            raise IndexNotReady("index not built")
        chunks = load_chunks(path)
        counts = Counter(c.source for c in chunks)
        titles = {c.source: c.title for c in chunks}
        docs = [
            DocumentOut(
                source=src,
                title=titles[src],
                doc_type=Path(src).suffix.lstrip(".").lower(),
                chunks=n,
            )
            for src, n in sorted(counts.items())
        ]
        return DocumentsResponse(
            chunk_strategy=self.settings.chunk_strategy, total=len(docs), documents=docs
        )

    def health(self) -> HealthResponse:
        # No lock: health must answer even while a 30 s question is running.
        path = chunks_path(self.settings.index_dir, self.settings.chunk_strategy)
        chunks = len(load_chunks(path)) if path.exists() else 0
        loaded = self._answerer is not None
        llm_ok = self._llm_reachable()
        return HealthResponse(
            status="ok" if loaded and llm_ok else "degraded",
            index_loaded=loaded,
            chunks=chunks,
            llm_reachable=llm_ok,
            chunk_strategy=self.settings.chunk_strategy,
            models={t: str(self.settings.model_for(t)) for t in TASKS},
        )

    def _llm_reachable(self) -> bool:
        """Ping Ollama if any task uses it; cloud providers are assumed reachable."""
        if not any(self.settings.model_for(t).provider == "ollama" for t in TASKS):
            return True
        try:
            r = httpx.get(f"{self.settings.ollama_base_url}/api/tags", timeout=2.0)
            return r.status_code == 200
        except httpx.HTTPError:
            return False

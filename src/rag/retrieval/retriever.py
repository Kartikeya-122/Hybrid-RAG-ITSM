"""Hybrid retriever: dense + sparse -> RRF -> cross-encoder rerank."""

from __future__ import annotations

from rag.config import RetrievalMode, Settings
from rag.indexing.bm25_index import BM25Index
from rag.indexing.embedder import Embedder
from rag.indexing.vector_store import VectorStore
from rag.retrieval.fusion import rrf
from rag.retrieval.models import RetrievalResult, ScoredChunk, StageTrace
from rag.retrieval.reranker import Reranker


def _ranked(pairs) -> list[ScoredChunk]:
    return [ScoredChunk(chunk=c, score=s, rank=i) for i, (c, s) in enumerate(pairs, start=1)]


class HybridRetriever:
    def __init__(
        self,
        settings: Settings,
        embedder: Embedder,
        store: VectorStore,
        bm25: BM25Index,
        reranker: Reranker | None,
    ) -> None:
        self.settings, self.embedder, self.store = settings, embedder, store
        self.bm25, self.reranker = bm25, reranker

    @classmethod
    def from_settings(cls, settings: Settings, strategy: str | None = None) -> HybridRetriever:
        """Wire up the real components from the Phase 1 indexes on disk."""
        from rag.indexing.embedder import SentenceTransformerEmbedder
        from rag.ingestion.pipeline import chunks_path, load_chunks
        from rag.retrieval.reranker import CrossEncoderReranker

        strategy = strategy or settings.chunk_strategy
        embedder = SentenceTransformerEmbedder(settings.embedding_model)
        store = VectorStore(settings.qdrant_path, strategy, embedder.dim, settings.qdrant_url)
        bm25 = BM25Index(load_chunks(chunks_path(settings.index_dir, strategy)))
        reranker = CrossEncoderReranker(settings.reranker_model) if settings.rerank else None
        return cls(settings, embedder, store, bm25, reranker)

    def close(self) -> None:
        """Release the local Qdrant lock; otherwise interpreter shutdown prints noise."""
        self.store.close()

    def retrieve(
        self,
        query: str,
        mode: RetrievalMode | None = None,
        top_n: int | None = None,
        rerank: bool | None = None,
    ) -> RetrievalResult:
        s = self.settings
        mode = mode or s.retrieval_mode
        top_n = top_n or s.rerank_top_n
        do_rerank = (s.rerank if rerank is None else rerank) and self.reranker is not None
        trace: list[StageTrace] = []

        lists: dict[str, list[ScoredChunk]] = {}
        if mode in ("hybrid", "dense"):
            dense = _ranked(self.store.search(self.embedder.embed_query(query), s.candidates_k))
            trace.append(StageTrace(name="dense", results=dense))
            lists["dense"] = dense
        if mode in ("hybrid", "sparse"):
            sparse = _ranked(self.bm25.search(query, s.candidates_k))
            trace.append(StageTrace(name="sparse", results=sparse))
            lists["sparse"] = sparse

        if mode == "hybrid":
            candidates = rrf(
                lists, k=s.rrf_k, weights={"dense": s.weight_dense, "sparse": s.weight_sparse}
            )[: s.candidates_k]
            trace.append(StageTrace(name="fused", results=candidates))
        else:
            candidates = next(iter(lists.values()))

        if do_rerank and candidates:
            scores = self.reranker.score(query, [c.chunk for c in candidates])
            order = sorted(zip(candidates, scores, strict=True), key=lambda x: -x[1])
            reranked = _ranked((c.chunk, sc) for c, sc in order)
            trace.append(StageTrace(name="reranked", results=reranked))
            final = reranked[:top_n]
        else:
            final = candidates[:top_n]

        return RetrievalResult(query=query, mode=mode, final=final, trace=trace)

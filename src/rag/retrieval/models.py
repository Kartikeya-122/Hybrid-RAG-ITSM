from __future__ import annotations

from pydantic import BaseModel, Field

from rag.ingestion.models import Chunk


class ScoredChunk(BaseModel):
    """A chunk with its score and rank at one stage (ranks are 1-based)."""

    chunk: Chunk
    score: float
    rank: int


class StageTrace(BaseModel):
    name: str  # dense | sparse | fused | reranked
    results: list[ScoredChunk]


class RetrievalResult(BaseModel):
    query: str
    mode: str
    final: list[ScoredChunk]
    trace: list[StageTrace] = Field(default_factory=list)  # every stage, for debug mode

    def stage(self, name: str) -> StageTrace | None:
        return next((t for t in self.trace if t.name == name), None)

    def rank_in(self, stage: str, chunk_id: str) -> int | None:
        t = self.stage(stage)
        if t is None:
            return None
        return next((s.rank for s in t.results if s.chunk.id == chunk_id), None)

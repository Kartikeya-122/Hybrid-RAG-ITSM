"""The API's public contract. These models validate every request and shape every
response, and FastAPI turns them into the OpenAPI schema served at /docs.

Internal models (Answer, Chunk, ...) are deliberately NOT returned as-is: the API
contract should change only when we decide to change it, not whenever an internal
field is renamed.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from rag.config import ChunkStrategy, RetrievalMode
from rag.generation.models import Answer


class AskRequest(BaseModel):
    # extra="forbid": a misspelt field ("quesiton") is a 422 error, not silently ignored
    model_config = ConfigDict(extra="forbid")

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)
    ] = Field(examples=["Who approves an emergency change?"])
    mode: RetrievalMode | None = Field(
        None, description="Override the retrieval mode for this question (default: config)."
    )


class SourceOut(BaseModel):
    number: int = Field(description="Matches the [n] markers in the answer text.")
    source: str = Field(description="Document path relative to the corpus root.")
    title: str
    heading: str | None = None
    page: int | None = None
    text: str
    rerank_score: float = Field(description="Cross-encoder logit; above 0 means relevant.")
    cited: bool = Field(description="True if a sentence in the answer cites this source.")


class ClaimOut(BaseModel):
    sentence: str
    citations: list[int]
    verdict: str = Field(description="supported | partial | unsupported | unverified")
    kept: bool = Field(description="False means the sentence was dropped from the answer.")
    is_gap: bool = Field(description='A "The sources do not ..." sentence.')
    reason: str = ""
    blocked: str | None = Field(
        default=None, description="Set when the output guard removed the sentence, and why."
    )


class ConfidenceOut(BaseModel):
    score: float
    label: Literal["high", "medium", "low"]
    retrieval: float
    support: float
    coverage: float


class AskResponse(BaseModel):
    status: Literal["answered", "refused"]
    answer: str
    refusal_reason: str | None = None
    sources: list[SourceOut] = Field(description="Every chunk the model saw, best first.")
    claims: list[ClaimOut]
    confidence: ConfidenceOut | None = None
    model: str = ""
    escalated: bool = False
    llm_calls: int = 0
    retrieval_mode: str
    chunk_strategy: str
    latency_ms: int

    @classmethod
    def from_answer(cls, a: Answer, chunk_strategy: str, latency_ms: int) -> AskResponse:
        cited = {s.number for s in a.cited_sources}
        return cls(
            status=a.status,
            answer=a.text,
            refusal_reason=a.refusal_reason,
            sources=[
                SourceOut(
                    number=s.number,
                    source=s.chunk.source,
                    title=s.chunk.title,
                    heading=s.chunk.heading,
                    page=s.chunk.page,
                    text=s.chunk.text,
                    rerank_score=round(s.rerank_score, 3),
                    cited=s.number in cited,
                )
                for s in a.sources
            ],
            claims=[
                ClaimOut(
                    sentence=c.sentence,
                    citations=c.citations,
                    verdict=c.verdict,
                    kept=c.kept,
                    is_gap=c.is_gap,
                    reason=c.reason,
                    blocked=c.blocked,
                )
                for c in a.claims
            ],
            confidence=ConfidenceOut(**a.confidence.model_dump()) if a.confidence else None,
            model=a.model,
            escalated=a.escalated,
            llm_calls=a.llm_calls,
            retrieval_mode=a.retrieval_mode,
            chunk_strategy=chunk_strategy,
            latency_ms=latency_ms,
        )


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy: ChunkStrategy | None = Field(
        None, description="Chunker to rebuild (default: the configured one)."
    )


class IngestResponse(BaseModel):
    strategy: str
    documents: int
    chunks_indexed: int
    duplicates_dropped: list[dict]
    avg_words_per_chunk: float
    chunks_hash: str
    seconds: float


class DocumentOut(BaseModel):
    source: str
    title: str
    doc_type: str
    chunks: int


class DocumentsResponse(BaseModel):
    chunk_strategy: str
    total: int
    documents: list[DocumentOut]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    index_loaded: bool
    chunks: int
    llm_reachable: bool
    chunk_strategy: str
    models: dict[str, str]

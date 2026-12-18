"""Data structures for a grounded, cited answer."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from rag.ingestion.models import Chunk

Verdict = Literal["supported", "partial", "unsupported", "unverified"]
RefusalReason = Literal[
    "no_results",  # retrieval returned nothing
    "retrieval_weak",  # best chunk scored below min_rerank_score: don't even ask the LLM
    "model_declined",  # the LLM said the sources don't answer the question
    "generation_failed",  # empty or cut-off reply
    "verification_failed",  # the draft's claims didn't survive checking
]


class Source(BaseModel):
    """One chunk shown to the model, under the number it cites it by."""

    number: int  # 1-based, matches the [n] markers in the answer
    chunk: Chunk
    rerank_score: float

    @property
    def label(self) -> str:
        where = f" > {self.chunk.heading}" if self.chunk.heading else ""
        page = f" (p.{self.chunk.page})" if self.chunk.page else ""
        return f"{self.chunk.source}{where}{page}"


class Claim(BaseModel):
    """One sentence of the draft answer and what we found out about it."""

    index: int  # 1-based position in the draft
    sentence: str  # as shown to the user, citation markers included
    text: str  # the sentence with markers removed (what the verifier judges)
    citations: list[int] = Field(default_factory=list)  # valid source numbers
    invalid_citations: list[int] = Field(default_factory=list)  # numbers with no source
    is_gap: bool = False  # "The sources do not cover ..." - honest, needs no citation
    verdict: Verdict = "unverified"
    reason: str = ""
    blocked: str | None = None  # set by the output guard (Phase 6): why it must not be shown

    @property
    def kept(self) -> bool:
        if self.blocked:
            return False
        return self.is_gap or self.verdict in ("supported", "partial")


class Confidence(BaseModel):
    """A heuristic score in [0, 1] - NOT a calibrated probability (see the phase 3 doc)."""

    score: float
    label: Literal["high", "medium", "low"]
    retrieval: float  # sigmoid of the top rerank score
    support: float  # share of claims the verifier accepted (partial = half)
    coverage: float  # share of claims carrying at least one valid citation


class Answer(BaseModel):
    question: str
    status: Literal["answered", "refused"]
    text: str  # the answer shown to the user, or the refusal message
    refusal_reason: RefusalReason | None = None
    sources: list[Source] = Field(default_factory=list)  # everything the model saw
    claims: list[Claim] = Field(default_factory=list)
    confidence: Confidence | None = None
    draft: str = ""  # the model's raw reply, before any filtering
    model: str = ""
    escalated: bool = False
    cost_usd: float = 0.0
    llm_calls: int = 0
    error: str | None = None  # an LLM/network failure behind a generation_failed refusal
    retrieval_mode: str = ""  # hybrid | dense | sparse, as actually used for this answer

    @property
    def cited_sources(self) -> list[Source]:
        """Only the sources that a kept claim actually cites, in number order."""
        used = {n for c in self.claims if c.kept for n in c.citations}
        return [s for s in self.sources if s.number in used]

    @property
    def dropped_claims(self) -> list[Claim]:
        return [c for c in self.claims if not c.kept]

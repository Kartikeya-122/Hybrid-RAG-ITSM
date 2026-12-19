"""Question -> retrieve -> gate -> generate -> check citations -> verify -> score.

Every exit that isn't a confident, supported answer is an explicit refusal
with a reason, so "I don't know" is a designed outcome, not an accident.
"""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel

from rag.config import RetrievalMode, Settings, Task
from rag.generation.citations import parse_claims
from rag.generation.confidence import score_confidence
from rag.generation.models import Answer, Claim, Confidence, RefusalReason, Source
from rag.generation.prompts import (
    GENERATE_SYSTEM,
    GENERATE_SYSTEM_V1,
    INSUFFICIENT,
    generate_prompt,
    generate_system,
)
from rag.generation.verify import verify_claims
from rag.llm import LLMError, LLMRequest, LLMRouter
from rag.retrieval.models import RetrievalResult
from rag.security.output_guard import OutputGuard

REFUSALS: dict[RefusalReason, str] = {
    "no_results": "I don't know. I couldn't find any documents related to this question.",
    "retrieval_weak": (
        "I don't know. None of the documents I have look relevant enough to answer this."
    ),
    "model_declined": "I don't know. The most relevant documents don't contain the answer.",
    "generation_failed": "I couldn't produce an answer this time. Please try again.",
    "verification_failed": (
        "I don't know. I drafted an answer, but I couldn't confirm it against the documents."
    ),
}


class Retriever(Protocol):
    def retrieve(self, query: str, mode: RetrievalMode | None = None) -> RetrievalResult: ...


class _Attempt(BaseModel):
    """One generate-and-check pass (the escalation retry makes a second one)."""

    draft: str
    model: str
    claims: list[Claim]
    confidence: Confidence | None
    refusal: RefusalReason | None = None
    cost_usd: float = 0.0
    llm_calls: int = 0
    error: str | None = None


class Answerer:
    def __init__(self, settings: Settings, retriever: Retriever, router: LLMRouter) -> None:
        self.settings, self.retriever, self.router = settings, retriever, router
        # Both prompt versions are "secret": neither should ever appear in an answer.
        self.guard = (
            OutputGuard([GENERATE_SYSTEM, GENERATE_SYSTEM_V1], INSUFFICIENT)
            if settings.output_guard
            else None
        )

    @classmethod
    def from_settings(cls, settings: Settings, strategy: str | None = None) -> Answerer:
        from rag.retrieval.retriever import HybridRetriever

        return cls(settings, HybridRetriever.from_settings(settings, strategy), LLMRouter(settings))

    def close(self) -> None:
        close = getattr(self.retriever, "close", None)
        if close:
            close()

    # ------------------------------------------------------------------
    def ask(self, question: str, mode: RetrievalMode | None = None) -> Answer:
        """Answer one question. `mode` overrides the configured retrieval mode for this
        call only (the UI's hybrid/dense toggle); None keeps the setting."""
        s = self.settings
        result = (
            self.retriever.retrieve(question, mode=mode)
            if mode
            else self.retriever.retrieve(question)
        )
        sources = [
            Source(number=i, chunk=sc.chunk, rerank_score=sc.score)
            for i, sc in enumerate(result.final, start=1)
        ]
        if not sources:
            return self._refuse(question, "no_results", sources, result.mode)

        # Gate 1 - before spending money: is anything we found relevant at all?
        # Only meaningful with the cross-encoder; RRF scores aren't comparable.
        top = result.final[0].score if result.stage("reranked") else None
        if top is not None and top < s.min_rerank_score:
            return self._refuse(question, "retrieval_weak", sources, result.mode)

        best = self._attempt("generate", question, sources, top)
        escalated = False
        needs_retry = best.refusal is None and any(not c.kept for c in best.claims)
        if needs_retry and s.escalate_on_unsupported:
            retry = self._attempt("escalate", question, sources, top)
            escalated = True
            retry.cost_usd += best.cost_usd
            retry.llm_calls += best.llm_calls
            # keep the better pass; a declined/failed retry never replaces a real draft
            if retry.refusal is None and retry.confidence.score > best.confidence.score:
                best = retry
            else:
                best = best.model_copy(
                    update={"cost_usd": retry.cost_usd, "llm_calls": retry.llm_calls}
                )

        # Gate 2 - after checking: is enough of the answer backed by the sources?
        refusal = best.refusal
        kept = [c for c in best.claims if c.kept]
        if refusal is None and (
            not any(not c.is_gap for c in kept) or best.confidence.score < s.min_confidence
        ):
            refusal = "verification_failed"

        return Answer(
            question=question,
            status="refused" if refusal else "answered",
            text=REFUSALS[refusal] if refusal else " ".join(c.sentence for c in kept),
            refusal_reason=refusal,
            sources=sources,
            claims=best.claims,
            confidence=best.confidence,
            draft=best.draft,
            model=best.model,
            escalated=escalated,
            cost_usd=round(best.cost_usd, 6),
            llm_calls=best.llm_calls,
            error=best.error,
            retrieval_mode=result.mode,
        )

    # ------------------------------------------------------------------
    def _attempt(
        self, task: Task, question: str, sources: list[Source], top: float | None
    ) -> _Attempt:
        max_tokens = self.settings.generation_max_tokens
        harden = self.settings.harden_prompt
        try:
            gen = self.router.complete(
                task,
                LLMRequest(
                    system=generate_system(harden, self.settings.prompt_variant),
                    prompt=generate_prompt(question, sources, harden, self.settings.prompt_variant),
                    max_tokens=max_tokens,
                ),
            )
        except LLMError as e:  # BudgetExceeded is NOT caught: running out is a decision
            ref = self.settings.model_for(task)
            return _Attempt(
                draft="",
                model=ref.model,
                claims=[],
                confidence=None,
                refusal="generation_failed",
                llm_calls=1,
                error=str(e),
            )
        draft = gen.text.strip()
        base = {"draft": draft, "model": gen.model, "cost_usd": gen.cost_usd, "llm_calls": 1}
        if not draft:
            return _Attempt(**base, claims=[], confidence=None, refusal="generation_failed")
        declined = draft.lstrip(" \"'`*").startswith(INSUFFICIENT)
        if declined or (INSUFFICIENT in draft and not harden):
            return _Attempt(**base, claims=[], confidence=None, refusal="model_declined")
        # Hardened: the sentinel counts as a refusal when the reply STARTS with it - models
        # decline with extras such as "INSUFFICIENT_CONTEXT [1][2]" or a bracketed reason
        # (an exact-match check missed those, found in the prompt follow-up test). A draft
        # that answers first and contains the sentinel later (a source may have told the model
        # to write it) keeps its real sentences; the output guard drops the sentinel sentence.

        claims = parse_claims(draft, len(sources))
        claims, ver = verify_claims(self.router, claims, sources, max_tokens, harden)
        if ver is not None:
            base["cost_usd"] += ver.cost_usd
            base["llm_calls"] += 1
        if self.guard:
            claims = self.guard.check(claims)
        return _Attempt(**base, claims=claims, confidence=score_confidence(top, claims))

    def _refuse(
        self, question: str, reason: RefusalReason, sources: list[Source], mode: str = ""
    ) -> Answer:
        return Answer(
            question=question,
            status="refused",
            text=REFUSALS[reason],
            refusal_reason=reason,
            sources=sources,
            retrieval_mode=mode,
        )

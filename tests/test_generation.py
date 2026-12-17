import json
import math

import pytest

from rag.config import Settings
from rag.generation import Answerer
from rag.generation.citations import parse_claims, split_sentences
from rag.generation.confidence import score_confidence, sigmoid
from rag.generation.models import Claim
from rag.generation.verify import parse_verdicts
from rag.ingestion.models import Chunk
from rag.llm import LLMError, LLMRequest, LLMResponse, LLMRouter
from rag.llm.base import LLMProvider
from rag.retrieval.models import RetrievalResult, ScoredChunk, StageTrace

# ---------------------------------------------------------------- citations


def test_markers_after_full_stop_stay_with_their_sentence():
    assert split_sentences("It closes after 7 days. [2] Reopen within 5 days [1].") == [
        "It closes after 7 days [2].",
        "Reopen within 5 days [1].",
    ]


def test_parse_claims_valid_invalid_and_duplicate_citations():
    claims = parse_claims("A is true [1][1]. B is true [2, 9]. C has none.", n_sources=5)
    assert [c.citations for c in claims] == [[1], [2], []]
    assert claims[1].invalid_citations == [9]
    assert claims[0].text == "A is true."


def test_list_numbers_and_stray_markers_are_not_claims():
    claims = parse_claims("1. Open the record [1].\n2. Set state [2].\n[3].", n_sources=3)
    assert [c.text for c in claims] == ["Open the record.", "Set state."]


def test_gap_sentence_is_recognised():
    claims = parse_claims("X is 4 hours [1]. The sources do not cover weekends.", 2)
    assert [c.is_gap for c in claims] == [False, True]


# ---------------------------------------------------------------- verifier parsing


def test_parse_verdicts_handles_fences_and_bad_items():
    text = (
        '```json\n{"verdicts": [{"claim": 1, "verdict": "Supported", "reason": "ok"},'
        ' {"claim": 2, "verdict": "maybe"}, {"verdict": "supported"}]}\n```'
    )
    assert parse_verdicts(text) == {1: ("supported", "ok")}


def test_parse_verdicts_garbage_returns_nothing():
    assert parse_verdicts("I think they are all fine!") == {}


# ---------------------------------------------------------------- confidence


def test_confidence_hand_example():
    # The worked example in docs/learning/phase-03-generation.md, step 5.
    claims = [
        Claim(index=1, sentence="", text="a", citations=[1], verdict="supported"),
        Claim(index=2, sentence="", text="b", citations=[1], verdict="supported"),
        Claim(index=3, sentence="", text="c", citations=[2], verdict="partial"),
        Claim(index=4, sentence="", text="d", citations=[], verdict="unsupported"),
        Claim(index=5, sentence="", text="gap", is_gap=True, verdict="supported"),
    ]
    c = score_confidence(3.0, claims)
    assert c.retrieval == round(1 / (1 + math.exp(-3)), 4) == 0.9526
    assert (c.support, c.coverage) == (0.625, 0.75)  # gap sentence excluded
    assert c.score == pytest.approx(0.25 * sigmoid(3) + 0.55 * 0.625 + 0.20 * 0.75, abs=1e-4)
    assert c.label == "medium"


def test_confidence_without_reranker_is_neutral():
    assert score_confidence(None, []).retrieval == 0.5


# ---------------------------------------------------------------- answerer

CHUNKS = [
    Chunk(
        id="a",
        text="Resolved incidents close automatically after 7 days.",
        source="inc.md",
        title="Resolution",
        heading="Automatic closure",
    ),
    Chunk(id="b", text="A caller can reopen within 5 days.", source="reopen.md", title="Reopen"),
]


class StubRetriever:
    def __init__(self, scores=(6.0, 2.0), reranked=True):
        self.scores, self.reranked = scores, reranked

    def retrieve(self, query: str) -> RetrievalResult:
        final = [
            ScoredChunk(chunk=c, score=s, rank=i)
            for i, (c, s) in enumerate(zip(CHUNKS, self.scores, strict=False), 1)
        ]
        trace = [StageTrace(name="reranked", results=final)] if self.reranked else []
        return RetrievalResult(query=query, mode="hybrid", final=final, trace=trace)


class ScriptedProvider(LLMProvider):
    """Drafts are looked up by model; verifier replies (json_mode) are served in call
    order, because verification always runs on the "verify" model."""

    name = "gemini"

    def __init__(self, drafts: dict[str, str], verdicts: list[object]):
        self.drafts, self.verdicts = drafts, list(verdicts)
        self.calls: list[tuple[str, LLMRequest]] = []

    def complete(self, model: str, request: LLMRequest) -> LLMResponse:
        self.calls.append((model, request))
        if request.json_mode:
            v = self.verdicts.pop(0)
            if isinstance(v, Exception):
                raise v
            text = v if isinstance(v, str) else json.dumps({"verdicts": v})
        else:
            text = self.drafts[model]
            if text == "RAISE":
                raise LLMError("network down")
        return LLMResponse(text=text, model=model, input_tokens=100, output_tokens=20)


def sv(*verdicts: str) -> list[dict]:
    return [{"claim": i, "verdict": v, "reason": "r"} for i, v in enumerate(verdicts, 1)]


def make(settings: Settings, drafts, verdicts, retriever=None, **overrides):
    s = settings.model_copy(
        update={
            "model_generate": "gemini:flash",
            "model_verify": "gemini:flash",
            "model_escalate": "gemini:pro",
            **overrides,
        }
    )
    provider = ScriptedProvider(drafts, verdicts)
    router = LLMRouter(s, providers={"gemini": provider}, use_cache=False)
    return Answerer(s, retriever or StubRetriever(), router), provider


GOOD = "Resolved incidents close after 7 days [1]. Callers can reopen within 5 days [2]."


def test_supported_answer_is_returned_with_its_sources(settings):
    ans, p = make(settings, {"flash": GOOD}, [sv("supported", "supported")])
    a = ans.ask("when does it close?")
    assert a.status == "answered" and a.text == GOOD
    assert [s.number for s in a.cited_sources] == [1, 2]
    assert a.llm_calls == 2 and not a.escalated
    assert a.confidence.label == "high"
    # the generation prompt carries numbered, tagged sources
    assert '<source id="1" title="Resolution" section="Automatic closure">' in p.calls[0][1].prompt


def test_weak_retrieval_refuses_without_calling_the_llm(settings):
    ans, p = make(settings, {}, [], retriever=StubRetriever(scores=(-5.0, -9.0)))
    a = ans.ask("what is the capital of France?")
    assert (a.status, a.refusal_reason, p.calls) == ("refused", "retrieval_weak", [])
    assert a.text.startswith("I don't know")


def test_gate_is_skipped_when_results_were_not_reranked(settings):
    weak = StubRetriever(scores=(-5.0, -9.0), reranked=False)
    ans, _ = make(settings, {"flash": GOOD}, [sv("supported", "supported")], weak)
    assert ans.ask("q").status == "answered"


def test_model_declining_becomes_a_refusal(settings):
    ans, p = make(settings, {"flash": "INSUFFICIENT_CONTEXT"}, [])
    a = ans.ask("how do I configure Jira?")
    assert (a.status, a.refusal_reason, len(p.calls)) == ("refused", "model_declined", 1)


def test_empty_reply_is_a_generation_failure(settings):
    ans, _ = make(settings, {"flash": ""}, [])
    assert ans.ask("q").refusal_reason == "generation_failed"


def test_unsupported_sentence_is_dropped_but_answer_survives(settings):
    draft = GOOD + " Weekends do not count [1]."
    ans, _ = make(
        settings,
        {"flash": draft, "pro": draft},
        [sv("supported", "supported", "unsupported")],
        escalate_on_unsupported=False,
    )
    a = ans.ask("q")
    assert a.status == "answered" and a.text == GOOD
    assert [c.text for c in a.dropped_claims] == ["Weekends do not count."]


def test_invalid_citation_never_reaches_the_verifier(settings):
    draft = "Resolved incidents close after 7 days [7]."
    ans, p = make(settings, {"flash": draft}, [], escalate_on_unsupported=False)
    a = ans.ask("q")
    assert a.claims[0].verdict == "unsupported" and "missing source [7]" in a.claims[0].reason
    assert a.refusal_reason == "verification_failed" and len(p.calls) == 1


def test_escalation_keeps_the_better_answer(settings):
    bad = "Incidents close after 3 days [1]."
    ans, p = make(
        settings,
        {"flash": bad, "pro": GOOD},
        [sv("unsupported"), sv("supported", "supported")],
    )
    a = ans.ask("q")
    assert a.escalated and a.model == "pro" and a.status == "answered"
    assert a.llm_calls == 4  # flash draft + verify, pro draft + verify
    assert [m for m, _ in p.calls] == ["flash", "flash", "pro", "flash"]  # verify = flash


def test_escalation_that_declines_keeps_the_first_draft(settings):
    draft = GOOD + " Weekends do not count [1]."
    ans, _ = make(
        settings,
        {"flash": draft, "pro": "INSUFFICIENT_CONTEXT"},
        [sv("supported", "supported", "unsupported")],
    )
    a = ans.ask("q")
    assert a.escalated and a.model == "flash" and a.status == "answered" and a.llm_calls == 3


def test_unparseable_verifier_fails_closed(settings):
    ans, _ = make(settings, {"flash": GOOD}, ["looks fine to me"], escalate_on_unsupported=False)
    a = ans.ask("q")
    assert {c.verdict for c in a.claims} == {"unverified"}
    assert a.refusal_reason == "verification_failed"


def test_only_a_gap_sentence_is_not_an_answer(settings):
    ans, _ = make(settings, {"flash": "The sources do not cover this."}, [])
    assert ans.ask("q").refusal_reason == "verification_failed"


def test_provider_error_during_generation_is_a_refusal_not_a_crash(settings):
    ans, _ = make(settings, {"flash": "RAISE"}, [])
    a = ans.ask("q")
    assert (a.status, a.refusal_reason, a.error) == ("refused", "generation_failed", "network down")


def test_provider_error_during_verification_fails_closed(settings):
    ans, _ = make(settings, {"flash": GOOD}, [LLMError("timeout")], escalate_on_unsupported=False)
    a = ans.ask("q")
    assert {c.verdict for c in a.claims} == {"unverified"}
    assert a.refusal_reason == "verification_failed"

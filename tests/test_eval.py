import json
from pathlib import Path

import pytest

from rag.eval.answer_eval import ItemResult, outcome_for, summarise_answers
from rag.eval.golden import GoldenItem, corpus_texts, load_golden, normalise, validate
from rag.eval.judge import JUDGE_SYSTEM, parse_judgement
from rag.eval.retrieval_eval import ItemRetrieval, evidence_ranks, summarise
from rag.eval.run_answers import evaluate_item
from rag.eval.verifier_check import mutate_numbers
from rag.generation import Answerer
from rag.ingestion.models import Chunk
from rag.llm import LLMRequest, LLMResponse, LLMRouter
from rag.llm.base import LLMProvider
from rag.retrieval.models import RetrievalResult, ScoredChunk, StageTrace

# ---------------------------------------------------------------- golden set


def test_the_real_golden_set_is_valid_against_the_real_corpus():
    items = load_golden(Path("data/eval/golden.jsonl"))
    assert validate(items, corpus_texts(Path("data/corpus"))) == []
    assert len(items) >= 50
    assert {i.type for i in items} == {"lookup", "multi_hop", "no_answer", "ambiguous"}


def test_normalise_ignores_case_backticks_whitespace_and_html_spacing():
    assert normalise("Code 49 with  sub-code `52e`\nmeans") == "code 49 with sub-code 52e means"
    assert normalise("in cmn_rota , with") == "in cmn_rota, with"


def item(**kw) -> GoldenItem:
    base = dict(
        id="X1",
        type="lookup",
        expected="answer",
        question="q",
        sources=["a.md"],
        evidence=["closes after 3 days"],
    )
    return GoldenItem(**{**base, **kw})


def test_validate_reports_each_kind_of_problem():
    docs = {"a.md": "A job closes after 3 days."}
    bad = [
        item(id="E1", evidence=["closes after 5 days"]),  # quote not in the source
        item(id="E2", sources=["missing.md"]),  # unknown document
        item(id="E3", type="no_answer", expected="refuse"),  # no-answer with evidence
        item(id="E4", evidence=[" ".join(["word"] * 31)]),  # too long for fixed chunks
        item(id="E1"),  # duplicate id
    ]
    problems = validate(bad, docs)
    for needle in (
        "E1: evidence not found",
        "unknown source",
        "E3: no-answer",
        "longer than 30",
        "duplicate id E1",
    ):
        assert any(needle in p for p in problems), needle


def test_alternative_evidence_validates_each_alternative():
    docs = {"a.md": "A job closes after 3 days. It is then read-only."}
    ok = item(evidence=[["closes after 3 days", "then read-only"]])
    bad = item(evidence=[["closes after 3 days", "never closes"]])
    assert validate([ok], docs) == []
    assert any("never closes" in p for p in validate([bad], docs))


# ---------------------------------------------------------------- retrieval metrics


def ch(source: str, text: str) -> Chunk:
    return Chunk(id=text[:8], text=text, source=source, title="t")


def test_evidence_ranks_need_the_right_source_and_accept_alternatives():
    it = item(sources=["a.md", "b.md"], evidence=["closes after 3 days", ["eCAB", "emergency CAB"]])
    ranked = [
        ch("z.md", "it closes after 3 days"),  # right words, wrong document: not relevant
        ch("b.md", "The Emergency CAB approves"),
        ch("a.md", "A job closes after 3 days."),
    ]
    assert evidence_ranks(it, ranked) == [3, 2]


def test_retrieval_metrics_hand_example():
    a = ItemRetrieval(id="a", type="multi_hop", ranks=[1, None])
    b = ItemRetrieval(id="b", type="multi_hop", ranks=[3, 7])
    assert (a.recall_at(5), a.hit_at(5), a.complete_at(5), a.reciprocal_rank()) == (
        0.5,
        True,
        False,
        1.0,
    )
    assert (b.recall_at(5), b.complete_at(10), b.reciprocal_rank()) == (
        0.5,
        True,
        pytest.approx(1 / 3),
    )
    s = summarise([a, b])
    assert s.recall[5] == 0.5 and s.recall[10] == 0.75  # (0.5 + 1.0) / 2
    assert s.complete[10] == 0.5 and s.mrr10 == round((1 + 1 / 3) / 2, 4)


# ---------------------------------------------------------------- answer metrics


@pytest.mark.parametrize(
    ("expected", "refused", "outcome"),
    [
        ("answer", False, "answered"),
        ("answer", True, "false_refusal"),
        ("refuse", True, "correct_refusal"),
        ("refuse", False, "answered_unanswerable"),
        ("clarify_or_answer", True, "acceptable_refusal"),
        ("clarify_or_answer", False, "answered"),
    ],
)
def test_outcome_table(expected, refused, outcome):
    assert outcome_for(expected, refused) == outcome


def row(**kw) -> ItemResult:
    base = dict(id="x", type="lookup", expected="answer", question="q", outcome="answered")
    return ItemResult(**{**base, **kw})


def test_summarise_answers_hand_example():
    rows = [
        row(
            correctness="correct",
            faithfulness=1.0,
            cited_docs=["a", "b"],
            relevant_cited=1,
            confidence_label="high",
        ),
        row(
            correctness="partial",
            faithfulness=0.5,
            cited_docs=["a"],
            relevant_cited=1,
            confidence_label="high",
        ),
        row(outcome="false_refusal", refusal_reason="model_declined"),
        row(
            expected="refuse",
            type="no_answer",
            outcome="correct_refusal",
            refusal_reason="retrieval_weak",
        ),
        row(expected="refuse", type="no_answer", outcome="answered_unanswerable"),
        row(expected="clarify_or_answer", type="ambiguous", outcome="acceptable_refusal"),
        row(expected="clarify_or_answer", type="ambiguous", correctness="incorrect"),
    ]
    s = summarise_answers(rows)
    assert s["answerable"]["correctness"] == 0.5  # (1 + 0.5 + 0) / 3
    assert s["answerable"]["false_refusals"] == 1
    assert s["no_answer"] == {"n": 2, "correct_refusals": 1}
    assert s["ambiguous"]["acceptable"] == 0.5  # refusal 1.0, wrong answer 0.0
    assert s["citations"]["precision"] == 0.75  # (1/2 + 1/1) / 2
    assert s["calibration"]["high"] == {"n": 2, "mean_correctness": 0.75}
    assert s["refusal_reasons"] == {"model_declined": 1, "retrieval_weak": 1}


def test_parse_judgement_fails_closed():
    j = parse_judgement('{"correctness": "Correct", "sentences": [{"n": 1, "supported": true}]}', 2)
    assert j.correctness == "correct" and j.supported == [True, False]  # sentence 2 skipped
    assert j.faithfulness == 0.5
    assert parse_judgement("great answer!", 1).correctness == "unjudged"
    assert parse_judgement('{"correctness": "mostly"}', 1).correctness == "unjudged"


def test_mutate_numbers_changes_every_number():
    assert mutate_numbers("Review is 0 and Closed is 3.") == "Review is 1 and Closed is 6."
    assert mutate_numbers("Within 30 minutes, 1 time.") == "Within 60 minutes, 2 time."


# ---------------------------------------------------------------- end to end with fakes


class Stub:
    def retrieve(self, query):
        c = Chunk(id="a", text="Resolved incidents close after 3 days.", source="inc.md", title="T")
        final = [ScoredChunk(chunk=c, score=5.0, rank=1)]
        return RetrievalResult(
            query=query,
            mode="hybrid",
            final=final,
            trace=[StageTrace(name="reranked", results=final)],
        )


class ByRole(LLMProvider):
    """Answers by role, recognised from the system prompt."""

    name = "gemini"

    def complete(self, model: str, request: LLMRequest) -> LLMResponse:
        if request.system == JUDGE_SYSTEM:
            text = json.dumps(
                {
                    "correctness": "correct",
                    "reason": "ok",
                    "sentences": [{"n": 1, "supported": True}],
                }
            )
        elif request.json_mode:
            text = json.dumps({"verdicts": [{"claim": 1, "verdict": "supported"}]})
        else:
            text = "Resolved incidents close after 3 days [1]."
        return LLMResponse(text=text, model=model)


def test_evaluate_item_end_to_end_with_fakes(settings):
    router = LLMRouter(
        settings,
        providers=dict.fromkeys(["ollama", "gemini", "anthropic"], ByRole()),
        use_cache=False,
    )
    answerer = Answerer(settings, Stub(), router)
    golden = item(sources=["inc.md"], evidence=["close after 3 days"])
    r = evaluate_item(answerer, router, golden)
    assert (r.outcome, r.correctness, r.faithfulness) == ("answered", "correct", 1.0)
    assert r.cited_docs == ["inc.md"] and r.relevant_cited == 1
    assert r.llm_calls == 3  # generate, verify, judge


# ---------------------------------------------------------------- judge agreement


def test_judge_labels_file_is_well_formed():
    from rag.eval.judge_check import load_labels

    rows = load_labels()
    assert len(rows) >= 10
    for r in rows:
        assert len(r.label_supported) == len(r.sentences) > 0
        assert set(r.label_correctness) <= {"correct", "partial", "incorrect"}


def test_agreement_counts_lenient_and_harsh_errors():
    from rag.eval.judge_check import LabelledAnswer, agreement

    def row(i, corr, sup):
        return LabelledAnswer(
            id=i,
            question="q",
            reference="r",
            sentences=["s"] * len(sup),
            passages=[(1, "p")],
            label_correctness=corr,
            label_supported=sup,
        )

    rows = [row("a", ["correct"], [True, False]), row("b", ["partial", "incorrect"], [True])]
    judged = [("correct", [True, True]), ("correct", [False])]
    r = agreement(rows, judged)
    assert r["correctness_agreement"] == 0.5  # b: "correct" not in partial/incorrect
    assert (r["lenient"], r["harsh"], r["sentence_agreement"]) == (1, 1, round(1 / 3, 4))
    assert r["unsupported_caught"] == 0 and r["unsupported_in_labels"] == 1
    assert [d["id"] for d in r["disagreements"]] == ["a", "b"]


def test_split_judge_keeps_correctness_and_faithfulness_apart(settings):
    from rag.eval.judge import CORRECTNESS_SYSTEM, FAITHFULNESS_SYSTEM, judge_texts

    seen = {}

    class Split(LLMProvider):
        name = "fake"

        def complete(self, model: str, request: LLMRequest) -> LLMResponse:
            seen[request.system] = request.prompt
            if request.system == CORRECTNESS_SYSTEM:
                text = json.dumps({"reason": "ok", "correctness": "correct"})
            else:
                text = json.dumps({"sentences": [{"n": 1, "supported": True}]})
            return LLMResponse(text=text, model=model)

    fakes = dict.fromkeys(["ollama", "gemini", "anthropic"], Split())
    router = LLMRouter(settings, providers=fakes, use_cache=False)
    j, _ = judge_texts(
        router, "Q?", "REF-FACT", ["Answer [1]."], [(1, "PASSAGE-TEXT")], design="split"
    )
    assert (j.correctness, j.supported) == ("correct", [True])
    # the correctness call never sees passages; the faithfulness call never sees the reference
    assert "PASSAGE-TEXT" not in seen[CORRECTNESS_SYSTEM]
    assert "REF-FACT" not in seen[FAITHFULNESS_SYSTEM]

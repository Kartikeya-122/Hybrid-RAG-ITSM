"""LLM-as-judge: grade an answer's correctness against the reference, and each
sentence's faithfulness to the passages it cites. One call per answered question.

The judge runs on the `judge` task model. It is a different prompt and role
from the Phase 3 verifier, but (for now) the same model family. See the phase
4 doc for why that limits how much the faithfulness number can be trusted.
"""

from __future__ import annotations

import json
import re

from pydantic import BaseModel, Field

from rag.eval.golden import GoldenItem
from rag.generation.models import Answer
from rag.llm import LLMError, LLMRequest, LLMRouter

JUDGE_SYSTEM = """You grade answers from an IT help-desk assistant. Be strict and literal.

You get: the question, a REFERENCE answer written by a human, the assistant's ANSWER split
into numbered sentences, and the source PASSAGES the answer cited.

1. correctness - compare the ANSWER with the REFERENCE:
   - "correct": contains the key facts of the reference and nothing that contradicts it.
   - "partial": some key facts are missing, or a minor detail is wrong, but the main point
     is right.
   - "incorrect": the main point is wrong, contradicts the reference, or the question is
     not answered.
   If the reference says several interpretations are acceptable, an answer that correctly
   covers at least one of them is "correct". Extra true detail is fine.
2. faithfulness - for EACH numbered sentence, is it supported by the PASSAGES alone
   (not by the reference, not by your own knowledge)? A sentence saying the sources do not
   cover something is supported only if the passages really do not cover it.

Reply with JSON only:
{"correctness": "correct|partial|incorrect", "reason": "one sentence",
 "sentences": [{"n": 1, "supported": true}]}"""

_CORRECTNESS = {"correct", "partial", "incorrect"}


class Judgement(BaseModel):
    correctness: str = "unjudged"  # correct | partial | incorrect | unjudged
    reason: str = ""
    supported: list[bool] = Field(default_factory=list)  # one per kept sentence

    @property
    def faithfulness(self) -> float | None:
        return sum(self.supported) / len(self.supported) if self.supported else None


def build_judge_prompt(
    question: str, reference: str, sentences: list[str], passages: list[tuple[int, str]]
) -> str:
    """The judge's input, from plain text (also used by the judge-agreement check).

    `passages` keep their original source numbers so citation markers like [3] in
    the sentences still point at the right passage.
    """
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1))
    shown = "\n\n".join(f'<passage source="{i}">\n{p}\n</passage>' for i, p in passages)
    return (
        f"QUESTION: {question}\n\nREFERENCE: {reference}\n\n"
        f"ANSWER SENTENCES:\n{numbered}\n\nPASSAGES:\n{shown or '(none)'}"
    )


def judge_prompt(item: GoldenItem, answer: Answer) -> str:
    return build_judge_prompt(
        item.question,
        item.reference_answer,
        [c.sentence for c in answer.claims if c.kept],
        [(s.number, s.chunk.text) for s in answer.cited_sources],
    )


def parse_judgement(text: str, n_sentences: int) -> Judgement:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return Judgement(reason="unparseable judge reply")
    if not isinstance(data, dict):
        return Judgement(reason="unparseable judge reply")
    corr = str(data.get("correctness", "")).lower()
    by_n: dict[int, bool] = {}
    for s in data.get("sentences", []) if isinstance(data.get("sentences"), list) else []:
        try:
            by_n[int(s["n"])] = bool(s["supported"])
        except (KeyError, TypeError, ValueError):
            continue
    # a sentence the judge skipped counts as NOT supported (fail closed, as in Phase 3)
    supported = [by_n.get(i, False) for i in range(1, n_sentences + 1)]
    return Judgement(
        correctness=corr if corr in _CORRECTNESS else "unjudged",
        reason=str(data.get("reason", "")),
        supported=supported,
    )


# --- split design: two calls, so neither grade can leak into the other ------------------
# Measured problem with the combined prompt on a small local judge: it lowered
# *correctness* whenever it doubted a sentence's *support* (its stated reasons were
# "sentence 2"), and graded exact matches like "514" as partial. Here the correctness
# call never sees the passages, and the faithfulness call never sees the reference.

CORRECTNESS_SYSTEM = """You compare an assistant's ANSWER with a REFERENCE answer written by a
human. Grade only whether the ANSWER gets the reference's key facts right.
- "correct": every key fact of the reference is in the answer, and nothing contradicts it.
  Extra details that the reference does not mention are fine: ignore them.
- "partial": the main point is right, but a key fact of the reference is missing or a
  detail contradicts it.
- "incorrect": the main point is wrong or missing.
If the reference lists several acceptable answers, matching any one of them is "correct".
Reply with JSON only:
{"reason": "name any missing or contradicted key fact",
 "correctness": "correct|partial|incorrect"}"""

FAITHFULNESS_SYSTEM = """You check sentences against source PASSAGES. For EACH numbered sentence
decide whether the PASSAGES state it. Use only the PASSAGES, not your own knowledge.
- supported: the passages state it (rewording is fine).
- not supported: the passages do not state it, or say something different
  (for example the fact belongs to a different error code, priority or step).
A sentence saying the sources do not cover something is supported only if the passages
really do not cover it.
Reply with JSON only: {"sentences": [{"n": 1, "supported": true}]}"""


def judge_texts(
    router: LLMRouter,
    question: str,
    reference: str,
    sentences: list[str],
    passages: list[tuple[int, str]],
    design: str = "combined",
) -> tuple[Judgement, float]:
    """Judge one answer from plain text. Failures give 'unjudged' / unsupported (fail closed)."""
    n = len(sentences)

    def call(system: str, prompt: str) -> tuple[str, float]:
        resp = router.complete(
            "judge", LLMRequest(system=system, prompt=prompt, max_tokens=2048, json_mode=True)
        )
        return resp.text, resp.cost_usd

    try:
        if design == "combined":
            text, cost = call(
                JUDGE_SYSTEM, build_judge_prompt(question, reference, sentences, passages)
            )
            return parse_judgement(text, n), cost
        answer_text = " ".join(sentences)
        c_text, c_cost = call(
            CORRECTNESS_SYSTEM,
            f"QUESTION: {question}\n\nREFERENCE: {reference}\n\nANSWER: {answer_text}",
        )
        numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1))
        shown = "\n\n".join(f'<passage source="{i}">\n{p}\n</passage>' for i, p in passages)
        f_text, f_cost = call(
            FAITHFULNESS_SYSTEM, f"SENTENCES:\n{numbered}\n\nPASSAGES:\n{shown or '(none)'}"
        )
    except LLMError as e:
        return Judgement(reason=f"judge call failed: {e}"[:200]), 0.0
    corr = parse_judgement(c_text, n)
    faith = parse_judgement(f_text, n)
    return (
        Judgement(correctness=corr.correctness, reason=corr.reason, supported=faith.supported),
        c_cost + f_cost,
    )


def judge_answer(
    router: LLMRouter, item: GoldenItem, answer: Answer, design: str = "combined"
) -> tuple[Judgement, float]:
    """Returns the judgement and its cost. Network failures give an 'unjudged' result."""
    return judge_texts(
        router,
        item.question,
        item.reference_answer,
        [c.sentence for c in answer.claims if c.kept],
        [(s.number, s.chunk.text) for s in answer.cited_sources],
        design,
    )

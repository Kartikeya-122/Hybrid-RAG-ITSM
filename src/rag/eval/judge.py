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
   cover something counts as supported.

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


def judge_prompt(item: GoldenItem, answer: Answer) -> str:
    kept = [c for c in answer.claims if c.kept]
    sentences = "\n".join(f"{i}. {c.sentence}" for i, c in enumerate(kept, 1))
    passages = "\n\n".join(
        f'<passage source="{s.number}">\n{s.chunk.text}\n</passage>' for s in answer.cited_sources
    )
    return (
        f"QUESTION: {item.question}\n\nREFERENCE: {item.reference_answer}\n\n"
        f"ANSWER SENTENCES:\n{sentences}\n\nPASSAGES:\n{passages or '(none)'}"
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


def judge_answer(router: LLMRouter, item: GoldenItem, answer: Answer) -> tuple[Judgement, float]:
    """Returns the judgement and its cost. Network failures give an 'unjudged' result."""
    n = sum(1 for c in answer.claims if c.kept)
    try:
        resp = router.complete(
            "judge",
            LLMRequest(
                system=JUDGE_SYSTEM,
                prompt=judge_prompt(item, answer),
                max_tokens=2048,
                json_mode=True,
            ),
        )
    except LLMError as e:
        return Judgement(reason=f"judge call failed: {e}"[:200]), 0.0
    return parse_judgement(resp.text, n), resp.cost_usd

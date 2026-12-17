"""How much should we trust the LLM judge? Score it against hand-labelled answers.

An LLM judge is a measuring instrument, and an instrument must be calibrated
before its readings mean anything. `data/eval/judge_labels.jsonl` freezes a
sample of real answers (sentences + the passages they cited) together with
human grades. Because the answers are frozen, this check re-runs only the
judge: change the judge model or prompt, re-run, and compare.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from rag.config import Settings
from rag.eval.judge import JUDGE_SYSTEM, build_judge_prompt, parse_judgement
from rag.llm import LLMError, LLMRequest, LLMRouter

LABELS_PATH = Path("data/eval/judge_labels.jsonl")


class LabelledAnswer(BaseModel):
    id: str
    question: str
    reference: str
    sentences: list[str]
    passages: list[tuple[int, str]]
    label_correctness: list[str]  # grades a careful human accepts (borderline items allow two)
    label_supported: list[bool]  # one per sentence
    note: str = ""
    answer_model: str = ""


def load_labels(path: Path = LABELS_PATH) -> list[LabelledAnswer]:
    lines = path.read_text("utf-8").splitlines()
    return [LabelledAnswer.model_validate_json(line) for line in lines if line.strip()]


def agreement(rows: list[LabelledAnswer], judged: list[tuple[str, list[bool]]]) -> dict:
    """Compare judge output with labels. `judged` is (correctness, supported) per row."""
    corr_agree = 0
    tp = tn = lenient = harsh = 0  # per sentence; positive = "supported"
    disagreements = []
    for row, (corr, supported) in zip(rows, judged, strict=True):
        corr_ok = corr in row.label_correctness
        corr_agree += corr_ok
        for want, got in zip(row.label_supported, supported, strict=True):
            if want and got:
                tp += 1
            elif not want and not got:
                tn += 1
            elif got and not want:
                lenient += 1  # judge passed a sentence the passages do not support
            else:
                harsh += 1  # judge failed a sentence the passages do support
        if not corr_ok or supported != row.label_supported:
            disagreements.append(
                {
                    "id": row.id,
                    "judge": corr,
                    "human": row.label_correctness,
                    "judge_supported": supported,
                    "human_supported": row.label_supported,
                }
            )
    n_sent = tp + tn + lenient + harsh
    return {
        "n_answers": len(rows),
        "correctness_agreement": round(corr_agree / len(rows), 4) if rows else None,
        "n_sentences": n_sent,
        "sentence_agreement": round((tp + tn) / n_sent, 4) if n_sent else None,
        "lenient": lenient,
        "harsh": harsh,
        "unsupported_in_labels": tn + lenient,
        "unsupported_caught": tn,
        "disagreements": disagreements,
    }


def run_judge_check(settings: Settings, router: LLMRouter | None = None) -> dict:
    rows = load_labels()
    router = router or LLMRouter(settings)
    judged = []
    for row in rows:
        prompt = build_judge_prompt(row.question, row.reference, row.sentences, row.passages)
        try:
            resp = router.complete(
                "judge",
                LLMRequest(system=JUDGE_SYSTEM, prompt=prompt, max_tokens=2048, json_mode=True),
            )
            j = parse_judgement(resp.text, len(row.sentences))
        except LLMError:
            j = parse_judgement("", len(row.sentences))  # fail closed: unjudged, unsupported
        judged.append((j.correctness, j.supported))
    return {
        "run_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "judge_model": str(settings.model_for("judge")),
        **agreement(rows, judged),
    }


def judge_check_markdown(r: dict) -> str:
    lines = [
        "# Judge agreement with human labels",
        "",
        f"Run {r['run_at']}, judge `{r['judge_model']}`, labels `{LABELS_PATH.as_posix()}`. "
        "Re-run with `uv run python -m rag.eval judge-check`.",
        "",
        "| measure | value |",
        "|---|---|",
        f"| correctness grade matches human | {r['correctness_agreement']:.0%} "
        f"of {r['n_answers']} answers |",
        f"| sentence support matches human | {r['sentence_agreement']:.0%} "
        f"of {r['n_sentences']} sentences |",
        f"| lenient errors (passed an unsupported sentence) | {r['lenient']} |",
        f"| harsh errors (failed a supported sentence) | {r['harsh']} |",
        f"| unsupported sentences caught | {r['unsupported_caught']} "
        f"of {r['unsupported_in_labels']} |",
        "",
        "Small sample: one answer is "
        f"{1 / r['n_answers']:.0%} of the correctness figure. Disagreements:",
        "",
    ]
    for d in r["disagreements"]:
        lines.append(
            f"- {d['id']}: judge {d['judge']} {d['judge_supported']}, "
            f"human {'/'.join(d['human'])} {d['human_supported']}"
        )
    return "\n".join(lines) + "\n"

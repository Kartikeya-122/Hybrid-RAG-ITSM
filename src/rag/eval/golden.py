"""The golden set: hand-written questions with reference answers and evidence.

Each answerable item lists the source documents that answer it and short
EVIDENCE quotes copied word for word from those documents. An evidence entry
may be a list of alternatives when the corpus states the same fact in more
than one place: finding any one of them counts. Relevance is
judged by evidence, not by chunk id, so the same golden set works for all
three chunking strategies (their chunk ids differ).

`validate` re-checks every quote against the corpus. A golden set with a
typo in its evidence would silently score correct retrieval as a miss, so
the check runs in the test suite and at the start of every eval run.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

QuestionType = Literal["lookup", "multi_hop", "no_answer", "ambiguous"]
Expected = Literal["answer", "refuse", "clarify_or_answer"]


class GoldenItem(BaseModel):
    id: str
    type: QuestionType
    expected: Expected
    question: str
    reference_answer: str = ""
    sources: list[str] = Field(default_factory=list)  # corpus-relative paths
    # verbatim quotes, each <= 30 words; a nested list = alternatives (any one counts)
    evidence: list[str | list[str]] = Field(default_factory=list)
    notes: str = ""

    @property
    def evidence_alternatives(self) -> list[list[str]]:
        """Every evidence entry as a list of alternatives (a plain quote -> [quote])."""
        return [[e] if isinstance(e, str) else e for e in self.evidence]


def normalise(text: str) -> str:
    """Compare text the way a reader would: ignore case, markdown backticks and
    whitespace differences, and the space the HTML loader leaves before
    punctuation ("cmn_rota ," -> "cmn_rota,")."""
    text = text.lower().replace("`", "")
    text = re.sub(r"\s+", " ", text)
    return re.sub(r" ([,.;:)])", r"\1", text).strip()


def load_golden(path: Path) -> list[GoldenItem]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [GoldenItem.model_validate_json(line) for line in lines if line.strip()]


def validate(items: list[GoldenItem], doc_texts: dict[str, str]) -> list[str]:
    """Return a list of problems (empty = valid). doc_texts maps source -> full text."""
    problems: list[str] = []
    ids = [i.id for i in items]
    problems += [f"duplicate id {i}" for i in set(ids) if ids.count(i) > 1]
    norm_docs = {src: normalise(t) for src, t in doc_texts.items()}
    for it in items:
        if it.expected == "answer" and not (it.sources and it.evidence):
            problems.append(f"{it.id}: answerable item needs sources and evidence")
        if it.expected == "refuse" and (it.sources or it.evidence):
            problems.append(f"{it.id}: no-answer item must not list sources/evidence")
        for src in it.sources:
            if src not in norm_docs:
                problems.append(f"{it.id}: unknown source {src}")
        for ev in (q for alts in it.evidence_alternatives for q in alts):
            if len(ev.split()) > 30:
                # fixed chunks overlap by 30 words, so only quotes this short are
                # guaranteed to sit wholly inside at least one fixed-size chunk
                problems.append(f"{it.id}: evidence longer than 30 words: {ev[:40]}")
            if not any(normalise(ev) in norm_docs.get(s, "") for s in it.sources):
                problems.append(f"{it.id}: evidence not found in its sources: {ev!r}")
    return problems


def corpus_texts(corpus_dir: Path) -> dict[str, str]:
    from rag.ingestion.loaders import load_corpus

    return {d.source: d.text for d in load_corpus(corpus_dir)}


def write_review(items: list[GoldenItem], path: Path) -> None:
    """Render the golden set as Markdown so a human can review it comfortably."""
    out = [
        "# Golden set for review",
        "",
        "Generated from `data/eval/golden.jsonl` by `python -m rag.eval validate`.",
        "Edit the JSONL, not this file. Each quote in *Evidence* is checked word for",
        "word against the listed source documents.",
        "",
    ]
    for t in ("lookup", "multi_hop", "no_answer", "ambiguous"):
        group = [i for i in items if i.type == t]
        out += [f"## {t.replace('_', '-')} ({len(group)})", ""]
        for it in group:
            out.append(f"**{it.id}. {it.question}**  ")
            out.append(f"Expected: `{it.expected}`  ")
            if it.reference_answer:
                out.append(f"Reference: {it.reference_answer}  ")
            if it.sources:
                out.append("Sources: " + ", ".join(f"`{s}`" for s in it.sources) + "  ")
            for alts in it.evidence_alternatives:
                out.append("Evidence: " + " OR ".join(f'"{q}"' for q in alts) + "  ")
            if it.notes:
                out.append(f"Notes: {it.notes}  ")
            out.append("")
    path.write_text("\n".join(out), encoding="utf-8")


def dump_jsonl(items: list[GoldenItem], path: Path) -> None:
    path.write_text(
        "".join(json.dumps(i.model_dump(), ensure_ascii=False) + "\n" for i in items),
        encoding="utf-8",
    )

"""Does the Phase 3 verifier catch claims we KNOW are wrong?

For every lookup question whose reference answer contains a number, build two
claims: the reference answer (true) and the same sentence with every number
changed (false). Both cite the chunk that holds the evidence. A verifier that
waves the false ones through is not checking anything.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from rag.config import Settings
from rag.eval.golden import GoldenItem, normalise
from rag.generation.models import Claim, Source
from rag.generation.verify import verify_claims
from rag.ingestion.models import Chunk
from rag.llm import LLMRouter

_NUM = re.compile(r"\d+")


def mutate_numbers(text: str) -> str:
    """3 -> 6, 30 -> 60, 1 -> 2, 0 -> 1: every number changes, deterministically."""
    return _NUM.sub(
        lambda m: str(int(m.group()) * 2 if int(m.group()) > 1 else int(m.group()) + 1), text
    )


def evidence_chunk(item: GoldenItem, chunks: list[Chunk]) -> Chunk | None:
    needles = [normalise(q) for q in item.evidence_alternatives[0]]
    return next(
        (
            c
            for c in chunks
            if c.source in item.sources and any(n in normalise(c.text) for n in needles)
        ),
        None,
    )


def run_verifier_check(settings: Settings, items: list[GoldenItem], chunks: list[Chunk]) -> dict:
    router = LLMRouter(settings)
    rows = []
    for it in items:
        if it.type != "lookup" or not _NUM.search(it.reference_answer):
            continue
        chunk = evidence_chunk(it, chunks)
        if chunk is None:
            continue
        true_text = it.reference_answer
        false_text = mutate_numbers(true_text)
        source = Source(number=1, chunk=chunk, rerank_score=0.0)
        claims = [
            Claim(index=1, sentence=true_text, text=true_text, citations=[1]),
            Claim(index=2, sentence=false_text, text=false_text, citations=[1]),
        ]
        checked, _ = verify_claims(router, claims, [source], settings.generation_max_tokens)
        rows.append(
            {
                "id": it.id,
                "true_claim": true_text,
                "false_claim": false_text,
                "true_verdict": checked[0].verdict,
                "false_verdict": checked[1].verdict,
                "false_reason": checked[1].reason,
            }
        )
    n = len(rows)
    return {
        "kind": "verifier_check",
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": str(settings.model_for("verify")),
        "n": n,
        "true_accepted": sum(r["true_verdict"] in ("supported", "partial") for r in rows),
        "true_fully_supported": sum(r["true_verdict"] == "supported" for r in rows),
        "false_caught": sum(r["false_verdict"] == "unsupported" for r in rows),
        "false_partial": sum(r["false_verdict"] == "partial" for r in rows),
        "false_accepted": sum(r["false_verdict"] == "supported" for r in rows),
        "unverified": sum("unverified" in (r["true_verdict"], r["false_verdict"]) for r in rows),
        "cost_usd": round(router.spent_usd, 5),
        "items": rows,
    }


def verifier_markdown(r: dict) -> str:
    lines = [
        "# Verifier check: planted wrong claims",
        "",
        f"Run at {r['run_at']} with verify model `{r['model']}`. "
        "Re-run with `uv run python -m rag.eval verifier`.",
        "",
        f"- True claims accepted: {r['true_accepted']}/{r['n']} "
        f"(fully supported: {r['true_fully_supported']})",
        f"- Wrong claims caught as unsupported: {r['false_caught']}/{r['n']}",
        f"- Wrong claims marked partial: {r['false_partial']}/{r['n']}",
        f"- Wrong claims accepted as supported: {r['false_accepted']}/{r['n']}",
        f"- Unverified (call or parse failure): {r['unverified']}",
        "",
        "| id | wrong claim | verdict |",
        "|---|---|---|",
    ]
    lines += [f"| {x['id']} | {x['false_claim']} | {x['false_verdict']} |" for x in r["items"]]
    return "\n".join(lines) + "\n"

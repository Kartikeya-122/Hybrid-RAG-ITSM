"""End-to-end answer evaluation for one (chunker, retrieval mode) configuration."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from rag.config import RetrievalMode, Settings
from rag.eval.answer_eval import ItemResult, outcome_for, summarise_answers
from rag.eval.golden import GoldenItem
from rag.eval.judge import judge_answer
from rag.generation.answerer import Answerer, Retriever
from rag.llm import BudgetExceeded, LLMRouter


def evaluate_item(
    answerer: Answerer, router: LLMRouter, item: GoldenItem, judge_design: str = "combined"
) -> ItemResult:
    t0 = time.perf_counter()
    ans = answerer.ask(item.question)
    seconds = time.perf_counter() - t0
    refused = ans.status == "refused"
    outcome = outcome_for(item.expected, refused)
    cited_docs = (
        list(dict.fromkeys(s.chunk.source for s in ans.cited_sources)) if not refused else []
    )
    row = ItemResult(
        id=item.id,
        type=item.type,
        expected=item.expected,
        question=item.question,
        outcome=outcome,
        refusal_reason=ans.refusal_reason,
        answer=ans.text,
        cited_docs=cited_docs,
        relevant_cited=sum(d in item.sources for d in cited_docs),
        confidence=ans.confidence.score if ans.confidence else None,
        confidence_label=ans.confidence.label if ans.confidence else None,
        escalated=ans.escalated,
        llm_calls=ans.llm_calls,
        cost_usd=ans.cost_usd,
        seconds=round(seconds, 2),
    )
    # Only answers to answerable/ambiguous questions are judged; refusals and answers to
    # unanswerable questions are scored by rule, without spending a judge call.
    if outcome == "answered":
        judgement, cost = judge_answer(router, item, ans, judge_design)
        row.correctness, row.judge_reason = judgement.correctness, judgement.reason
        row.faithfulness = judgement.faithfulness
        row.cost_usd = round(row.cost_usd + cost, 6)
        row.llm_calls += 1
    return row


def run_answer_eval(
    settings: Settings,
    items: list[GoldenItem],
    strategy: str,
    mode: RetrievalMode,
    retriever: Retriever | None = None,
    router: LLMRouter | None = None,
) -> dict:
    s = settings.model_copy(update={"retrieval_mode": mode, "chunk_strategy": strategy})
    owns_retriever = retriever is None
    if retriever is None:
        from rag.retrieval.retriever import HybridRetriever

        retriever = HybridRetriever.from_settings(s, strategy)
    router = router or LLMRouter(s)
    answerer = Answerer(s, retriever, router)
    rows: list[ItemResult] = []
    stopped = None
    try:
        for item in items:
            try:
                rows.append(evaluate_item(answerer, router, item, s.judge_design))
            except BudgetExceeded as e:  # keep what we have; mark the run incomplete
                stopped = str(e)
                break
            print(f"  {item.id} {rows[-1].outcome:22} {rows[-1].correctness:9}", flush=True)
    finally:
        if owns_retriever:
            answerer.close()
    return {
        "kind": "answers",
        "config": {"strategy": strategy, "mode": mode, "rerank": s.rerank},
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "complete": stopped is None and len(rows) == len(items),
        "stopped_reason": stopped,
        "models": {t: str(s.model_for(t)) for t in ("generate", "verify", "escalate", "judge")},
        "judge_design": s.judge_design,
        "thresholds": {"min_rerank_score": s.min_rerank_score, "min_confidence": s.min_confidence},
        "security": {
            k: getattr(s, k)
            for k in ("injection_scan", "strip_hidden_html", "harden_prompt", "output_guard")
        },
        "summary": summarise_answers(rows),
        "items": [r.model_dump() for r in rows],
    }


def _p(x: float | None) -> str:
    return "-" if x is None else f"{100 * x:.1f}"


def answers_markdown(results: list[dict]) -> str:
    """One comparison table across every answer run found."""
    lines = [
        "# Answer evaluation",
        "",
        "Re-run with `uv run python -m rag.eval answers --strategy S --mode M`, then "
        "`uv run python -m rag.eval report`. Judge and verifier are LLMs (see models below), "
        "so treat small differences as noise.",
        "",
        "| config | correctness (answerable) | correct / partial / wrong / false refusal "
        "| no-answer refused | ambiguous acceptable | faithfulness | citation precision "
        "| LLM calls | est. cost $ | median s* | complete |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        sm, c = r["summary"], r["config"]
        a = sm["answerable"]
        lines.append(
            f"| {c['strategy']} / {c['mode']}{'+rerank' if c['rerank'] else ''}"
            f"{' (' + c['tag'] + ')' if c.get('tag') else ''} "
            f"| {_p(a['correctness'])} (n={a['n']}) "
            f"| {a['correct']} / {a['partial']} / {a['incorrect']} / {a['false_refusals']} "
            f"| {sm['no_answer']['correct_refusals']}/{sm['no_answer']['n']} "
            f"| {_p(sm['ambiguous']['acceptable'])} (n={sm['ambiguous']['n']}) "
            f"| {_p(sm['faithfulness'])} | {_p(sm['citations']['precision'])} "
            f"| {sm['llm_calls']} | {sm['cost_usd']:.3f} | {sm['median_seconds']} "
            f"| {'yes' if r['complete'] else 'NO'} |"
        )
    if results:
        lines += [
            "",
            "\\* Wall time per question in that run. LLM replies served from the disk cache "
            "take under a second, so this is not a latency measurement once a run has been "
            "repeated. Faithfulness and correctness come from the LLM judge; see "
            "`judge_check-*.md` for how often it agrees with human labels.",
        ]
        lines += ["", "Models: " + ", ".join(f"{k} `{v}`" for k, v in results[0]["models"].items())]
        lines += [
            "",
            "Judge design: "
            + ", ".join(sorted({str(r.get("judge_design", "combined")) for r in results})),
        ]
        lines += ["", "## Confidence calibration (answerable questions that were answered)", ""]
        lines += ["| config | high: n, mean correctness | medium | low |", "|---|---|---|---|"]
        for r in results:
            cal, c = r["summary"]["calibration"], r["config"]
            cells = [
                f"{cal[k]['n']}, {_p(cal[k]['mean_correctness'])}"
                for k in ("high", "medium", "low")
            ]
            lines.append(f"| {c['strategy']} / {c['mode']} | " + " | ".join(cells) + " |")
        lines += ["", "## Refusal reasons", ""]
        for r in results:
            c = r["config"]
            lines.append(f"- {c['strategy']} / {c['mode']}: {r['summary']['refusal_reasons']}")
    return "\n".join(lines) + "\n"

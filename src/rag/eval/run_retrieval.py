"""Run the retrieval comparison: 3 chunkers x 4 retrieval configs, free."""

from __future__ import annotations

import statistics
import time
from datetime import UTC, datetime

from rag.config import Settings
from rag.eval.golden import GoldenItem
from rag.eval.retrieval_eval import ItemRetrieval, evidence_ranks, summarise

CONFIGS = [  # (name, mode, rerank)
    ("dense", "dense", False),
    ("sparse", "sparse", False),
    ("hybrid", "hybrid", False),
    ("hybrid+rerank", "hybrid", True),
]
STRATEGIES = ("fixed", "structure", "semantic")


def run_retrieval_eval(settings: Settings, items: list[GoldenItem]) -> dict:
    from rag.indexing.bm25_index import BM25Index
    from rag.indexing.embedder import SentenceTransformerEmbedder
    from rag.indexing.vector_store import VectorStore
    from rag.ingestion.pipeline import chunks_path, fingerprint, load_chunks
    from rag.retrieval.reranker import CrossEncoderReranker
    from rag.retrieval.retriever import HybridRetriever

    embedder = SentenceTransformerEmbedder(settings.embedding_model)
    reranker = CrossEncoderReranker(settings.reranker_model)
    depth = max(20, settings.candidates_k)
    runs: list[dict] = []
    for strategy in STRATEGIES:
        chunks = load_chunks(chunks_path(settings.index_dir, strategy))
        store = VectorStore(settings.qdrant_path, strategy, embedder.dim)
        retriever = HybridRetriever(settings, embedder, store, BM25Index(chunks), reranker)
        try:
            for name, mode, rerank in CONFIGS:
                rows: list[ItemRetrieval] = []
                no_answer_scores: list[float] = []
                ms: list[float] = []
                ctx_words: list[int] = []  # words the generator would read (top 5)
                for it in items:
                    t0 = time.perf_counter()
                    res = retriever.retrieve(it.question, mode=mode, top_n=depth, rerank=rerank)
                    ms.append((time.perf_counter() - t0) * 1000)
                    top = res.final[0].score if res.final else None
                    ctx_words.append(sum(len(sc.chunk.text.split()) for sc in res.final[:5]))
                    if it.type == "no_answer":
                        no_answer_scores.append(top if top is not None else float("-inf"))
                        continue
                    if not it.evidence:
                        continue  # e.g. the deliberately vague "Who approves it?"
                    ranked = [sc.chunk for sc in res.final]
                    rows.append(
                        ItemRetrieval(
                            id=it.id, type=it.type, ranks=evidence_ranks(it, ranked), top_score=top
                        )
                    )
                answerable = [r for r in rows if r.type in ("lookup", "multi_hop")]
                runs.append(
                    {
                        "strategy": strategy,
                        "config": name,
                        "chunks": len(chunks),
                        "chunks_hash": fingerprint(chunks),
                        "median_ms": round(statistics.median(ms), 1),
                        "mean_ctx_words_top5": round(statistics.fmean(ctx_words), 1),
                        "answerable": summarise(answerable).model_dump(),
                        "lookup": summarise([r for r in rows if r.type == "lookup"]).model_dump(),
                        "multi_hop": summarise(
                            [r for r in rows if r.type == "multi_hop"]
                        ).model_dump(),
                        "ambiguous": summarise(
                            [r for r in rows if r.type == "ambiguous"]
                        ).model_dump(),
                        "items": [r.model_dump() for r in rows],
                        "no_answer_top_scores": no_answer_scores,
                    }
                )
        finally:
            store.close()
    return {
        "kind": "retrieval",
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "golden_items": len(items),
        "settings": {
            "embedding_model": settings.embedding_model,
            "reranker_model": settings.reranker_model,
            "candidates_k": settings.candidates_k,
            "rrf_k": settings.rrf_k,
            "weights": [settings.weight_dense, settings.weight_sparse],
            "min_rerank_score": settings.min_rerank_score,
        },
        "runs": runs,
    }


def _pct(x: float) -> str:
    return f"{100 * x:.1f}"


def _k(d: dict, k: int) -> float:
    """Metric dicts use int keys in memory but str keys once read back from JSON."""
    return d[k] if k in d else d[str(k)]


def retrieval_markdown(result: dict) -> str:
    runs = result["runs"]
    n = runs[0]["answerable"]["n"] if runs else 0
    nm = runs[0]["multi_hop"]["n"] if runs else 0
    lines = [
        "# Retrieval evaluation",
        "",
        f"Run at {result['run_at']} on {result['golden_items']} golden items "
        f"({n} answerable with evidence: lookup + multi-hop). Re-run with "
        "`uv run python -m rag.eval retrieval`. Percentages; higher is better.",
        "",
        "Recall@k = share of evidence quotes found in the top k chunks. "
        "Complete@5 = all of an item's evidence in the top 5 (what the generator sees). "
        "MRR@10 = mean of 1/rank of the first relevant chunk. "
        "Words in top 5 = mean context length the generator would read: bigger chunks "
        "find evidence more easily but cost more tokens and dilute the context.",
        "",
        f"One question = {100 / max(n, 1):.1f} points of R@k on this set, so small "
        "differences are within noise.",
        "",
        "## All answerable questions",
        "",
        "| chunker | retrieval | R@1 | R@3 | R@5 | R@20 | Complete@5 | MRR@10 "
        "| words in top 5 | median ms |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in runs:
        a = r["answerable"]
        lines.append(
            f"| {r['strategy']} | {r['config']} | {_pct(_k(a['recall'], 1))} | "
            f"{_pct(_k(a['recall'], 3))} | {_pct(_k(a['recall'], 5))} | "
            f"{_pct(_k(a['recall'], 20))} | "
            f"{_pct(_k(a['complete'], 5))} | {a['mrr10']:.3f} | {r['mean_ctx_words_top5']:.0f} "
            f"| {r['median_ms']} |"
        )
    lines += [
        "",
        f"## Multi-hop only ({nm} questions, 2 evidence quotes each)",
        "",
        "| chunker | retrieval | R@5 | Complete@5 | Complete@20 |",
        "|---|---|---|---|---|",
    ]
    for r in runs:
        m = r["multi_hop"]
        lines.append(
            f"| {r['strategy']} | {r['config']} | {_pct(_k(m['recall'], 5))} | "
            f"{_pct(_k(m['complete'], 5))} | {_pct(_k(m['complete'], 20))} |"
        )
    thr = result["settings"]["min_rerank_score"]
    lines += [
        "",
        f"## Refusal gate re-check (top rerank score vs threshold {thr})",
        "",
        "| chunker | answerable min | answerable below threshold | no-answer max "
        "| no-answer at/above threshold |",
        "|---|---|---|---|---|",
    ]
    for r in runs:
        if r["config"] != "hybrid+rerank":
            continue
        ans = [i["top_score"] for i in r["items"] if i["type"] in ("lookup", "multi_hop")]
        na = r["no_answer_top_scores"]
        lines.append(
            f"| {r['strategy']} | {min(ans):.2f} | {sum(s < thr for s in ans)}/{len(ans)} | "
            f"{max(na):.2f} | {sum(s >= thr for s in na)}/{len(na)} |"
        )
    return "\n".join(lines) + "\n"

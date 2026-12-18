"""Measure real end-to-end latency with the LLM cache OFF (eval re-runs hit the cache).

    uv run python scripts/measure_latency.py --strategy semantic --n 10

Writes data/eval/results/latency.json. Questions are the first N answerable golden items.
The first question includes loading models into the GPU, so it is reported separately.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

from rag.config import get_settings
from rag.eval.golden import load_golden
from rag.generation.answerer import Answerer
from rag.llm import LLMRouter
from rag.retrieval.retriever import HybridRetriever


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", default="semantic")
    ap.add_argument("--n", type=int, default=10)
    args = ap.parse_args()

    s = get_settings().model_copy(update={"chunk_strategy": args.strategy})
    items = [i for i in load_golden(Path("data/eval/golden.jsonl")) if i.expected == "answer"]
    t0 = time.perf_counter()
    answerer = Answerer(
        s, HybridRetriever.from_settings(s, args.strategy), LLMRouter(s, use_cache=False)
    )
    startup = time.perf_counter() - t0
    rows = []
    for item in items[: args.n]:
        t = time.perf_counter()
        ans = answerer.ask(item.question)
        rows.append(
            {
                "id": item.id,
                "seconds": round(time.perf_counter() - t, 2),
                "llm_calls": ans.llm_calls,
                "status": ans.status,
            }
        )
        print(rows[-1], flush=True)
    answerer.close()
    warm = [r["seconds"] for r in rows[1:]]
    result = {
        "run_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "strategy": args.strategy,
        "models": {t: str(s.model_for(t)) for t in ("generate", "verify")},
        "startup_seconds": round(startup, 1),
        "first_question_seconds": rows[0]["seconds"] if rows else None,
        "warm_median_seconds": round(statistics.median(warm), 1) if warm else None,
        "warm_min_seconds": min(warm) if warm else None,
        "warm_max_seconds": max(warm) if warm else None,
        "questions": rows,
    }
    out = Path("data/eval/results/latency.json")
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print({k: v for k, v in result.items() if k != "questions"})


if __name__ == "__main__":
    main()

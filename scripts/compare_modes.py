"""Show the top results of dense-only, sparse-only, hybrid and hybrid+rerank side by side.

  uv run python scripts/compare_modes.py "HTTP 429" "how long until a resolved ticket closes"

This is a qualitative look at a few queries. Real conclusions need the Phase 4 eval.
"""

from __future__ import annotations

import logging
import sys
import warnings

from rag.config import get_settings
from rag.retrieval.retriever import HybridRetriever

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

CONFIGS = [
    ("dense", "dense", False),
    ("sparse", "sparse", False),
    ("hybrid (RRF)", "hybrid", False),
    ("hybrid + rerank", "hybrid", True),
]


def label(sc) -> str:
    c = sc.chunk
    name = c.source.split("/")[-1].rsplit(".", 1)[0]
    head = (c.heading or "")[:45]
    return f"{name} [{head}]" if head else name


def main() -> None:
    queries = sys.argv[1:] or ["HTTP 429"]
    r = HybridRetriever.from_settings(get_settings())
    for q in queries:
        print(f'\n### "{q}"')
        for title, mode, rerank in CONFIGS:
            res = r.retrieve(q, mode=mode, rerank=rerank, top_n=3)
            print(f"  {title:<16} " + "  |  ".join(label(s) for s in res.final))
    r.close()


if __name__ == "__main__":
    main()

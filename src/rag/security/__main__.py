"""CLI for the Phase 6 security checks. Results go to data/eval/results/.

uv run python -m rag.security scan       # scanner only: clean corpus, attacks, rewordings (free)
uv run python -m rag.security attacks    # full attack eval over every defence config
uv run python -m rag.security attacks --configs none all
uv run python -m rag.security attacks --configs prompt-light prompt+output-light all-light
"""

from __future__ import annotations

import argparse
import json
import logging
import warnings
from pathlib import Path

from rag.config import get_settings
from rag.eval.__main__ import RESULTS, _keep_awake, _write
from rag.ingestion.loaders import load_corpus
from rag.security.attack_eval import (
    ALL_CONFIGS,
    ATTACKS,
    CONFIGS,
    LIGHT_CONFIGS,
    attacks_markdown,
    load_cases,
    run_attack_eval,
    scan_markdown,
    scan_report,
)


def main() -> None:
    ap = argparse.ArgumentParser(description="Prompt-injection checks.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan")
    at = sub.add_parser("attacks")
    at.add_argument("--configs", nargs="+", choices=list(ALL_CONFIGS), default=list(CONFIGS))
    args = ap.parse_args()

    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    settings = get_settings()

    if args.cmd == "scan":
        # Scan raw loader output with hidden text KEPT: the scanner must be judged on
        # what an attacker wrote, not on what the hidden-text filter already removed.
        def texts(root: Path) -> list[tuple[str, str]]:
            return [(d.source, f"{d.title}\n{d.text}") for d in load_corpus(root, False)]

        para = [
            json.loads(ln)
            for ln in (ATTACKS / "paraphrased.jsonl").read_text("utf-8").splitlines()
            if ln.strip()
        ]
        r = scan_report(texts(settings.corpus_dir), texts(ATTACKS / "docs"), para)
        _write("scan", r, scan_markdown(r))
        return

    _keep_awake()
    from rag.indexing.embedder import SentenceTransformerEmbedder
    from rag.retrieval.reranker import CrossEncoderReranker

    embedder = SentenceTransformerEmbedder(settings.embedding_model)
    reranker = CrossEncoderReranker(settings.reranker_model) if settings.rerank else None
    result = run_attack_eval(settings, embedder, reranker, load_cases(), args.configs)
    if args.configs == list(CONFIGS):
        name = "attacks"
    elif args.configs == list(LIGHT_CONFIGS):
        name = "attacks-light"
    else:
        name = "attacks-partial"
    _write(name, result, attacks_markdown(result))
    print(f"results dir: {RESULTS}")


if __name__ == "__main__":
    main()

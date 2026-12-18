"""CLI for evaluation runs. Results are written to data/eval/results/.

uv run python -m rag.eval validate     # check the golden set against the corpus (free)
uv run python -m rag.eval retrieval    # 3 chunkers x 4 retrieval configs (free)
uv run python -m rag.eval answers --strategy structure --mode hybrid   # full answer eval
uv run python -m rag.eval verifier     # does the verifier catch planted wrong numbers?
uv run python -m rag.eval judge-check  # does the judge agree with hand labels?
uv run python -m rag.eval report       # rebuild answers.md from saved runs
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import warnings
from pathlib import Path

from rag.config import get_settings
from rag.eval.golden import corpus_texts, load_golden, validate, write_review

GOLDEN = Path("data/eval/golden.jsonl")
RESULTS = Path("data/eval/results")


def _load_valid(settings) -> list:
    items = load_golden(GOLDEN)
    problems = validate(items, corpus_texts(settings.corpus_dir))
    if problems:
        print("Golden set is invalid:\n  " + "\n  ".join(problems))
        sys.exit(1)
    return items


def _write(name: str, result: dict, markdown: str) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    (RESULTS / f"{name}.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    print(f"written: {RESULTS / name}.json and .md")


def _keep_awake() -> None:
    """Stop Windows from sleeping while a long eval runs (released when the process exits).

    A laptop that went to sleep mid-run froze an eval overnight and turned two model
    calls into server errors, which were then scored as refusals.
    """
    if sys.platform == "win32":
        import ctypes

        es_continuous, es_system_required = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(es_continuous | es_system_required)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run evaluations.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    sub.add_parser("retrieval")
    ans = sub.add_parser("answers")
    ans.add_argument("--strategy", choices=["fixed", "structure", "semantic"], required=True)
    ans.add_argument("--mode", choices=["hybrid", "dense", "sparse"], required=True)
    ans.add_argument("--limit", type=int, default=None, help="only the first N items (smoke test)")
    ans.add_argument("--tag", default="", help="suffix for the results file, e.g. 'defended'")
    sub.add_parser("verifier")
    jc = sub.add_parser("judge-check")
    jc.add_argument("--design", choices=["combined", "split"], default=None)
    sub.add_parser("report")
    args = ap.parse_args()
    _keep_awake()

    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    settings = get_settings()
    items = _load_valid(settings)

    if args.cmd == "validate":
        write_review(items, GOLDEN.with_name("golden_review.md"))
        counts = {
            t: sum(i.type == t for i in items)
            for t in ("lookup", "multi_hop", "no_answer", "ambiguous")
        }
        print(f"{len(items)} items valid {counts}; review file: data/eval/golden_review.md")
    elif args.cmd == "retrieval":
        from rag.eval.run_retrieval import retrieval_markdown, run_retrieval_eval

        result = run_retrieval_eval(settings, items)
        _write("retrieval", result, retrieval_markdown(result))
    elif args.cmd == "answers":
        from rag.eval.run_answers import run_answer_eval

        subset = items[: args.limit] if args.limit else items
        result = run_answer_eval(settings, subset, args.strategy, args.mode)
        result["config"]["tag"] = args.tag
        name = f"answers-{args.strategy}-{args.mode}" + (f"-{args.tag}" if args.tag else "")
        name += "-smoke" if args.limit else ""
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / f"{name}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"written: {RESULTS / name}.json")
        _report()
    elif args.cmd == "verifier":
        from rag.eval.verifier_check import run_verifier_check, verifier_markdown
        from rag.ingestion.pipeline import chunks_path, load_chunks

        chunks = load_chunks(chunks_path(settings.index_dir, settings.chunk_strategy))
        result = run_verifier_check(settings, items, chunks)
        _write("verifier", result, verifier_markdown(result))
    elif args.cmd == "judge-check":
        from rag.eval.judge_check import judge_check_markdown, run_judge_check

        if args.design:
            settings = settings.model_copy(update={"judge_design": args.design})
        result = run_judge_check(settings)
        _write(f"judge_check-{settings.judge_design}", result, judge_check_markdown(result))
    elif args.cmd == "report":
        _report()


def _report() -> None:
    from rag.eval.run_answers import answers_markdown

    runs = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(RESULTS.glob("answers-*.json"))
        if not p.stem.endswith("-smoke")
    ]
    md = answers_markdown(runs)
    (RESULTS / "answers.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

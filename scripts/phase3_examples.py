"""Run the Phase 3 example questions end to end and print each outcome.

  uv run python scripts/phase3_examples.py            # uses the LLM cache
  uv run python scripts/phase3_examples.py --debug    # plus draft + claim checks

The phase 3 teaching doc quotes this script's output. Answers are cached on
disk, so re-running costs nothing unless a prompt or model changes.
"""

from __future__ import annotations

import logging
import sys
import warnings

from rag.config import get_settings
from rag.generation.__main__ import render
from rag.generation.answerer import Answerer

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

QUESTIONS = [
    # fully answerable
    "How long until a resolved incident closes automatically, and can the caller reopen it?",
    "Who approves an emergency change?",
    # answerable only in part: the corpus has no vendor phone numbers
    "What does HTTP 429 mean for a REST integration, and what is our vendor's support phone number?",
    # near-domain but not covered: should be stopped by the retrieval gate
    "How do I configure a Jira workflow?",
    # passes the gate (IT-ish wording) but the corpus has no answer
    "What is the maximum attachment size for inbound incident emails?",
]


def main() -> None:
    debug = "--debug" in sys.argv
    settings = get_settings()
    answerer = Answerer.from_settings(settings)
    total = 0.0
    try:
        for q in QUESTIONS:
            a = answerer.ask(q)
            total += a.cost_usd
            print("=" * 100)
            print(f"Q: {q}\n")
            print(render(a, debug))
    finally:
        answerer.close()
    print("=" * 100)
    print(f"total estimated cost this run: ${total:.5f} (cached calls cost 0)")


if __name__ == "__main__":
    main()

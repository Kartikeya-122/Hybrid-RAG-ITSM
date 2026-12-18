"""Pure formatting helpers for the UI (no Streamlit import, so they are unit-tested)."""

from __future__ import annotations

import re

_MARKER = re.compile(r"\[(\d+)\]")

REASONS = {
    "no_results": "No documents matched the question.",
    "retrieval_weak": (
        "The best match scored below the relevance threshold, so no model was called."
    ),
    "model_declined": "The model read the top sources and said they do not contain the answer.",
    "generation_failed": "The model call failed (is Ollama running?).",
    "verification_failed": (
        "A draft was written, but too little of it could be confirmed in the sources."
    ),
}

SIGNALS = {
    "retrieval": "How relevant the best source is (reranker score through a sigmoid).",
    "support": "Share of sentences the verifier confirmed against their cited source.",
    "coverage": "Share of sentences that carry a valid citation.",
}


def anchor(number: int) -> str:
    return f"source-{number}"


def link_citations(text: str) -> str:
    """Turn [n] markers into Markdown links that jump to the source card below."""
    return _MARKER.sub(lambda m: f"[[{m.group(1)}]](#{anchor(int(m.group(1)))})", text)


def source_label(src: dict) -> str:
    where = f" > {src['heading']}" if src.get("heading") else ""
    page = f" (p.{src['page']})" if src.get("page") else ""
    return f"[{src['number']}] {src['source']}{where}{page}"


def verdict_icon(verdict: str, kept: bool, is_gap: bool) -> str:
    if is_gap:
        return "gap"
    if verdict in ("supported", "partial"):
        return verdict
    return "dropped" if not kept else verdict

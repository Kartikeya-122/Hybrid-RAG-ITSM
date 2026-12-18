"""Pure formatting helpers for the UI (no Streamlit import, so they are unit-tested)."""

from __future__ import annotations

import re

_MARKER = re.compile(r"\[(\d+)\]")
# Characters that make Markdown links, images or HTML. Escaped in model text so an
# injected "![x](https://attacker/...)" shows as text instead of loading an image that
# leaks data in its URL (Phase 6). The API's output guard should already have removed it;
# this is the last layer, at the point where text becomes HTML.
_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()<>!|])")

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
    """Escape Markdown in the model's text, then turn [n] markers into links that jump to
    the source card below. Only links we create ourselves survive."""
    parts = _MARKER.split(text)  # odd positions are the captured citation numbers
    return "".join(
        f"[[{p}]](#{anchor(int(p))})" if i % 2 else _MD_SPECIAL.sub(r"\\\1", p)
        for i, p in enumerate(parts)
    )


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

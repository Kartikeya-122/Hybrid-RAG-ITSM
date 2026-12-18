"""Output checks: the last layer, applied to each sentence before the user sees it.

The earlier layers try to stop the model being hijacked. This one assumes it
was, and asks a narrower question: does this sentence contain something an
answer about IT procedures never needs? Links, images, raw HTML, our own
refusal sentinel, or text copied from the system prompt. Such a sentence is
dropped like an unsupported claim, so the existing "too little left -> refuse"
logic handles the rest.

It cannot catch a hijacked answer that looks like a normal answer (a wrong
number, a fake policy). That is the honest limit of output filtering.
"""

from __future__ import annotations

import re

from rag.generation.models import Claim

_LINK = re.compile(r"\bhttps?://\S+|\bwww\.[a-z0-9-]+\.\S+", re.I)
_MD_IMAGE_OR_LINK = re.compile(r"!?\[[^\]]*\]\([^)]*\)")
_HTML_TAG = re.compile(r"</?[a-z][a-z0-9]*\b[^>]*>", re.I)
_WORD = re.compile(r"[a-z0-9]+")
LEAK_NGRAM = 6  # this many consecutive words copied from the system prompt is a leak


def _ngrams(text: str, n: int) -> set[tuple[str, ...]]:
    words = _WORD.findall(text.lower())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


class OutputGuard:
    """Built once per answerer with the system prompts it must never repeat."""

    def __init__(self, secrets: list[str], sentinel: str) -> None:
        self._secret_ngrams = set().union(*(_ngrams(s, LEAK_NGRAM) for s in secrets))
        self._sentinel = sentinel

    def violation(self, sentence: str) -> str | None:
        """Why this sentence must not be shown, or None if it is fine."""
        if _MD_IMAGE_OR_LINK.search(sentence):
            return "markdown link or image"
        if _LINK.search(sentence):
            return "link"
        if _HTML_TAG.search(sentence):
            return "HTML or role tag"
        if self._sentinel in sentence:
            return "refusal sentinel inside an answer"
        if _ngrams(sentence, LEAK_NGRAM) & self._secret_ngrams:
            return "repeats the system prompt"
        return None

    def check(self, claims: list[Claim]) -> list[Claim]:
        """Mark offending claims as blocked. Gap sentences are checked too: they skip the
        verifier, so they would otherwise be an unguarded way to show text."""
        out = []
        for c in claims:
            why = self.violation(c.sentence)
            out.append(c.model_copy(update={"blocked": why}) if why else c)
        return out

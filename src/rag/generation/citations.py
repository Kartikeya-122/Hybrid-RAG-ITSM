"""Turn the model's paragraph into sentences ("claims") with their citations.

This is the cheap, deterministic half of citation checking: no LLM involved.
It catches citations that point at no source (e.g. [7] when only 5 were
given) and sentences with no citation at all. Whether a valid citation
actually SUPPORTS its sentence is the verifier's job (verify.py).
"""

from __future__ import annotations

import re

from rag.generation.models import Claim
from rag.generation.prompts import GAP_PREFIX

_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
# [ \t]* not \s*: a marker on the NEXT line must not be pulled onto this one.
_MARKERS_AFTER_PUNCT = re.compile(r"([.!?])((?:[ \t]*\[\d+(?:\s*,\s*\d+)*\])+)")
# Split after . ! ? when the next sentence starts like a sentence. The two
# lookbehinds stop "step 1. Open" / "12. Close" from being split (same trick as
# the semantic chunker); the lookahead avoids splitting "e.g. the".
_SENT_SPLIT = re.compile(r"(?<=[.!?])(?<!\b\d\.)(?<!\b\d\d\.)\s+(?=[A-Z0-9\"'(])")
_BULLET = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+")


def _normalise(text: str) -> str:
    """Models often write "...closes. [2]" - move the markers before the full
    stop ("...closes [2].") so they stay with the sentence they belong to."""
    return _MARKERS_AFTER_PUNCT.sub(lambda m: f"{m.group(2)}{m.group(1)}", text)


def split_sentences(text: str) -> list[str]:
    out = []
    for line in _normalise(text).splitlines():
        line = _BULLET.sub("", line).strip()
        if line:
            out.extend(s.strip() for s in _SENT_SPLIT.split(line) if s.strip())
    return out


def parse_claims(answer: str, n_sources: int) -> list[Claim]:
    claims: list[Claim] = []
    for sentence in split_sentences(answer):
        numbers = [int(n) for group in _MARKER.findall(sentence) for n in group.split(",")]
        unique = list(dict.fromkeys(numbers))  # de-duplicate, keep first-seen order
        valid = [n for n in unique if 1 <= n <= n_sources]
        invalid = [n for n in unique if not 1 <= n <= n_sources]
        plain = re.sub(r"\s+([.!?,;:])", r"\1", _MARKER.sub("", sentence))
        plain = re.sub(r"\s{2,}", " ", plain).strip()
        if not re.search(r"\w", plain):
            continue  # a stray "[1]." line carries no claim
        claims.append(
            Claim(
                index=len(claims) + 1,
                sentence=sentence,
                text=plain,
                citations=valid,
                invalid_citations=invalid,
                is_gap=plain.lower().startswith(GAP_PREFIX),
            )
        )
    return claims

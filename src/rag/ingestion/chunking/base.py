from __future__ import annotations

import re
from typing import TYPE_CHECKING, Protocol

from rag.config import Settings
from rag.ingestion.models import Chunk, Document

if TYPE_CHECKING:
    from rag.indexing.embedder import Embedder

_WORD = re.compile(r"\S+")


def word_count(text: str) -> int:
    """Chunk sizes are measured in whitespace-separated words.

    SIMPLIFICATION: real LLM/embedding limits are in *tokens* (a word is ~1.3
    tokens in English, more for identifiers like sc_req_item). Words keep the
    code model-agnostic; production would count with the model's tokenizer.
    """
    return len(_WORD.findall(text))


def window_words(text: str, size: int, overlap: int) -> list[str]:
    """Slide a window of `size` words, stepping `size - overlap`.

    Slices the ORIGINAL string by character offsets so newlines and table
    formatting survive.
    """
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    spans = [m.span() for m in _WORD.finditer(text)]
    if len(spans) <= size:
        return [text.strip()] if spans else []
    out: list[str] = []
    step = size - overlap
    for start in range(0, len(spans), step):
        end = min(start + size, len(spans))
        out.append(text[spans[start][0] : spans[end - 1][1]])
        if end == len(spans):
            break
    return out


class Chunker(Protocol):
    name: str

    def chunk(self, doc: Document) -> list[Chunk]: ...


def get_chunker(name: str, settings: Settings, embedder: Embedder | None = None) -> Chunker:
    from rag.ingestion.chunking.fixed import FixedSizeChunker
    from rag.ingestion.chunking.semantic import SemanticChunker
    from rag.ingestion.chunking.structure import StructureChunker

    if name == "fixed":
        return FixedSizeChunker(settings.chunk_size_words, settings.chunk_overlap_words)
    if name == "structure":
        return StructureChunker(
            settings.chunk_size_words, settings.chunk_overlap_words, settings.chunk_min_words
        )
    if name == "semantic":
        if embedder is None:
            raise ValueError("semantic chunking needs an embedder")
        return SemanticChunker(
            embedder,
            settings.chunk_size_words,
            settings.chunk_min_words,
            settings.semantic_breakpoint_percentile,
        )
    raise ValueError(f"Unknown chunk strategy {name!r}")

"""Strategy 1: fixed-size windows with overlap. The naive baseline."""

from __future__ import annotations

from rag.ingestion.chunking.base import window_words
from rag.ingestion.models import Chunk, Document


class FixedSizeChunker:
    name = "fixed"

    def __init__(self, size: int, overlap: int) -> None:
        self.size, self.overlap = size, overlap

    def chunk(self, doc: Document) -> list[Chunk]:
        # Structure is deliberately ignored: this is the baseline we compare against.
        pieces = window_words(doc.text, self.size, self.overlap)
        page = doc.sections[0].page if doc.sections else None
        return [
            Chunk(
                id=Chunk.make_id(doc.source, self.name, i),
                text=t,
                source=doc.source,
                title=doc.title,
                page=page if len({s.page for s in doc.sections}) == 1 else None,
                chunk_index=i,
                strategy=self.name,
            )
            for i, t in enumerate(pieces)
        ]

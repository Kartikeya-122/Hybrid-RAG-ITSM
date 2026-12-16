"""Strategy 2: one chunk per heading section, guarded by size limits."""

from __future__ import annotations

from rag.ingestion.chunking.base import window_words, word_count
from rag.ingestion.models import Chunk, Document, Section


class StructureChunker:
    name = "structure"

    def __init__(self, max_words: int, overlap: int, min_words: int) -> None:
        self.max_words, self.overlap, self.min_words = max_words, overlap, min_words

    def _merge_small(self, sections: list[Section]) -> list[Section]:
        """A 12-word section ('See the Discovery article.') makes a poor chunk;
        fold it into its predecessor so it still has context."""
        merged: list[Section] = []
        for s in sections:
            if (
                merged
                and word_count(s.text) < self.min_words
                and word_count(merged[-1].text) + word_count(s.text) <= self.max_words
            ):
                prev = merged[-1]
                label = f"{s.heading}\n" if s.heading else ""
                # The merged chunk must carry EVERY heading it contains. Keeping only
                # the first one mislabels it ('HTTP 403' for a chunk that also
                # covers 'HTTP 429'), which later produces misleading citations.
                headings = " / ".join(h for h in (prev.heading, s.heading) if h) or None
                merged[-1] = prev.model_copy(
                    update={"text": f"{prev.text}\n\n{label}{s.text}", "heading": headings}
                )
            else:
                merged.append(s)
        return merged

    def chunk(self, doc: Document) -> list[Chunk]:
        chunks: list[Chunk] = []
        for section in self._merge_small(doc.sections):
            # Oversized sections fall back to windows so a 2000-word section
            # does not become one unfocused vector.
            for piece in window_words(section.text, self.max_words, self.overlap):
                chunks.append(
                    Chunk(
                        id=Chunk.make_id(doc.source, self.name, len(chunks)),
                        text=piece,
                        source=doc.source,
                        title=doc.title,
                        heading=section.heading,
                        page=section.page,
                        chunk_index=len(chunks),
                        strategy=self.name,
                    )
                )
        return chunks

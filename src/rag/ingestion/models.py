"""Data structures that flow through ingestion. Everything downstream uses these."""

from __future__ import annotations

import hashlib

from pydantic import BaseModel, Field


class Section(BaseModel):
    """A heading plus the text under it. Loaders produce sections so that
    structure-aware chunking can respect the author's own organisation."""

    heading: str | None = None
    text: str
    page: int | None = None  # PDFs only


class Document(BaseModel):
    source: str  # path relative to the corpus root, e.g. "incident/inc-priority-matrix.md"
    title: str
    doc_type: str  # md | txt | html | pdf
    sections: list[Section]

    @property
    def text(self) -> str:
        """Flat text with headings kept inline, as a naive pipeline would see it."""
        parts = [f"{s.heading}\n{s.text}" if s.heading else s.text for s in self.sections]
        return "\n\n".join(parts)


class Chunk(BaseModel):
    """The unit we embed, index and later cite."""

    id: str
    text: str
    source: str
    title: str
    heading: str | None = None
    page: int | None = None
    chunk_index: int = 0
    strategy: str = ""
    extra: dict[str, str] = Field(default_factory=dict)

    @property
    def indexed_text(self) -> str:
        """What we embed and BM25-index: the chunk plus its title and heading.

        A chunk saying 'set the flag to true' is ambiguous alone; with
        'Incident Priority Matrix | Priority calculation' on top it is not.
        Applied to every strategy so comparisons isolate the boundaries.
        """
        header = " | ".join(p for p in (self.title, self.heading) if p)
        return f"{header}\n{self.text}" if header else self.text

    @staticmethod
    def make_id(source: str, strategy: str, index: int) -> str:
        """Stable id: the same corpus + strategy always yields the same ids,
        so re-ingesting is idempotent instead of duplicating points."""
        raw = f"{strategy}|{source}|{index}".encode()
        return hashlib.sha1(raw).hexdigest()[:16]

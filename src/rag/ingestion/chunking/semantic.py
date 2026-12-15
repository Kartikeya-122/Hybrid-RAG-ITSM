"""Strategy 3: split where the topic shifts, measured with embeddings."""

from __future__ import annotations

import re

import numpy as np

from rag.indexing.embedder import Embedder
from rag.ingestion.chunking.base import word_count
from rag.ingestion.models import Chunk, Document

# Do not split after list numbers like "1." or "12." (the negative lookbehind).
_SENT_SPLIT = re.compile(r"(?<=[.!?])(?<!\b\d\.)(?<!\b\d\d\.)\s+")


def split_sentences(text: str) -> list[str]:
    """Sentence-ish units. Consecutive table lines ('| a | b |') stay together:
    a single table row is meaningless alone."""
    units: list[str] = []
    table: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            table.append(line)
            continue
        if table:
            units.append("\n".join(table))
            table = []
        units.extend(s.strip() for s in _SENT_SPLIT.split(line) if s.strip())
    if table:
        units.append("\n".join(table))
    return units


class SemanticChunker:
    name = "semantic"

    def __init__(self, embedder: Embedder, max_words: int, min_words: int, percentile: float):
        self.embedder, self.max_words, self.min_words = embedder, max_words, min_words
        self.percentile = percentile

    def chunk(self, doc: Document) -> list[Chunk]:
        sentences = split_sentences(doc.text)
        if not sentences:
            return []
        groups: list[list[str]] = [[sentences[0]]]
        if len(sentences) > 1:
            vecs = self.embedder.embed_documents(sentences)
            # Vectors are normalised, so dot product == cosine similarity.
            dist = 1.0 - np.einsum("ij,ij->i", vecs[:-1], vecs[1:])
            threshold = float(np.percentile(dist, self.percentile))
            for i, sentence in enumerate(sentences[1:]):
                current = " ".join(groups[-1])
                is_shift = dist[i] > threshold
                too_big = word_count(current) + word_count(sentence) > self.max_words
                if (is_shift and word_count(current) >= self.min_words) or too_big:
                    groups.append([sentence])
                else:
                    groups[-1].append(sentence)
        return [
            Chunk(
                id=Chunk.make_id(doc.source, self.name, i),
                text=" ".join(g),
                source=doc.source,
                title=doc.title,
                chunk_index=i,
                strategy=self.name,
            )
            for i, g in enumerate(groups)
        ]

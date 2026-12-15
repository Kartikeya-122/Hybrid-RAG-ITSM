"""Near-duplicate detection, run BEFORE chunks are inserted into the indexes.

Duplicates hurt retrieval twice: they crowd the top-k with copies of the same
passage (wasting the slots the LLM could use for different evidence), and they
make evals unreliable because one 'right' answer appears as several chunks.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

import numpy as np

from rag.ingestion.models import Chunk


def _normalise(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


@dataclass
class DedupResult:
    kept: list[Chunk]
    kept_vectors: np.ndarray
    dropped: list[tuple[Chunk, Chunk, float]]  # (dropped, kept-twin, similarity)


def deduplicate(chunks: list[Chunk], vectors: np.ndarray, threshold: float) -> DedupResult:
    """Greedy pass: keep a chunk unless it is too similar to one already kept.

    Two tiers: an exact hash of normalised text (free), then cosine similarity
    of embeddings (catches rewordings). First occurrence wins, so corpus order
    decides which copy survives; production would prefer the newest/most
    authoritative version using metadata.

    O(n^2) similarity is fine for thousands of chunks; at millions you would
    use MinHash/LSH or an ANN lookup instead.
    """
    kept_idx: list[int] = []
    seen_hash: dict[str, int] = {}
    dropped: list[tuple[Chunk, Chunk, float]] = []

    for i, chunk in enumerate(chunks):
        h = hashlib.sha1(_normalise(chunk.text).encode()).hexdigest()
        if h in seen_hash:
            dropped.append((chunk, chunks[seen_hash[h]], 1.0))
            continue
        if kept_idx:
            sims = vectors[kept_idx] @ vectors[i]  # cosine, vectors are unit length
            j = int(np.argmax(sims))
            if sims[j] >= threshold:
                dropped.append((chunk, chunks[kept_idx[j]], float(sims[j])))
                continue
        seen_hash[h] = i
        kept_idx.append(i)

    return DedupResult(
        kept=[chunks[i] for i in kept_idx],
        kept_vectors=vectors[kept_idx] if kept_idx else vectors[:0],
        dropped=dropped,
    )

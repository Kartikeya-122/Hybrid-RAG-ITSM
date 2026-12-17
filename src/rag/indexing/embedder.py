"""Embedding models behind a tiny interface.

An embedding model maps text to a fixed-length vector so that texts with
similar meaning land close together. We L2-normalise every vector, which makes
cosine similarity equal to a plain dot product (see the Phase 1 doc).
"""

from __future__ import annotations

import hashlib
import re
from typing import Protocol

import numpy as np

# bge models are trained to expect this prefix on *queries* (not on documents).
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    dim: int

    def embed_documents(self, texts: list[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # heavy import, keep lazy

        from rag.hf import load_cached

        self._model = load_cached(SentenceTransformer, model_name)
        self._query_prefix = BGE_QUERY_PREFIX if "bge" in model_name.lower() else ""
        self.dim = int(self._model.get_embedding_dimension())

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        vecs = self._model.encode(
            texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False
        )
        return np.asarray(vecs, dtype=np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_documents([self._query_prefix + text])[0]


class HashEmbedder:
    """Test double: hashes words into a fixed-size bag-of-words vector.

    Not semantic (it has no idea 'car' ~ 'automobile') but texts sharing words
    get high cosine similarity, which is enough to test our plumbing offline.
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        for w in re.findall(r"[a-z0-9_]+", text.lower()):
            h = int(hashlib.md5(w.encode()).hexdigest(), 16)
            v[h % self.dim] += 1.0
        n = np.linalg.norm(v)
        return v / n if n else v

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return (
            np.stack([self._vec(t) for t in texts])
            if texts
            else np.zeros((0, self.dim), np.float32)
        )

    def embed_query(self, text: str) -> np.ndarray:
        return self._vec(text)

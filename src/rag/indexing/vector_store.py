"""Dense vector index on Qdrant (local on-disk mode; same API as the server)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from rag.ingestion.models import Chunk


class VectorStore:
    def __init__(self, path: Path | None, collection: str, dim: int) -> None:
        # path=None -> in-memory (tests). Otherwise persisted on disk.
        self.client = QdrantClient(path=str(path)) if path else QdrantClient(":memory:")
        self.collection, self.dim = collection, dim

    def reset(self) -> None:
        """Drop and recreate the collection: rebuilds are always from scratch so
        the vector index can never drift from the BM25 index."""
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        self.client.create_collection(
            self.collection,
            # COSINE: with unit vectors it equals dot product; Qdrant normalises for us.
            vectors_config=VectorParams(size=self.dim, distance=Distance.COSINE),
        )

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        points = [
            PointStruct(
                # Qdrant ids must be ints or UUIDs; our hex id is converted deterministically.
                id=int(c.id, 16),
                vector=v.tolist(),
                payload=c.model_dump(),
            )
            for c, v in zip(chunks, vectors, strict=True)
        ]
        self.client.upsert(self.collection, points=points)

    def search(self, query_vec: np.ndarray, k: int = 10) -> list[tuple[Chunk, float]]:
        res = self.client.query_points(self.collection, query=query_vec.tolist(), limit=k)
        return [(Chunk.model_validate(p.payload), float(p.score)) for p in res.points]

    def count(self) -> int:
        return self.client.count(self.collection).count

    def close(self) -> None:
        self.client.close()

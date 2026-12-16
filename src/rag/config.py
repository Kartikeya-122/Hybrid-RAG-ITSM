"""Typed configuration loaded from environment variables / .env.

Why pydantic-settings: every setting is validated at startup, so a typo in
.env fails immediately with a clear message instead of deep inside a request.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = Literal["gemini", "anthropic"]
Task = Literal["generate", "judge", "verify", "escalate"]
ChunkStrategy = Literal["fixed", "structure", "semantic"]
RetrievalMode = Literal["hybrid", "dense", "sparse"]


class ModelRef(BaseModel, frozen=True):
    """A 'provider:model' pair, e.g. 'gemini:gemini-2.5-flash'."""

    provider: Provider
    model: str

    @classmethod
    def parse(cls, value: str) -> ModelRef:
        provider, sep, model = value.partition(":")
        if not sep or not model:
            raise ValueError(f"Expected 'provider:model', got {value!r}")
        return cls(provider=provider, model=model)  # type: ignore[arg-type]

    def __str__(self) -> str:
        return f"{self.provider}:{self.model}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None

    model_generate: str = "gemini:gemini-2.5-flash"
    model_judge: str = "anthropic:claude-haiku-5-5"
    model_verify: str = "anthropic:claude-haiku-5-5"
    model_escalate: str = "anthropic:claude-sonnet-5-5"

    # --- ingestion / indexing ---
    corpus_dir: Path = Path("data/corpus")
    index_dir: Path = Path("data/index")  # chunks.jsonl + manifest per strategy
    qdrant_path: Path = Path("data/qdrant")  # local on-disk Qdrant
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    chunk_strategy: ChunkStrategy = "structure"
    chunk_size_words: int = 150
    chunk_overlap_words: int = 30
    chunk_min_words: int = 25
    semantic_breakpoint_percentile: float = 80.0
    dedup_threshold: float = 0.95  # cosine similarity above which a chunk is a near-duplicate

    # --- retrieval ---
    retrieval_mode: RetrievalMode = "hybrid"
    candidates_k: int = 20  # how many each retriever returns before fusion
    rrf_k: int = 60  # RRF damping constant (60 is the value from the original paper)
    weight_dense: float = 1.0
    weight_sparse: float = 1.0
    rerank: bool = True
    rerank_top_n: int = 5
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    budget_usd: float = 1.00
    log_level: str = "INFO"
    cache_dir: Path = Path(".cache/llm")

    @field_validator("model_generate", "model_judge", "model_verify", "model_escalate")
    @classmethod
    def _check_ref(cls, v: str) -> str:
        ModelRef.parse(v)  # raises on malformed values
        return v

    def model_for(self, task: Task) -> ModelRef:
        """Resolve which model a task should use. Code asks for a task, never a model."""
        return ModelRef.parse(getattr(self, f"model_{task}"))


@lru_cache
def get_settings() -> Settings:
    return Settings()

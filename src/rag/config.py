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

Provider = Literal["ollama", "gemini", "anthropic"]
Task = Literal["generate", "judge", "verify", "escalate"]
ChunkStrategy = Literal["fixed", "structure", "semantic"]
RetrievalMode = Literal["hybrid", "dense", "sparse"]
JudgeDesign = Literal["combined", "split"]


class ModelRef(BaseModel, frozen=True):
    """A 'provider:model' pair, e.g. 'gemini:gemini-3.5-flash'."""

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

    # Local-first (Ollama). Gemini was the Phase 3 default, but its checker models
    # were often overloaded (503/504) during Phase 4 and 2.5 models were retired,
    # so the project moved to local models - see DECISIONS.md, Phase 4.
    # The checker is a different model family from the writer, so it is less
    # likely to be lenient with mistakes it would make itself.
    model_generate: str = "ollama:qwen2.5:7b"
    model_judge: str = "ollama:llama3.1:8b"
    model_verify: str = "ollama:llama3.1:8b"
    model_escalate: str = "ollama:llama3.1:8b"

    # --- ingestion / indexing ---
    corpus_dir: Path = Path("data/corpus")
    index_dir: Path = Path("data/index")  # chunks.jsonl + manifest per strategy
    qdrant_path: Path = Path("data/qdrant")  # local on-disk Qdrant
    # Set to use a Qdrant server instead (Docker Compose sets http://qdrant:6333).
    qdrant_url: str | None = None
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    # semantic since Phase 4: tied with fixed on answer correctness and ahead of structure
    # on multi-hop questions (retrieval and answer evals), with half the prompt size of
    # fixed. See data/eval/results/ and DECISIONS.md.
    chunk_strategy: ChunkStrategy = "semantic"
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

    # --- generation (Phase 3) ---
    # Refuse before calling the LLM when the best reranked chunk scores below
    # this. 0.0 sits in the gap measured by scripts/calibrate_refusal.py
    # (in-scope min 2.93, out-of-scope max -4.65). Only applies when reranking.
    min_rerank_score: float = 0.0
    min_confidence: float = 0.5  # refuse a drafted answer scoring below this
    escalate_on_unsupported: bool = True  # retry with model_escalate if a claim fails
    generation_max_tokens: int = 2048  # includes Gemini "thinking" tokens

    # --- evaluation (Phase 4) ---
    # combined: one judge call grades correctness and faithfulness together.
    # split: two calls, so neither grade can leak into the other. See judge-check results.
    judge_design: JudgeDesign = "split"

    # --- LLM transport ---
    # Without these the Gemini SDK retries overloaded models (503/504) with growing
    # waits and no overall limit, which froze a Phase 4 eval run for 10+ minutes.
    llm_timeout_s: float = 90.0  # per HTTP attempt
    llm_max_attempts: int = 3  # total tries on 429/5xx before LLMError

    # Ollama (local models)
    # 127.0.0.1, not "localhost": on Windows "localhost" tries IPv6 (::1) first, Ollama
    # listens on IPv4 only, and every new connection waited ~2 s to fall back (measured).
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_timeout_s: float = 300.0  # covers loading a model into the GPU on first use
    ollama_num_ctx: int = 8192  # context window in tokens; Ollama's default is too small

    # --- security (Phase 6): defences against prompt injection, each switchable so the
    # attack eval can measure every layer on its own. See docs/learning/phase-06-security.md.
    injection_scan: bool = True  # quarantine documents containing injection text at ingest
    strip_hidden_html: bool = True  # drop HTML a reader cannot see (display:none, hidden)
    harden_prompt: bool = True  # untrusted-data rules, tag neutralising, reminder after data
    # light (default since the follow-up test): the one-line warning + tag neutralising.
    # full: adds the Phase 6 untrusted-data rules and the reminder after the data. Same
    # attack results (1/16 reached the user), lower answer quality - see
    # docs/learning/phase-06-security.md, Step 9.
    prompt_variant: Literal["full", "light"] = "light"
    output_guard: bool = True  # drop answer sentences with links, HTML or prompt text

    # --- API (Phase 5) ---
    # When set, POST /v1/ingest requires this value in the X-API-Key header.
    # Asking questions stays open; rebuilding the indexes does not.
    api_key: SecretStr | None = None

    budget_usd: float = 1.00
    log_level: str = "INFO"
    cache_dir: Path = Path(".cache/llm")

    @field_validator("gemini_api_key", "anthropic_api_key", "api_key", mode="before")
    @classmethod
    def _blank_secret_is_unset(cls, v: object) -> object:
        # `API_KEY=` in .env or Compose's ${API_KEY:-} gives "", which must mean
        # "no key", not "the key is the empty string".
        return None if isinstance(v, str) and not v.strip() else v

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

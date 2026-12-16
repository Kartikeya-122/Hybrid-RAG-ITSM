# Decision Log

One entry per decision. Newest at the bottom.

## 2026-12-15: Python 3.12 managed by uv
- **Alternatives:** system Python 3.14; pip + requirements.txt; poetry.
- **Reason:** ML libraries publish wheels for new Python versions late; uv is fast and gives a lockfile.
- **Consequences:** contributors need uv. See [phase 0](learning/phase-00-setup.md#step-1-repository-structure-and-tooling).

## 2026-12-15: Own thin LLM provider interface, no framework
- **Alternatives:** LangChain / LlamaIndex; calling SDKs directly.
- **Reason:** the project's purpose is learning; ~40 lines per adapter is easy to understand and fake in tests.
- **Consequences:** we maintain adapters and support only plain text completion for now.

## 2026-12-15: Providers are Gemini and Anthropic only
- **Alternatives:** OpenAI.
- **Reason:** those are the keys available. OpenAI can be added as one adapter.
- **Consequences:** the brief's suggested `text-embedding-3-small` is not used (see next entry).

## 2026-12-15: Local embeddings and local reranker (planned for Phases 1-2)
- **Alternatives:** Gemini embeddings; OpenAI embeddings.
- **Reason:** free, no rate limits, identical vectors on every run (repeatable evals). Gemini embeddings remain a switchable option.
- **Consequences:** first run downloads model weights; CPU embedding is slower for large corpora.

## 2026-12-15: Task-based model routing, disk cache, budget guard
- **Alternatives:** one global model; no cache; no limit.
- **Reason:** different jobs need different cost/quality trade-offs; evals re-run the same prompts; bugs in loops can burn money.
- **Consequences:** price table in `pricing.py` is hand-maintained and approximate. Budget is checked before each call so the last call can overshoot.

## 2026-12-15: Commits authored by the repo owner only
- **Reason:** owner's explicit instruction: no co-author trailers.
- **Consequences:** commit messages contain no attribution lines.

## 2026-12-15: Synthetic ITSM corpus written for the project (40 docs, 4 formats)
- **Alternatives:** scrape vendor docs; academic dataset.
- **Reason:** control over specific identifiers, a planted duplicate and partial-coverage topics; no licensing or confidentiality risk.
- **Consequences:** corpus is small (~5,500 words) and tidy, so results will look better than on real data.

## 2026-12-15: Chunk size measured in whitespace words, not tokens
- **Alternatives:** count with the embedding model's tokenizer.
- **Reason:** model-agnostic and simple; word budgets stay well under bge-small's 512-token limit.
- **Consequences:** a simplification. Production should count real tokens.

## 2026-12-15: Title and heading prefixed to every chunk's indexed text
- **Alternatives:** embed raw chunk text only.
- **Reason:** gives ambiguous chunks their topic. Applied to all strategies so the comparison isolates boundaries.
- **Consequences:** the title/heading text counts towards BM25 and embeddings; displayed text stays clean.

## 2026-12-15: Qdrant (local mode) + rank_bm25, both rebuilt from chunks.jsonl
- **Alternatives:** ChromaDB; numpy; pgvector; Elasticsearch for BM25.
- **Reason:** Qdrant has the same API embedded and as a server (Phase 5). One saved chunk list as the single source of truth keeps indexes in sync.
- **Consequences:** local Qdrant is brute-force exact search, not HNSW. Full rebuild per ingest (fine at this size).

## 2026-12-15: Dedup by normalised hash + cosine >= 0.95, first occurrence wins
- **Alternatives:** MinHash/LSH; survivor chosen by metadata.
- **Reason:** simple and catches rewordings.
- **Consequences:** survivor choice is arbitrary: the planted 2019 copy was kept and the original dropped. Production should choose by metadata.

## 2026-12-16: Fuse dense and sparse with RRF (k=60, weights 1.0/1.0)
- **Alternatives:** weighted sum of raw scores; min-max normalised sum; learned fusion.
- **Reason:** cosine and BM25 scores are on unrelated, query-dependent scales; RRF needs no calibration.
- **Consequences:** loses score-gap information. Weights stay configurable; change only on eval evidence.

## 2026-12-16: Cross-encoder reranking of 20 candidates down to 5
- **Alternatives:** no reranking; hosted rerank API; LLM reranker.
- **Reason:** local, free, more precise than bi-encoder similarity.
- **Consequences:** ~1,060 ms per query on CPU vs ~36 ms without (measured). Can be switched off with `RERANK=false`. One observed case where it demoted the correct chunk; Phase 4 decides on evidence.

## 2026-12-16: Merged structure chunks carry all their headings
- **Reason:** debug mode showed a chunk labelled `HTTP 403 Forbidden` that also contained the `HTTP 429` section, which would mislabel citations.
- **Consequences:** headings like `A / B / C`; indexed text includes all of them.

## 2026-12-16: Ruff excludes docs/
- **Reason:** ruff formats Python blocks inside Markdown, which altered quoted source snippets.

# Hybrid-RAG-ITSM

Retrieval-Augmented Generation over IT service management documentation, with hybrid (dense + BM25) search, reranking, cited answers, an honest "I don't know" path, and a repeatable evaluation suite.

**Status:** Phases 0-3 complete (foundation, ingestion, hybrid retrieval, grounded generation with verified citations and refusals). Evals are not built yet. No evaluation metrics exist yet, so none are quoted here.

## Setup

Requires [uv](https://docs.astral.sh/uv/). Python 3.12 is installed automatically.

```bash
uv sync
cp .env.example .env     # then add GEMINI_API_KEY (defaults route every task to Gemini)
make test                # 70 tests, no network or keys needed
uv run python scripts/make_sample_pdfs.py   # only if the sample PDFs are missing
uv run python -m rag.ingestion --strategy all   # builds indexes (downloads the embedding model on first run)
uv run python -m rag.retrieval "HTTP 429" --debug   # every retrieval stage
uv run python scripts/compare_modes.py "HTTP 429"   # dense vs sparse vs hybrid
uv run python -m rag.generation "Who approves an emergency change?" --debug   # cited answer (needs key)
uv run python scripts/calibrate_refusal.py          # where the refusal threshold comes from (no key)
make lint
```

## Layout

| Path | Purpose |
|---|---|
| `src/rag/config.py` | Typed settings; maps tasks (`generate`, `judge`, `verify`, `escalate`) to `provider:model` |
| `src/rag/llm/` | Provider interface, Gemini/Anthropic adapters, router with disk cache and budget guard |
| `src/rag/ingestion/` | Loaders, three chunking strategies, near-duplicate filter, pipeline |
| `src/rag/indexing/` | Embedder, Qdrant vector store, BM25 index |
| `data/corpus/` | 40 synthetic ITSM articles (md, txt, html, pdf) |
| `src/rag/retrieval/` | Dense + BM25 retrieval, RRF fusion, cross-encoder reranking, debug trace |
| `src/rag/generation/` | Grounded answers: refusal gates, citation parsing, LLM claim verification, confidence, escalation |
| `scripts/` | `explore.py` (inspect indexes), `compare_modes.py`, `calibrate_refusal.py`, `phase3_examples.py`, `make_sample_pdfs.py` |
| `tests/` | pytest suite; uses a fake provider, never real APIs |
| `docs/learning/` | Phase-by-phase teaching docs with interview Q&A |
| `docs/DECISIONS.md`, `GLOSSARY.md`, `ARCHITECTURE.md` | Decision log, terms, system diagram |

## Configuration

All settings come from environment variables or `.env` (git-ignored). Models are chosen per task; see `.env.example`. `BUDGET_USD` caps estimated LLM spend per run. Retrieval: `RETRIEVAL_MODE` (hybrid/dense/sparse), `CANDIDATES_K`, `RRF_K`, `WEIGHT_DENSE`, `WEIGHT_SPARSE`, `RERANK`, `RERANK_TOP_N`. Generation: `MIN_RERANK_SCORE` (refuse below it, default 0.0), `MIN_CONFIDENCE` (0.5), `ESCALATE_ON_UNSUPPORTED`, `GENERATION_MAX_TOKENS`. Gemini 2.5 models return 404 for new API keys; the defaults use 3.x. Prices in `src/rag/llm/pricing.py` are estimates, so verify them against vendor pricing.

## Roadmap

Phase 4 evaluation, 5 API/UI/Docker, 6 security, 7 portfolio polish. Learning docs: [phase 0](docs/learning/phase-00-setup.md), [phase 1](docs/learning/phase-01-ingestion.md), [phase 2](docs/learning/phase-02-retrieval.md), [phase 3](docs/learning/phase-03-generation.md).

Known limitations: verifier and generator are both Gemini (self-leniency risk); "The sources do not..." sentences are not verified; Gemini 3.x prices are unknown, so reported costs use a pessimistic fallback.

# Hybrid-RAG-ITSM

Retrieval-Augmented Generation over IT service management documentation, with hybrid (dense + BM25) search, reranking, cited answers, an honest "I don't know" path, and a repeatable evaluation suite.

**Status:** Phase 0 (foundation) complete. Retrieval, generation and evals are not built yet. No evaluation results exist yet, so none are quoted here.

## Setup

Requires [uv](https://docs.astral.sh/uv/). Python 3.12 is installed automatically.

```bash
uv sync
cp .env.example .env     # then add GEMINI_API_KEY and/or ANTHROPIC_API_KEY
make test                # 13 tests, no network or keys needed
make lint
```

## Layout

| Path | Purpose |
|---|---|
| `src/rag/config.py` | Typed settings; maps tasks (`generate`, `judge`, `verify`, `escalate`) to `provider:model` |
| `src/rag/llm/` | Provider interface, Gemini/Anthropic adapters, router with disk cache and budget guard |
| `tests/` | pytest suite; uses a fake provider, never real APIs |
| `docs/learning/` | Phase-by-phase teaching docs with interview Q&A |
| `docs/DECISIONS.md`, `GLOSSARY.md`, `ARCHITECTURE.md` | Decision log, terms, system diagram |

## Configuration

All settings come from environment variables or `.env` (git-ignored). Models are chosen per task; see `.env.example`. `BUDGET_USD` caps estimated LLM spend per run. Prices in `src/rag/llm/pricing.py` are estimates, so verify them against vendor pricing.

## Roadmap

Phase 1 ingestion and chunking, 2 hybrid retrieval, 3 grounded generation, 4 evaluation, 5 API/UI/Docker, 6 security, 7 portfolio polish. Start with [docs/learning/phase-00-setup.md](docs/learning/phase-00-setup.md).

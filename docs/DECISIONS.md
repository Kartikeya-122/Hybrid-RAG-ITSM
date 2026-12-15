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

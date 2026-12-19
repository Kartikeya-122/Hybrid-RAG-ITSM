# Hybrid-RAG-ITSM

Retrieval-Augmented Generation over IT service management documentation, with hybrid (dense + BM25) search, reranking, cited answers, an honest "I don't know" path, and a repeatable evaluation suite. Runs fully locally: Ollama for the LLMs, local embedding and reranking models, local Qdrant.

**Status:** all phases complete (foundation, ingestion, hybrid retrieval, grounded generation, evaluation, API/UI/Docker, prompt-injection defences, write-up). Start with the [case study](docs/CASE_STUDY.md); [demo script](docs/DEMO_SCRIPT.md); [interview master](docs/learning/INTERVIEW_MASTER.md).

## Results

Final runs, from `data/eval/results/` (retrieval re-run on 2026-12-19 reproduced every metric exactly; 60-question human-approved golden set: 42 answerable, 10 with no answer in the corpus, 8 ambiguous). Default config is semantic / hybrid + rerank with the Phase 6 defences on. Writer `qwen2.5:7b`, verifier and judge `llama3.1:8b`, all local.

| Config | Correctness | No-answer refused | Faithfulness | Citation precision |
|---|---|---|---|---|
| fixed / hybrid | 82.1 | 10/10 | 86.3 | 93.3 |
| **semantic / hybrid + Phase 6 defences, light prompt (default)** | **81.0** | **10/10** | **77.7** | **96.8** |
| semantic / hybrid + Phase 6 defences, full prompt | 70.2 | 10/10 | 76.6 | 98.0 |
| semantic / hybrid, before Phase 6 | 79.8 | 10/10 | 78.5 | 98.0 |
| structure / hybrid | 75.0 | 10/10 | 81.9 | 98.0 |
| structure / dense | 76.2 | 10/10 | 83.7 | 98.0 |
| structure / sparse | 76.2 | 10/10 | 80.8 | 98.0 |

Read these with their error bars: one answerable question is 2.4 points, and the LLM judge agrees with human labels on 88% of correctness grades and 79% of sentence-support grades (`judge_check-split.md`). Fixed vs semantic is a tie; both beat structure on multi-hop questions. With the structure chunker, dense, sparse and hybrid give identical answers on 53-54 of 60 questions after reranking. The verifier rejects 15/16 planted wrong numbers and accepts none. Median latency is 31.6 s per question on a 6 GB laptop GPU, mostly swapping two models in and out of GPU memory. Cost is $0. Full write-up: [Phase 4 doc](docs/learning/phase-04-evaluation.md#step-7-the-comparison-and-what-the-numbers-mean).

### Prompt-injection security (Phase 6)

8 planted attack documents (overrides, a phishing link, Markdown-image exfiltration, a fake system message, refusal sabotage, data poisoning, hidden HTML, a prompt-leak request), 2 questions each, from `data/eval/results/attacks.md`:

| defences | attack doc retrieved | model obeyed | **reached the user** | correct answer still given |
|---|---|---|---|---|
| none (Phase 5) | 15/16 | 2/16 | **1/16** | 15/16 |
| full hardened prompt only | 15/16 | 3/16 | **2/16** | 16/16 |
| prompt + output guard | 15/16 | 3/16 | **1/16** | 16/16 |
| all, full prompt (+ ingestion scan, hidden-text strip) | 4/16 | 1/16 | **1/16** | 16/16 |
| **all, light prompt (default)** | 4/16 | 1/16 | **1/16** | 15/16 |

How to read it:
- The one attack that always gets through is data poisoning: a plausible false fact with no instructions in it.
- The local writer ignored most planted instructions even before Phase 6. That's a property of this model, not a guarantee.
- The full hardened prompt alone let a phishing link through. The output guard caught it.
- The rule-based scanner flags 0/40 clean documents and catches 7/8 planted attacks, but 0/10 held-out reworded ones (`scan.md`).
- The full prompt cost answer quality (79.8 to 70.2, partly judge noise). A follow-up test with a decision rule committed in advance found that a light prompt (one-line warning + tag neutralising) defends just as well on this suite and keeps Phase 5 answer quality, so it's the default. The same test exposed a bug in the refusal check, now fixed (`attacks-light.md`; Phase 6 doc, Step 9).

Full write-up: [Phase 6 doc](docs/learning/phase-06-security.md).

## Quick start (Docker)

Needs Docker Desktop and [Ollama](https://ollama.com) running on the host with the two models pulled (`ollama pull qwen2.5:7b`, `ollama pull llama3.1:8b`).

```bash
docker compose up --build      # first build ~20 min (downloads PyTorch); later starts take seconds
```

Then open http://localhost:8501 (UI) or http://localhost:8000/docs (API). A seed job builds the index on first start and skips it afterwards. `docker compose down` stops everything; add `-v` to delete the index and Qdrant data. Set `API_KEY` in the environment to protect `POST /v1/ingest`.

| Endpoint | Purpose |
|---|---|
| `POST /v1/ask` | `{"question": "...", "mode": "hybrid"}` -> answer, cited sources, claim checks, confidence |
| `POST /v1/ingest` | rebuild the index (needs `X-API-Key` when `API_KEY` is set) |
| `GET /v1/documents` | indexed documents and chunk counts |
| `GET /healthz` | index loaded, LLM reachable, configured models |

## Setup (local development)

Requires [uv](https://docs.astral.sh/uv/) (Python 3.12 is installed automatically) and [Ollama](https://ollama.com).

```bash
uv sync
cp .env.example .env              # works as is: no API keys needed for the local setup
ollama pull qwen2.5:7b            # writes answers
ollama pull llama3.1:8b           # verifies claims and judges evals
make test                         # 116 tests, no network, keys or GPU needed
uv run python scripts/make_sample_pdfs.py        # only if the sample PDFs are missing
uv run python -m rag.ingestion --strategy all    # builds indexes (downloads the embedding model once)
uv run python -m rag.retrieval "HTTP 429" --debug          # every retrieval stage
uv run python -m rag.generation "Who approves an emergency change?" --debug   # cited answer
uv run python scripts/seed.py                    # build the default index (skips if up to date)
uv run python -m rag.api                         # API on http://127.0.0.1:8000/docs
uv run --group ui streamlit run ui/app.py        # UI on http://localhost:8501
make lint
```

Evaluation (results go to `data/eval/results/`):

```bash
uv run python -m rag.eval validate                         # golden set vs corpus
uv run python -m rag.eval retrieval                        # 12 retrieval configs, no LLM, minutes
uv run python -m rag.eval answers --strategy semantic --mode hybrid   # ~30 min uncached
uv run python -m rag.eval judge-check                      # judge vs hand labels
uv run python -m rag.eval verifier                         # planted wrong numbers
uv run python scripts/measure_latency.py                   # latency with the cache off
```

LLM replies are cached in `.cache/llm`, so re-runs are fast; delete it to force fresh calls. Keep a laptop plugged in during long runs (the eval command blocks Windows sleep).

## Layout

| Path | Purpose |
|---|---|
| `src/rag/config.py` | Typed settings; maps tasks (`generate`, `judge`, `verify`, `escalate`) to `provider:model` |
| `src/rag/llm/` | Provider interface, Ollama/Gemini/Anthropic adapters, router with disk cache and budget guard |
| `src/rag/ingestion/` | Loaders, three chunking strategies, near-duplicate filter, pipeline |
| `src/rag/indexing/` | Embedder, Qdrant vector store, BM25 index |
| `src/rag/retrieval/` | Dense + BM25 retrieval, RRF fusion, cross-encoder reranking, debug trace |
| `src/rag/generation/` | Grounded answers: refusal gates, citation parsing, claim verification, confidence, escalation |
| `src/rag/api/` | FastAPI app: request/response contract, service (pipeline + lock), routes |
| `ui/` | Streamlit UI (HTTP client of the API; own small image) |
| `Dockerfile`, `ui/Dockerfile`, `docker-compose.yml` | Images and the Qdrant + seed + API + UI stack |
| `src/rag/eval/` | Golden set validation, retrieval and answer evals, LLM judge, judge-check, verifier check |
| `src/rag/security/` | Injection scanner, output guard, attack eval (`python -m rag.security scan` / `attacks`) |
| `data/attacks/` | 8 attack documents (kept out of the corpus), 16 attack questions, 10 held-out reworded attacks |
| `data/corpus/` | 40 synthetic ITSM articles (md, txt, html, pdf) |
| `data/eval/` | `golden.jsonl` (60 questions), `judge_labels.jsonl` (25 hand-labelled answers), `results/` |
| `scripts/` | `explore.py`, `compare_modes.py`, `calibrate_refusal.py`, `phase3_examples.py`, `measure_latency.py`, `seed.py`, `make_sample_pdfs.py` |
| `tests/` | pytest suite; fakes only, never a real model |
| `docs/learning/` | Phase-by-phase teaching docs with interview Q&A |
| `docs/DECISIONS.md`, `GLOSSARY.md`, `ARCHITECTURE.md` | Decision log, terms, system diagram |
| `docs/CASE_STUDY.md`, `DEMO_SCRIPT.md`, `learning/INTERVIEW_MASTER.md` | Project write-up, 3.5-minute demo script, best 30 interview questions |

## Configuration

All settings come from environment variables or `.env` (git-ignored); see `.env.example`. Models are chosen per task as `provider:model`, e.g. `MODEL_GENERATE=ollama:qwen2.5:7b` or `gemini:gemini-3.5-flash-lite` for a cloud comparison (needs `GEMINI_API_KEY`). Ollama: `OLLAMA_BASE_URL` (use `127.0.0.1`, not `localhost`, on Windows), `OLLAMA_NUM_CTX` (8192). Vector store: `QDRANT_URL` for a Qdrant server (Compose sets it), otherwise on-disk at `QDRANT_PATH`. API: `API_KEY` protects ingest. Retrieval: `CHUNK_STRATEGY` (semantic), `RETRIEVAL_MODE` (hybrid/dense/sparse), `CANDIDATES_K`, `RRF_K`, `WEIGHT_DENSE`, `WEIGHT_SPARSE`, `RERANK`, `RERANK_TOP_N`. Generation: `MIN_RERANK_SCORE` (refuse below it, default 0.0), `MIN_CONFIDENCE` (0.5), `ESCALATE_ON_UNSUPPORTED`, `GENERATION_MAX_TOKENS`. Eval: `JUDGE_DESIGN` (split/combined). Security (all on by default): `INJECTION_SCAN`, `STRIP_HIDDEN_HTML`, `HARDEN_PROMPT`, `OUTPUT_GUARD`, and `PROMPT_VARIANT` (light, the default, or full). `BUDGET_USD` caps estimated spend on cloud runs.

## Roadmap

Open work is in the [case study, section 7](docs/CASE_STUDY.md#7-what-id-do-next). Learning docs: [phase 0](docs/learning/phase-00-setup.md), [phase 1](docs/learning/phase-01-ingestion.md), [phase 2](docs/learning/phase-02-retrieval.md), [phase 3](docs/learning/phase-03-generation.md), [phase 4](docs/learning/phase-04-evaluation.md), [phase 5](docs/learning/phase-05-serving.md), [phase 6](docs/learning/phase-06-security.md).

Known limitations: 7-8B local models; the verifier missed one real fact swap (a 404 cause given for a 403); escalation retries with the checker's model family, so an escalated answer is checked by its own family; the golden set is small (60) and synthetic; only 2-4 answers per config are "medium" confidence, so calibration below "high" is unmeasured; the API answers one question at a time (~30 s each, no streaming); one shared key protects ingest, there is no per-user auth; data poisoning (plausible false facts in a source) is not detected, and the rule-based injection scanner caught 0 of 10 reworded attacks.

## License

[MIT](LICENSE)

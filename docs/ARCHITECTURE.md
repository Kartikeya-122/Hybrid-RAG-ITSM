# Architecture

Updated as the system grows. Currently: Phases 0-6 (foundation, ingestion/indexing, hybrid retrieval, grounded generation, evaluation, serving, prompt-injection defences). Phase 6 layers are marked L1-L3. All models run locally by default.

```mermaid
flowchart TD
    ENV[".env / environment"] --> CFG["config.Settings<br/>task to model routing"]
    CFG --> ROUTER["llm.LLMRouter<br/>cache + budget guard"]
    ROUTER --> OLL["OllamaProvider (default)<br/>qwen2.5:7b, llama3.1:8b"]
    ROUTER --> GEM["GeminiProvider (optional)"]
    ROUTER --> ANT["AnthropicProvider (optional)"]
    ROUTER -.-> FAKE["FakeProvider (tests)"]

    subgraph ingest [Phase 1: ingestion, built]
        CORP["data/corpus<br/>md, txt, html, pdf"] --> LOAD["loaders<br/>Document + Sections<br/>L1: hidden HTML dropped"]
        LOAD --> SCAN{"L1: injection scan<br/>(rules)"}
        SCAN -- flagged --> QUAR["quarantined<br/>listed in ingest report"]
        SCAN -- clean --> CHUNK["chunking<br/>fixed / structure / semantic"]
        CHUNK --> EMB["embedder<br/>bge-small, local"]
        EMB --> DEDUP["near-duplicate filter"]
        DEDUP --> JSONL["chunks.jsonl<br/>source of truth"]
        DEDUP --> QD[("Qdrant<br/>dense index")]
        JSONL --> BM[("BM25 index<br/>sparse")]
    end

    subgraph retrieval [Phase 2: retrieval, built]
        Q["question"] --> DENSE["dense top 20<br/>cosine"]
        Q --> SPARSE["BM25 top 20"]
        DENSE --> RRF["RRF fusion<br/>k=60, weights"]
        SPARSE --> RRF
        RRF --> RR["cross-encoder rerank<br/>20 to 5"]
        RR --> TOP["top 5 chunks + stage trace"]
    end
    QD --> DENSE
    BM --> SPARSE

    subgraph generation [Phase 3: grounded generation, built]
        G1{"gate 1<br/>top rerank >= 0?"}
        G1 -- no --> IDK["I don't know<br/>+ refusal reason"]
        G1 -- yes --> GEN["generate<br/>numbered sources, cite every sentence<br/>L2: tags neutralised + untrusted-data warning<br/>(longer rules optional: PROMPT_VARIANT)"]
        GEN -- INSUFFICIENT_CONTEXT --> IDK
        GEN --> CIT["parse claims + citations<br/>(code, free)"]
        CIT --> VER["verify claims<br/>(LLM, fails closed)"]
        VER -- claim failed --> ESC["retry once with<br/>escalate model"]
        ESC --> CONF
        VER --> GUARD["L3: output guard<br/>drop links, Markdown, HTML,<br/>refusal word, prompt text"]
        GUARD --> CONF["confidence<br/>retrieval / support / coverage"]
        CONF --> G2{"gate 2<br/>supported claim<br/>and conf >= 0.5?"}
        G2 -- no --> IDK
        G2 -- yes --> ANS["answer: supported sentences<br/>+ cited sources + confidence"]
    end
    TOP --> G1
    GEN -.uses.-> ROUTER
    VER -.uses.-> ROUTER

    subgraph evaluation [Phase 4: evaluation, built]
        GOLD["golden.jsonl<br/>60 human-approved questions"] --> REV["retrieval eval<br/>recall@k, complete@k, MRR"]
        GOLD --> AEV["answer eval<br/>outcome, citations (code)"]
        AEV --> JUDGE["LLM judge, split<br/>correctness | faithfulness"]
        LAB["judge_labels.jsonl<br/>25 hand-labelled"] --> JC["judge-check<br/>agreement, lenient vs harsh"]
        JUDGE -.checked by.-> JC
        VC["verifier check<br/>planted wrong numbers"]
    end
    TOP --> REV
    ANS --> AEV
    IDK --> AEV
    JUDGE -.uses.-> ROUTER

    subgraph serving [Phase 5: serving, built - docker compose]
        UI["Streamlit UI container<br/>citations, sources, confidence, mode toggle<br/>L3: Markdown in answers escaped"] -- HTTP --> API["FastAPI container<br/>/v1/ask /v1/ingest /v1/documents /healthz"]
        SEED["seed job<br/>builds index once, idempotent"] --> QS[("Qdrant server<br/>container")]
        API --> QS
    end
    API -- "lock + worker thread" --> G1
    ANS --> API
    IDK --> API
    API -. "host.docker.internal" .-> OLLHOST["Ollama on the host GPU"]

    subgraph security [Phase 6: attack eval, built]
        ATK["data/attacks<br/>8 attack docs, 16 questions"] --> AIDX["throw-away index<br/>corpus + attacks"]
        AIDX --> AEVAL["5 defence configs<br/>exposed / obeyed / succeeded / helpful"]
    end
    AEVAL -.runs.-> G1
```

## Layers
- **config**: single source of settings; maps tasks to `provider:model`.
- **llm**: provider interface, adapters, router (cache, budget).
- Everything later depends on the `llm` interface, never on a vendor SDK.

- **ingestion**: loaders normalise formats to `Document`; chunkers produce `Chunk`; the pipeline embeds, deduplicates, and writes both indexes from one chunk list.
- **indexing**: embedder (local model behind an interface), Qdrant vector store, BM25 index.
- **retrieval**: `HybridRetriever` runs dense and/or sparse search, fuses with RRF, reranks with a cross-encoder, and records every stage in a trace (debug mode, future UI). Modes: hybrid, dense, sparse.
- **generation**: `Answerer` gates on retrieval strength, generates a cited answer, checks citations in code, verifies claims with a second LLM call, optionally escalates, scores confidence, and returns either a supported answer or a refusal with a reason. Depends on the retriever through a one-method protocol and on the LLM only through the router.
- **eval**: validates the golden set against the corpus, measures retrieval with evidence quotes (works for any chunker), runs the pipeline on every question, classifies outcomes and checks citations in code, and grades correctness and faithfulness with a local LLM judge. Two meta-checks keep the graders honest: judge agreement with hand labels, and the verifier against planted errors.
- **api**: `RagService` loads the pipeline once at start-up and runs questions and ingests in a worker thread behind one lock; `create_app` exposes a validated, versioned contract (OpenAPI at `/docs`) and accepts a fake service in tests.
- **ui**: a Streamlit HTTP client of the API, packaged separately.
- **deployment**: Compose runs Qdrant (server), a one-shot idempotent seed job, the API and the UI; Ollama runs on the host.
- **security**: the ingestion scanner (rules, whole-document quarantine), the output guard (per-sentence checks after verification), and the attack eval, which builds a throw-away index from corpus plus attack documents through the production ingestion path and runs every defence configuration. Each defence is a setting (`INJECTION_SCAN`, `STRIP_HIDDEN_HTML`, `HARDEN_PROMPT`, `OUTPUT_GUARD`), all on by default, plus `PROMPT_VARIANT` (light by default, full adds the longer rules).

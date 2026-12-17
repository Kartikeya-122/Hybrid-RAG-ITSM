# Architecture

Updated as the system grows. Currently: Phases 0-2 (foundation, ingestion/indexing, hybrid retrieval). Dashed boxes are planned.

```mermaid
flowchart TD
    ENV[".env / environment"] --> CFG["config.Settings<br/>task to model routing"]
    CFG --> ROUTER["llm.LLMRouter<br/>cache + budget guard"]
    ROUTER --> GEM["GeminiProvider"]
    ROUTER --> ANT["AnthropicProvider"]
    ROUTER -.-> FAKE["FakeProvider (tests)"]

    subgraph ingest [Phase 1: ingestion, built]
        CORP["data/corpus<br/>md, txt, html, pdf"] --> LOAD["loaders<br/>Document + Sections"]
        LOAD --> CHUNK["chunking<br/>fixed / structure / semantic"]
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
        G1 -- yes --> GEN["generate<br/>numbered sources, cite every sentence"]
        GEN -- INSUFFICIENT_CONTEXT --> IDK
        GEN --> CIT["parse claims + citations<br/>(code, free)"]
        CIT --> VER["verify claims<br/>(LLM, fails closed)"]
        VER -- claim failed --> ESC["retry once with<br/>escalate model"]
        ESC --> CONF
        VER --> CONF["confidence<br/>retrieval / support / coverage"]
        CONF --> G2{"gate 2<br/>supported claim<br/>and conf >= 0.5?"}
        G2 -- no --> IDK
        G2 -- yes --> ANS["answer: supported sentences<br/>+ cited sources + confidence"]
    end
    TOP --> G1
    GEN -.uses.-> ROUTER
    VER -.uses.-> ROUTER

    subgraph planned [Planned phases]
        API["FastAPI + Streamlit (P5)"]:::p
        EVAL["Eval suite (P4)"]:::p
    end
    ANS --> API
    IDK --> API
    classDef p stroke-dasharray: 5 5;
```

## Layers
- **config**: single source of settings; maps tasks to `provider:model`.
- **llm**: provider interface, adapters, router (cache, budget).
- Everything later depends on the `llm` interface, never on a vendor SDK.

- **ingestion**: loaders normalise formats to `Document`; chunkers produce `Chunk`; the pipeline embeds, deduplicates, and writes both indexes from one chunk list.
- **indexing**: embedder (local model behind an interface), Qdrant vector store, BM25 index.
- **retrieval**: `HybridRetriever` runs dense and/or sparse search, fuses with RRF, reranks with a cross-encoder, and records every stage in a trace (debug mode, future UI). Modes: hybrid, dense, sparse.
- **generation**: `Answerer` gates on retrieval strength, generates a cited answer, checks citations in code, verifies claims with a second LLM call, optionally escalates, scores confidence, and returns either a supported answer or a refusal with a reason. Depends on the retriever through a one-method protocol and on the LLM only through the router.

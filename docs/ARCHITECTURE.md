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

    subgraph planned [Planned phases]
        GEN["Grounded generation + citations (P3)"]:::p
        GEN --> API["FastAPI + Streamlit (P5)"]:::p
        EVAL["Eval suite (P4)"]:::p
    end
    TOP --> GEN
    GEN -.uses.-> ROUTER
    classDef p stroke-dasharray: 5 5;
```

## Layers
- **config**: single source of settings; maps tasks to `provider:model`.
- **llm**: provider interface, adapters, router (cache, budget).
- Everything later depends on the `llm` interface, never on a vendor SDK.

- **ingestion**: loaders normalise formats to `Document`; chunkers produce `Chunk`; the pipeline embeds, deduplicates, and writes both indexes from one chunk list.
- **indexing**: embedder (local model behind an interface), Qdrant vector store, BM25 index.
- **retrieval**: `HybridRetriever` runs dense and/or sparse search, fuses with RRF, reranks with a cross-encoder, and records every stage in a trace (debug mode, future UI). Modes: hybrid, dense, sparse.

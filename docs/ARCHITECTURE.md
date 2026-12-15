# Architecture

Updated as the system grows. Currently: Phases 0-1 (foundation, ingestion and indexing). Dashed boxes are planned.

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

    subgraph planned [Planned phases]
        QD --> RET["Hybrid retrieval, RRF, rerank (P2)"]:::p
        RET --> GEN["Grounded generation + citations (P3)"]:::p
        GEN --> API["FastAPI + Streamlit (P5)"]:::p
        EVAL["Eval suite (P4)"]:::p
    end
        BM --> RET
    GEN -.uses.-> ROUTER
    classDef p stroke-dasharray: 5 5;
```

## Layers
- **config**: single source of settings; maps tasks to `provider:model`.
- **llm**: provider interface, adapters, router (cache, budget).
- Everything later depends on the `llm` interface, never on a vendor SDK.

- **ingestion**: loaders normalise formats to `Document`; chunkers produce `Chunk`; the pipeline embeds, deduplicates, and writes both indexes from one chunk list.
- **indexing**: embedder (local model behind an interface), Qdrant vector store, BM25 index.

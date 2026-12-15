# Architecture

Updated as the system grows. Currently: Phase 0 (foundation only). Dashed boxes are planned.

```mermaid
flowchart TD
    ENV[".env / environment"] --> CFG["config.Settings<br/>task to model routing"]
    CFG --> ROUTER["llm.LLMRouter<br/>cache + budget guard"]
    ROUTER --> GEM["GeminiProvider"]
    ROUTER --> ANT["AnthropicProvider"]
    ROUTER -.-> FAKE["FakeProvider (tests)"]

    subgraph planned [Planned phases]
        ING["Ingestion + chunking (P1)"]:::p --> IDX["Vector + BM25 index (P1)"]:::p
        IDX --> RET["Hybrid retrieval, RRF, rerank (P2)"]:::p
        RET --> GEN["Grounded generation + citations (P3)"]:::p
        GEN --> API["FastAPI + Streamlit (P5)"]:::p
        EVAL["Eval suite (P4)"]:::p
    end
    GEN -.uses.-> ROUTER
    classDef p stroke-dasharray: 5 5;
```

## Layers
- **config**: single source of settings; maps tasks to `provider:model`.
- **llm**: provider interface, adapters, router (cache, budget).
- Everything later depends on the `llm` interface, never on a vendor SDK.

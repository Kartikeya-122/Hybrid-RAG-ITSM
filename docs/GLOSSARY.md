# Glossary

Terms are added as they are taught. Each links to the phase doc where it's explained.

| Term | Definition | Taught in |
|---|---|---|
| Adapter pattern | A wrapper that converts one interface (a vendor SDK) into the one your code expects. | [Phase 0, Step 3](learning/phase-00-setup.md#step-3-the-llm-provider-interface) |
| Budget guard | Code that stops LLM calls once estimated spend crosses a limit. | [Phase 0, Step 4](learning/phase-00-setup.md#step-4-router-response-cache-and-budget-guard) |
| Cache key | A hash of every input that affects an output; same key means a reusable result. | [Phase 0, Step 4](learning/phase-00-setup.md#step-4-router-response-cache-and-budget-guard) |
| Fail fast | Detect bad configuration at startup rather than mid-run. | [Phase 0, Step 2](learning/phase-00-setup.md#step-2-typed-configuration-and-secrets) |
| Fake / test double | A deterministic stand-in implementing the same interface as a real dependency. | [Phase 0, Step 5](learning/phase-00-setup.md#step-5-logging-and-testing-without-a-paid-llm) |
| Lockfile | File recording exact versions of all dependencies for reproducible installs. | [Phase 0, Step 1](learning/phase-00-setup.md#step-1-repository-structure-and-tooling) |
| Task routing | Choosing the model by job (generate, judge, verify) via config rather than in code. | [Phase 0, Step 2](learning/phase-00-setup.md#step-2-typed-configuration-and-secrets) |
| Temperature | Sampling randomness of an LLM; 0 is most repeatable. | [Phase 0, Step 3](learning/phase-00-setup.md#step-3-the-llm-provider-interface) |
| ANN (approximate nearest neighbour) | Search that finds vectors very close to a query without comparing all of them, trading a little recall for speed. | [Phase 1](learning/phase-01-ingestion.md#step-7-the-vector-database) |
| BM25 | Keyword ranking function: rewards rare query terms, saturates term frequency, normalises for chunk length. | [Phase 1](learning/phase-01-ingestion.md#step-8-the-bm25-keyword-index-and-tokenization) |
| Chunk | The unit of text we embed, index, retrieve and cite. | [Phase 1](learning/phase-01-ingestion.md#step-3-chunking-strategy-1-fixed-size-with-overlap) |
| Chunk overlap | Words repeated between neighbouring chunks so boundary facts stay whole in at least one chunk. | [Phase 1](learning/phase-01-ingestion.md#step-3-chunking-strategy-1-fixed-size-with-overlap) |
| Cosine similarity | Angle-based similarity of two vectors, ignoring length; equals dot product for unit vectors. | [Phase 1](learning/phase-01-ingestion.md#step-6-embeddings-and-vector-similarity) |
| Dense retrieval | Search by embedding similarity (meaning). | [Phase 1](learning/phase-01-ingestion.md#step-6-embeddings-and-vector-similarity) |
| Dot product | Sum of component-wise products; grows with vector length. | [Phase 1](learning/phase-01-ingestion.md#step-6-embeddings-and-vector-similarity) |
| Embedding | A fixed-length vector representing the meaning of text. | [Phase 1](learning/phase-01-ingestion.md#step-6-embeddings-and-vector-similarity) |
| HNSW | Layered neighbour-graph index used for fast approximate nearest neighbour search. | [Phase 1](learning/phase-01-ingestion.md#step-7-the-vector-database) |
| L2 normalisation | Scaling a vector to length 1. | [Phase 1](learning/phase-01-ingestion.md#step-6-embeddings-and-vector-similarity) |
| Near-duplicate | A chunk almost identical to another; removed before indexing. | [Phase 1](learning/phase-01-ingestion.md#step-9-near-duplicate-detection) |
| Semantic chunking | Splitting where adjacent sentences' embeddings diverge (a topic shift). | [Phase 1](learning/phase-01-ingestion.md#step-5-chunking-strategy-3-semantic) |
| Sparse retrieval | Search by exact term matching (e.g. BM25). | [Phase 1](learning/phase-01-ingestion.md#step-8-the-bm25-keyword-index-and-tokenization) |
| Structure-aware chunking | Splitting by the document's own headings, with size guards. | [Phase 1](learning/phase-01-ingestion.md#step-4-chunking-strategy-2-structure-aware) |
| Token | Sub-word unit models read; chunk and context limits are measured in tokens. | [Phase 1](learning/phase-01-ingestion.md#step-3-chunking-strategy-1-fixed-size-with-overlap) |
| Vector database | A store that persists vectors with metadata and answers nearest-neighbour queries. | [Phase 1](learning/phase-01-ingestion.md#step-7-the-vector-database) |
| Bi-encoder | Model that embeds query and document separately; fast, precomputable. | [Phase 2](learning/phase-02-retrieval.md#step-5-cross-encoder-reranking) |
| Cross-encoder | Model that reads query and document together to score relevance; accurate, slow. | [Phase 2](learning/phase-02-retrieval.md#step-5-cross-encoder-reranking) |
| Hybrid search | Combining dense and sparse retrieval results. | [Phase 2](learning/phase-02-retrieval.md#step-3-why-dense-and-sparse-fail-differently) |
| IDF (inverse document frequency) | Weight that makes rare terms count more than common ones. | [Phase 2](learning/phase-02-retrieval.md#step-2-sparse-retrieval-tf-idf-and-bm25-from-first-principles) |
| MRR (mean reciprocal rank) | Average of 1/rank of the first relevant result over queries. | [Phase 2](learning/phase-02-retrieval.md#step-7-precision-recall-and-choosing-k) |
| Precision@k | Share of the top k results that are relevant. | [Phase 2](learning/phase-02-retrieval.md#step-7-precision-recall-and-choosing-k) |
| Recall@k | Share of all relevant items that appear in the top k. | [Phase 2](learning/phase-02-retrieval.md#step-7-precision-recall-and-choosing-k) |
| Reranking | Re-ordering a short candidate list with a more accurate, slower model. | [Phase 2](learning/phase-02-retrieval.md#step-5-cross-encoder-reranking) |
| Retrieve-then-rerank | Cheap high-recall stage followed by expensive high-precision stage. | [Phase 2](learning/phase-02-retrieval.md#step-5-cross-encoder-reranking) |
| RRF (reciprocal rank fusion) | Merges ranked lists by summing w/(k + rank) per list. | [Phase 2](learning/phase-02-retrieval.md#step-4-reciprocal-rank-fusion) |
| Term-frequency saturation | BM25 property: repeated terms add less and less (controlled by k1). | [Phase 2](learning/phase-02-retrieval.md#step-2-sparse-retrieval-tf-idf-and-bm25-from-first-principles) |
| TF-IDF | Term frequency times inverse document frequency; BM25's simpler ancestor. | [Phase 2](learning/phase-02-retrieval.md#step-2-sparse-retrieval-tf-idf-and-bm25-from-first-principles) |

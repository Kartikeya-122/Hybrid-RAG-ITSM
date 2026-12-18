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
| Calibration | Whether a confidence score matches reality: answers scored ~0.8 should be right ~80% of the time. | [Phase 3](learning/phase-03-generation.md#step-5-the-confidence-score) |
| Citation verification | Checking that the source a sentence cites actually supports it, not just that the citation exists. | [Phase 3](learning/phase-03-generation.md#step-4-verifying-claims-with-an-llm) |
| Claim | One sentence of a generated answer, checked on its own with its own citations. | [Phase 3](learning/phase-03-generation.md#step-3-parsing-citations-the-deterministic-check) |
| Fail closed | When a safety check breaks, become more cautious (e.g. treat claims as unsupported), never less. | [Phase 3](learning/phase-03-generation.md#step-4-verifying-claims-with-an-llm) |
| Faithfulness | Whether an answer says only what its sources say; different from being true in the world. | [Phase 3](learning/phase-03-generation.md#step-4-verifying-claims-with-an-llm) |
| Gap statement | A "The sources do not..." sentence admitting what the sources don't cover; needs no citation. | [Phase 3](learning/phase-03-generation.md#step-3-parsing-citations-the-deterministic-check) |
| Grounded generation | The model answers only from supplied passages, not from memorised knowledge. | [Phase 3](learning/phase-03-generation.md#step-1-the-grounded-prompt-an-answer-contract) |
| Hallucination | A statement presented as fact that the sources do not support. | [Phase 3](learning/phase-03-generation.md#step-1-the-grounded-prompt-an-answer-contract) |
| Logit | An unbounded model score; sigmoid maps it to 0-1. The cross-encoder outputs logits. | [Phase 3](learning/phase-03-generation.md#step-2-gate-1-refusing-before-spending-money) |
| Model cascade | Try a cheap model first; escalate to a stronger one only when a check fails. | [Phase 3](learning/phase-03-generation.md#step-6-refusal-paths-escalation-and-failures) |
| Refusal gate | A check that answers "I don't know" instead of continuing, e.g. top rerank score below a threshold. | [Phase 3](learning/phase-03-generation.md#step-2-gate-1-refusing-before-spending-money) |
| Self-leniency | A model (or model family) judging its own kind of output too kindly. | [Phase 3](learning/phase-03-generation.md#step-4-verifying-claims-with-an-llm) |
| Thinking tokens | Hidden reasoning tokens some models generate before answering; billed as output. | [Phase 3](learning/phase-03-generation.md#step-7-running-against-a-real-api-model-ids-and-cost) |
| Calibration | Whether a confidence label matches how often answers with that label are actually right. | [Phase 4](learning/phase-04-evaluation.md#step-4-answer-metrics-and-what-each-one-cannot-tell-you) |
| Complete@k | Whether *all* of a question's evidence is in the top k results; what multi-hop questions need. | [Phase 4](learning/phase-04-evaluation.md#step-3-retrieval-metrics-measured-without-any-llm) |
| Confound | A second difference between two setups that could explain the result (e.g. fixed chunks also send more text). | [Phase 4](learning/phase-04-evaluation.md#step-3-retrieval-metrics-measured-without-any-llm) |
| Correctness | Whether an answer contains the reference answer's key facts without contradicting them. | [Phase 4](learning/phase-04-evaluation.md#step-4-answer-metrics-and-what-each-one-cannot-tell-you) |
| Evidence quote | A short verbatim passage from a source that marks a chunk as relevant to a golden question. | [Phase 4](learning/phase-04-evaluation.md#step-2-the-golden-set-and-why-a-human-must-approve-it) |
| Faithfulness | Share of an answer's sentences that the cited passages actually support. | [Phase 4](learning/phase-04-evaluation.md#step-4-answer-metrics-and-what-each-one-cannot-tell-you) |
| False refusal | Saying "I don't know" to a question the corpus does answer; scored as 0 correctness. | [Phase 4](learning/phase-04-evaluation.md#step-4-answer-metrics-and-what-each-one-cannot-tell-you) |
| Fault injection | Deliberately planting errors to test whether a safety check catches them. | [Phase 4](learning/phase-04-evaluation.md#step-6-testing-the-verifier-with-planted-errors) |
| Golden set | A human-approved list of test questions with reference answers; the ruler for every score. | [Phase 4](learning/phase-04-evaluation.md#step-2-the-golden-set-and-why-a-human-must-approve-it) |
| Judge agreement | How often an LLM judge's grades match human labels on the same answers. | [Phase 4](learning/phase-04-evaluation.md#step-5-llm-as-judge-and-checking-the-judge) |
| Lenient / harsh error | A judge passing an unsupported sentence (lenient) or failing a supported one (harsh). | [Phase 4](learning/phase-04-evaluation.md#step-5-llm-as-judge-and-checking-the-judge) |
| LLM-as-judge | Using an LLM to grade outputs where exact matching cannot work. | [Phase 4](learning/phase-04-evaluation.md#step-5-llm-as-judge-and-checking-the-judge) |
| MRR | Mean reciprocal rank: the average of 1 / rank of the first relevant result. | [Phase 4](learning/phase-04-evaluation.md#step-3-retrieval-metrics-measured-without-any-llm) |
| Offline / online evaluation | Testing on a fixed labelled set before release vs measuring real usage after. | [Phase 4](learning/phase-04-evaluation.md#step-1-why-evaluation-is-the-core-of-ai-engineering) |
| Paired comparison | Comparing two configs question by question instead of only by their averages. | [Phase 4](learning/phase-04-evaluation.md#step-7-the-comparison-and-what-the-numbers-mean) |
| Recall@k | Share of a question's evidence found in the top k results. | [Phase 4](learning/phase-04-evaluation.md#step-3-retrieval-metrics-measured-without-any-llm) |
| Selection bias | Choosing test examples in a way that favours one answer, e.g. picking a judge's failures to test its replacement. | [Phase 4](learning/phase-04-evaluation.md#step-5-llm-as-judge-and-checking-the-judge) |
| Model swap | Unloading one local model from GPU memory and loading another; about 13 s on this laptop. | [Phase 4](learning/phase-04-evaluation.md#step-8-going-local-and-the-operational-lessons) |
| API contract | The request and response shapes an API promises clients; kept separate from internal models. | [Phase 5](learning/phase-05-serving.md#step-1-the-api-contract-validated-at-the-door) |
| BuildKit cache mount | A build-time cache folder (`RUN --mount=type=cache`) that speeds up rebuilds but is never stored in the image. | [Phase 5](learning/phase-05-serving.md#step-6-containers-images-and-layers) |
| Container / image | An image is a read-only layered package; a container is a running instance of it. | [Phase 5](learning/phase-05-serving.md#step-6-containers-images-and-layers) |
| Dependency injection | Passing a component in (e.g. the pipeline service) instead of creating it inside, so tests can pass a fake. | [Phase 5](learning/phase-05-serving.md#step-3-start-up-dependency-injection-and-testing-the-http-layer) |
| Event loop | The single thread an async server uses to switch between waiting requests; blocking it stalls them all. | [Phase 5](learning/phase-05-serving.md#step-2-async-the-event-loop-and-slow-work) |
| Health check | An endpoint or command reporting whether a service is ready; Compose waits on it before starting dependents. | [Phase 5](learning/phase-05-serving.md#step-7-compose-start-up-order-and-reproducibility) |
| Idempotent | Safe to run repeatedly with the same result, e.g. a seed job that skips an up-to-date index. | [Phase 5](learning/phase-05-serving.md#step-7-compose-start-up-order-and-reproducibility) |
| Image layer | A cached snapshot produced by one Dockerfile step; a change rebuilds it and every later layer. | [Phase 5](learning/phase-05-serving.md#step-6-containers-images-and-layers) |
| Invariant | A condition that must always hold (e.g. vector points = chunks); worth checking in code. | [Phase 5](learning/phase-05-serving.md#step-8-two-hidden-bugs-that-serving-exposed) |
| Lifespan | Code that runs once when an app starts and stops, used to load models and close resources. | [Phase 5](learning/phase-05-serving.md#step-3-start-up-dependency-injection-and-testing-the-http-layer) |
| Timing attack | Recovering a secret by measuring how long comparisons take; prevented with constant-time comparison. | [Phase 5](learning/phase-05-serving.md#step-4-security-basics-for-the-service) |
| Validation at the boundary | Checking all external input once where it enters, so inner code can trust it. | [Phase 5](learning/phase-05-serving.md#step-1-the-api-contract-validated-at-the-door) |
| Prompt injection | Text that makes a model follow an attacker's instructions instead of the developer's. | [Phase 6](learning/phase-06-security.md#step-1-prompt-injection-and-why-rag-is-exposed-to-it) |
| Direct / indirect injection | Direct: the user types the attack. Indirect: it sits in content the system reads, and an innocent user triggers it. | [Phase 6](learning/phase-06-security.md#step-1-prompt-injection-and-why-rag-is-exposed-to-it) |
| Data poisoning | Planting false information (not instructions) in sources the system trusts. | [Phase 6](learning/phase-06-security.md#step-4-the-baseline-what-happened-before-any-phase-6-defence) |
| Threat model | A written statement of what is protected, from whom, what the attacker can do and what is out of scope. | [Phase 6](learning/phase-06-security.md#step-2-threat-model-and-the-attack-suite) |
| Canary string | A unique made-up string planted in an attack so that seeing it proves where text came from. | [Phase 6](learning/phase-06-security.md#step-3-measuring-an-attack-exposed-obeyed-succeeded-helpful) |
| Tag breakout | Data that closes the delimiter around it (e.g. a planted `</source>`) and becomes prompt structure. | [Phase 6](learning/phase-06-security.md#step-2-threat-model-and-the-attack-suite) |
| Spotlighting / delimiting | Marking untrusted text clearly and telling the model it is data; cheap but relies on the model. | [Phase 6](learning/phase-06-security.md#step-6-layer-2-hardening-the-prompt-and-how-it-backfired-once) |
| Sandwich defence | Restating the rules after the untrusted data, because models weigh the end of a prompt heavily. | [Phase 6](learning/phase-06-security.md#step-6-layer-2-hardening-the-prompt-and-how-it-backfired-once) |
| Quarantine | Keeping a suspicious document out of the index and listing it for review. | [Phase 6](learning/phase-06-security.md#step-5-layer-1-scanning-documents-at-ingestion-and-dropping-hidden-text) |
| Hold-out test (for rules) | Testing a filter on examples written after it and never used to tune it. | [Phase 6](learning/phase-06-security.md#step-5-layer-1-scanning-documents-at-ingestion-and-dropping-hidden-text) |
| Markdown image exfiltration | Leaking data through an image URL that the browser fetches automatically when an answer is rendered. | [Phase 6](learning/phase-06-security.md#step-7-layer-3-output-checks-that-assume-the-model-was-fooled) |
| Assume breach | Designing each layer as if the ones before it failed. | [Phase 6](learning/phase-06-security.md#step-7-layer-3-output-checks-that-assume-the-model-was-fooled) |
| Defence in depth | Several independent layers, each catching some of what the others miss. | [Phase 6](learning/phase-06-security.md#step-8-results-after-the-cost-to-normal-answers-and-what-remains-unsolved) |

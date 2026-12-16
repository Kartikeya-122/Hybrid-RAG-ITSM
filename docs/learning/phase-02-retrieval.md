# Phase 2: Hybrid Retrieval

Goal: given a question, return the 5 chunks most likely to contain the answer. Phase 1 built two indexes; this phase queries both, fuses the results, and reranks.

```
query --> dense (Qdrant, top 20) --\
                                    +--> RRF fusion (top 20) --> cross-encoder rerank --> top 5
query --> sparse (BM25, top 20) ---/
```

Code: `src/rag/retrieval/` (`retriever.py`, `fusion.py`, `reranker.py`, `models.py`, `debug.py`). Run with `python -m rag.retrieval "question" --debug`. Compare modes with `scripts/compare_modes.py`.

All outputs below are real runs on the `structure` index (120 chunks). The hand-computed BM25 and RRF numbers are checked by `tests/test_retrieval.py`, so if the code and this document ever disagree, a test fails.

---

## Step 1: Dense retrieval

**1. What we are doing**

Embed the question with the same model used for chunks (`bge-small-en-v1.5`, with its query prefix) and ask Qdrant for the 20 nearest chunk vectors by cosine similarity.

**2. The approach and why we chose it**

We fetch `candidates_k = 20`, not 5. Each retriever's job here is *recall*: get the right chunk somewhere into the candidate pool. Ordering is fixed later by fusion and reranking. Fetching 20 costs almost nothing (about 37 ms including embedding the query).

**3. The principles behind the approach**

This is a **bi-encoder**: question and chunk are encoded *separately* into vectors, and relevance is approximated by vector closeness. Because chunk vectors are computed once at ingest time, a query costs only one embedding plus a nearest-neighbour lookup, which is why dense search scales to millions of documents.

**4. The topic, taught properly**

Analogy: every chunk has a pin on a map; the question gets a pin; you take the 20 nearest pins.

```python
dense = _ranked(self.store.search(self.embedder.embed_query(query), s.candidates_k))
```

`embed_query` adds bge's instruction prefix; `store.search` returns `(chunk, cosine)` pairs; `_ranked` attaches 1-based ranks, which is what fusion will use.

Where dense struggles, a real example: for the query `HTTP 429`, dense's top 3 were the REST errors chunk (correct), then `cat-request-fulfilment-flow` and `ts-discovery-errors [ECC queue backlog]`, which have nothing to do with rate limits. To an embedding model "429" is just a number in a vaguely technical sentence; the vector captures "technical error-ish text", not the code.

Common mistakes: fetching only top 5 from each retriever (no room for fusion to fix mistakes); embedding the query without the model's required prefix; using different models for queries and chunks.

**5. How to see it working**

```bash
uv run python -m rag.retrieval "HTTP 429" --mode dense --no-rerank
```

---

## Step 2: Sparse retrieval, TF-IDF and BM25 from first principles

**1. What we are doing**

Score every chunk against the question's exact tokens with BM25 (`rank_bm25.BM25Okapi`, `k1 = 1.5`, `b = 0.75`) and keep the top 20 with a score above zero.

**2. The approach and why we chose it**

BM25 has been the standard keyword ranking function for decades because it is fast, needs no training, and is very hard to beat on exact terms. Alternatives: plain TF-IDF (simpler, worse: no saturation or length normalisation) and *learned sparse* models such as SPLADE (better, but need a neural model). On this corpus BM25 takes about 0.3 ms per query.

**3. The principles behind the approach**

Three intuitions, each a term in the formula:

1. **Rare words are informative.** "ldap" in a question narrows things down far more than "error". (Inverse document frequency, IDF.)
2. **Repetition helps, but with diminishing returns.** A chunk saying "password" five times is more about passwords than one saying it once, but not five times more. (Term-frequency saturation, `k1`.)
3. **Long chunks match more words by accident.** So we discount matches in longer-than-average chunks. (Length normalisation, `b`.)

**4. The topic, taught properly**

Analogy: a librarian scoring books by keyword. A match on a rare keyword earns many points; the tenth mention of a word earns few; a match in a 900-page book counts for less than the same match in a pamphlet.

**From TF-IDF...** The classic score is `tf × idf`, with `idf = ln(N / df)`, where `N` = number of documents and `df` = how many contain the term. Take five tiny documents:

| doc | text | length |
|---|---|---|
| d1 | reset password account | 3 |
| d2 | ldap password error expired | 4 |
| d3 | catalog item request | 3 |
| d4 | change approval cab | 3 |
| d5 | sla breach timer | 3 |

Query: `ldap password`. `idf(ldap) = ln(5/1) = 1.609`, `idf(password) = ln(5/2) = 0.916`. TF-IDF: d2 = 1.609 + 0.916 = 2.526; d1 = 0.916. Problems: a document repeating "password" 10 times scores 10× higher, and length is ignored.

**...to BM25.** For each query term `q`:

```
score(D) = Σ  IDF(q) · tf · (k1 + 1) / ( tf + k1 · (1 − b + b · |D| / avgdl) )
IDF(q)   = ln( (N − df + 0.5) / (df + 0.5) )          (this is rank_bm25's variant)
```

Hand computation with `k1 = 1.5`, `b = 0.75`, `avgdl = 16/5 = 3.2`:

- `IDF(ldap) = ln(4.5 / 1.5) = ln 3 = 1.0986`; `IDF(password) = ln(3.5 / 2.5) = 0.3365`.
- **d2** (length 4): length factor `1 − 0.75 + 0.75 × 4/3.2 = 1.1875`. Term part for tf = 1: `1 × 2.5 / (1 + 1.5 × 1.1875) = 2.5 / 2.78125 = 0.8989`. Score `= (1.0986 + 0.3365) × 0.8989 = ` **1.2900**.
- **d1** (length 3): length factor `0.25 + 0.75 × 3/3.2 = 0.9531`. Term part `2.5 / 2.4297 = 1.0289`. Only "password" matches: `0.3365 × 1.0289 = ` **0.3462**.
- d3, d4, d5: **0**.

`test_bm25_hand_computation_matches_library` asserts the library returns exactly `[0.3462, 1.29, 0, 0, 0]`. Note d1 is shorter than average so its single match is boosted slightly (1.0289 > 1), and d2 is longer so it is discounted (0.8989 < 1).

**Saturation in numbers** (chunk of average length, so the length factor is 1): `tf × 2.5 / (tf + 1.5)`:

| tf | 1 | 2 | 5 | 10 | ∞ |
|---|---|---|---|---|---|
| term part | 1.000 | 1.429 | 1.923 | 2.174 | 2.5 |

Ten mentions are worth about 2.2× one mention, not 10×.

**A library quirk worth knowing.** With this IDF formula, a term in more than half the documents gets a *negative* IDF (it would *penalise* documents containing it). `rank_bm25` replaces negative IDFs with `0.25 × average IDF`. Example from `test_bm25_negative_idf_is_floored`: in 3 documents, "password" appears in 2, so the raw IDF is `ln(1.5/2.5) = −0.51`, floored to `0.25 × 0.3065 = 0.0766`. Other implementations (Lucene, Elasticsearch) use `ln(1 + (N − df + 0.5)/(df + 0.5))`, which is always positive. Scores from different BM25 implementations are therefore not comparable.

**Our tokenizer's effect.** Phase 1's tokenizer emits identifiers whole *and* as parts, so `sc_req_item` becomes four query terms (`sc_req_item`, `sc`, `req`, `item`). An exact match collects all four contributions, which is why exact identifiers score so strongly, and a chunk mentioning only "item" collects one.

Where sparse struggles, a real example: the query "how long until a resolved ticket closes by itself" put `cat-request-fulfilment-flow [Approvals]` **first** (9.53). That chunk says "A rejected approval *closes* the RITM", matching "closes" literally. BM25 has no idea that the question is about automatic closure timing.

Common mistakes: comparing BM25 scores across queries or implementations; tokenizers that break identifiers; forgetting that BM25 scores are unbounded (22.5 is not "22.5 percent").

**5. How to see it working**

```bash
uv run pytest tests/test_retrieval.py -k bm25 -v
uv run python -m rag.retrieval "how long until a resolved ticket closes by itself" --mode sparse --no-rerank
```

Expect the two BM25 tests to pass, and the sparse run to show `cat-request-fulfilment-flow [Approvals]` first.

---

## Step 3: Why dense and sparse fail differently

**1. What we are doing**

Before combining them, we look at *how* each retriever fails, using `scripts/compare_modes.py`.

**2. The approach and why we chose it**

Hybrid search only helps if the two methods make *different* mistakes. If they failed on the same queries, fusing them would add cost without benefit. So we check.

**3. The principles behind the approach**

Dense retrieval compares meaning: robust to paraphrase, weak on exact tokens, numbers and rare identifiers the model never learned. Sparse retrieval compares surface tokens: exact and explainable, but blind to synonyms ("ticket" vs "incident") and fooled by incidental word overlap. These are *complementary* failure modes, which is the core argument for hybrid search.

**4. The topic, taught properly**

Analogy: two witnesses. One remembers faces but not names; the other remembers names but not faces. Together they identify more people than either alone, but only because they forget different things.

Real top-3 results (`compare_modes.py`, structure index):

| Query | Dense top 3 | Sparse top 3 |
|---|---|---|
| `HTTP 429` | REST errors ✓, fulfilment-flow ✗, ECC backlog ✗ | REST errors ✓, REST 401 ~, MID Server down ~ |
| how long until a resolved ticket closes by itself | reopen-policy ~, **Automatic closure ✓**, major-incident ✗ | **Approvals ✗**, Automatic closure ✓, REST Timeouts ✗ |
| my login keeps failing after we changed the identity provider certificate | SSO ✓, SSO ✓, LDAP ✗ | SSO ✓, SSO ✓, MID Server ✗ |

(✓ contains the answer; ~ related; ✗ irrelevant. These labels are my judgment for illustration, not an evaluation.)

**Honest finding:** for top-1, both methods agreed on almost every query we tried (`LDAP error code 49`, `sc_req_item`, `HTTP 429`, the SSO query). On a 120-chunk corpus where each topic lives in one article, both find the right article. The differences show up in places 2 and 3, which matter because the LLM reads all top 5. Whether that difference changes *answer quality* is a Phase 4 question.

Common mistakes: concluding "hybrid is better" from a handful of hand-picked queries (including the ones in this table); testing only queries you wrote while looking at the documents, which naturally share their vocabulary.

**5. How to see it working**

```bash
uv run python scripts/compare_modes.py "HTTP 429" "how long until a resolved ticket closes by itself"
```

---

## Step 4: Reciprocal Rank Fusion

**1. What we are doing**

`src/rag/retrieval/fusion.py` merges the dense and sparse lists into one ranking using only each chunk's *rank* in each list.

**2. The approach and why we chose it**

| Option | Pros | Cons |
|---|---|---|
| Weighted sum of raw scores | Intuitive | Scores are on unrelated scales (cosine 0.5 to 0.9; BM25 0 to 25+); needs per-query normalisation that is fragile |
| Min-max normalise then sum | Scales comparable | One outlier squashes everyone else; unstable across queries |
| **RRF (chosen)** | No calibration, robust, one parameter | Throws away score *gaps* (a clear winner and a near-tie look the same) |
| Learned fusion | Best when tuned | Needs labelled training data we don't have |

**3. The principles behind the approach**

Ranks are comparable across systems even when scores aren't: "first place" means the same in both lists. `1/(k + rank)` gives a big reward for top ranks and quickly fading reward lower down. A document appearing high in *both* lists collects two contributions, so **agreement between independent retrievers** is rewarded.

**4. The topic, taught properly**

Analogy: two judges each rank contestants. Rather than average their incomparable point scales, you give each contestant points for their placement in each judge's list and add them up.

```
RRF(d) = Σ over lists L of   w_L / (k + rank_L(d))        k = 60 by default
```

**Hand example** (from `test_rrf_hand_example`): dense ranks A, B, C; sparse ranks C, A (B not found).

| doc | dense | sparse | RRF |
|---|---|---|---|
| A | 1 → 1/61 = 0.016393 | 2 → 1/62 = 0.016129 | **0.032522** |
| C | 3 → 1/63 = 0.015873 | 1 → 1/61 = 0.016393 | **0.032266** |
| B | 2 → 1/62 = 0.016129 | absent → 0 | **0.016129** |

Final order: A, C, B. B was second in dense, but being found by only one retriever halves its score.

**Weights.** Set `WEIGHT_SPARSE=2.0`: A = 1/61 + 2/62 = 0.048652; C = 1/63 + 2/61 = 0.048660, so **C overtakes A** (`test_rrf_weights_can_flip_the_order`). Weights let you lean towards keyword search for a domain full of codes. We default to 1.0 / 1.0 and will only change that based on Phase 4 measurements.

**What `k` does.** With small `k`, rank 1 dominates (k = 1: rank 1 earns 1/2, rank 2 earns 1/3). With `k = 60`, rank 1 earns 1/61 and rank 2 earns 1/62: nearly equal, so being in *both* lists matters more than being *first* in one. 60 comes from the original paper (Cormack et al., 2009), where it worked well across collections.

**Real example, checked by hand.** Query "how long until a resolved ticket closes by itself":

| chunk | dense rank | sparse rank | RRF |
|---|---|---|---|
| inc-resolution-codes [Automatic closure] | 2 | 2 | 1/62 + 1/62 = **0.0323** |
| inc-reopen-policy | 1 | 5 | 1/61 + 1/65 = **0.0318** |
| inc-major-incident-process [After resolution] | 3 | 7 | 1/63 + 1/67 = **0.0308** |
| cat-request-fulfilment-flow [Approvals] | 15 | 1 | 1/75 + 1/61 = **0.0297** (fused 4th) |

The debug output prints exactly 0.0323 and 0.0318. The chunk with the real answer was *second* in both lists, and fusion put it *first*. Sparse's misleading #1 fell to 4th because dense ranked it only 15th.

The code:

```python
for name, ranked in rankings.items():
    w = weights.get(name, 1.0)
    for item in ranked:
        cid = item.chunk.id
        scores[cid] = scores.get(cid, 0.0) + w / (k + item.rank)
...
ordered = sorted(scores, key=lambda cid: (-scores[cid], cid))
```

Chunks are matched by id across lists, which is why Phase 1 insisted both indexes come from the same chunk list. Ties are broken by id so runs are deterministic.

Common mistakes: fusing raw scores; using lists of very different lengths without thinking (a chunk at rank 20 still gets 1/80); expecting RRF to fix two retrievers that are both wrong.

**5. How to see it working**

```bash
uv run pytest tests/test_retrieval.py -k rrf -v
uv run python -m rag.retrieval "how long until a resolved ticket closes by itself" --debug --no-rerank
```

---

## Step 5: Cross-encoder reranking

**1. What we are doing**

`src/rag/retrieval/reranker.py` rescores the 20 fused candidates with `cross-encoder/ms-marco-MiniLM-L-6-v2` and keeps the top 5.

**2. The approach and why we chose it**

| | Bi-encoder (dense retrieval) | Cross-encoder (reranker) |
|---|---|---|
| Input | query and chunk encoded **separately** | query and chunk read **together** |
| Precompute chunks? | Yes, at ingest | No: every pair is computed at query time |
| Cost per query | 1 embedding + vector lookup | 1 model pass **per candidate** |
| Accuracy | Good | Usually better |
| Use | Search millions | Re-order tens |

Measured on this machine (CPU, median of 21 timed runs: 7 queries × 3, after a warm-up):

| setup | latency |
|---|---|
| sparse only | 0.3 ms |
| dense only | 37 ms |
| hybrid, no rerank | 36 ms |
| hybrid + rerank (20 candidates) | **1,062 ms** |

Reranking is about 30× slower, and this is a small model. That is why it only ever sees a short candidate list. Alternatives: a hosted rerank API (fast, paid) or an LLM as reranker (even slower and pricier).

**3. The principles behind the approach**

A bi-encoder must squeeze a chunk into one vector *before* knowing the question, so it loses detail. A cross-encoder feeds `[query] [SEP] [chunk]` into one transformer, letting every query word attend to every chunk word ("does *this* chunk say *how long* until *auto-close*?"). That joint reading is more precise, but it can't be precomputed. Hence the classic **retrieve-then-rerank** pattern: a cheap, high-recall stage narrows millions to tens; an expensive, high-precision stage orders the tens.

**4. The topic, taught properly**

Analogy: hiring. Screening CVs by keyword (fast, rough) produces a shortlist; interviews (slow, accurate) pick the winner. You can't interview everyone.

```python
pairs = [(query, c.indexed_text) for c in chunks]
return [float(s) for s in self._model.predict(pairs, show_progress_bar=False)]
```

Scores are raw logits: positive means "relevant" in this model's training, negative means not, and they are only meaningful *relative to each other for the same query*. For `HTTP 429` the right chunk scored 6.11 and the next −6.71: a gap of 12.8, which Phase 3 can use as a confidence signal.

**Rerankers can be wrong too** (real example). For "how long until a resolved ticket closes by itself", RRF had the correct `[Automatic closure]` chunk first. The reranker moved `inc-reopen-policy` (4.75) above it (3.06). The reopen policy *does* mention "within 3 days of resolution", so it's a plausible but wrong top pick. Both chunks still reach the LLM in the top 5, which is the point of passing 5 rather than 1. This is a single anecdote, not evidence that reranking hurts; Phase 4 will measure it over the whole question set.

Common mistakes: reranking the whole corpus; reranking too few candidates (the reranker can't recover a chunk that was never retrieved); treating logits as probabilities; truncation: the model reads at most 512 tokens per pair.

**5. How to see it working**

```bash
uv run python -m rag.retrieval "HTTP 429" --debug
```

Expect `RERANKED` to show about 6.1 for the REST errors chunk and about −6.7 for the next one.

---

## Step 6: Debug mode, seeing every layer

**1. What we are doing**

`--debug` prints every stage's ranking (dense, sparse, fused, reranked) and a final table showing where each final chunk ranked in every stage (`src/rag/retrieval/debug.py`).

**2. The approach and why we chose it**

Each stage records a `StageTrace` in `RetrievalResult.trace`, so debugging is data, not print statements. The same trace will feed the Phase 5 UI. The cost is a slightly bigger result object.

**3. The principles behind the approach**

*Observability.* When a RAG answer is wrong, the first question is always "was the right chunk retrieved, and if so, which layer lost it?" Without per-stage ranks you can only guess.

**4. The topic, taught properly**

Real output (trimmed) for "how long until a resolved ticket closes by itself":

```
== FINAL, with the rank each chunk had at every stage
  final  dense  sparse  fused  chunk
      1      1       5      2  inc-reopen-policy
      2      2       2      1  inc-resolution-codes [Automatic closure]
      3     16      10      9  sla-definitions [Example]
      4      4      12      5  inc-resolution-codes [Resolving an incident]
      5      9      16      8  inc-resolution-codes [States]
```

How to read it: the answer chunk was 2nd in both retrievers, 1st after fusion, 2nd after reranking. The reranker promoted `sla-definitions [Example]` from fused 9th to final 3rd. A "-" means the chunk was not in that stage's list at all.

This debug view already found one bug: Phase 1's structure chunker labelled a merged chunk `HTTP 403 Forbidden` although it also contained the `HTTP 429` section. We fixed the chunker (see the Phase 1 doc, Step 4).

Common mistakes: debugging RAG by reading only the final answer; logging scores without ranks.

**5. How to see it working**

```bash
uv run python -m rag.retrieval "how long until a resolved ticket closes by itself" --debug
```

---

## Step 7: Precision, recall, and choosing k

**1. What we are doing**

Choosing how many candidates each stage passes on: `CANDIDATES_K=20` from each retriever and after fusion; `RERANK_TOP_N=5` to the LLM.

**2. The approach and why we chose it**

Early stages are tuned for **recall** (don't miss the answer), the last stage for **precision** (don't flood the LLM with noise). 20 candidates keeps reranking around one second on CPU; 5 final chunks gives the LLM enough evidence for multi-part questions while keeping the prompt short. Both numbers are starting points that Phase 4 will test.

**3. The principles behind the approach**

**Precision@k** = relevant results in the top k ÷ k. **Recall@k** = relevant results in the top k ÷ all relevant results. Example: a question has 2 relevant chunks; the top 5 contain 1. Precision@5 = 1/5 = 0.2, recall@5 = 1/2 = 0.5. Increasing k almost always raises recall and lowers precision. A pipeline can only rerank what it retrieved, so recall at the candidate stage caps everything after it.

**4. The topic, taught properly**

Analogy: fishing with a net, then sorting the catch by hand. A wide net (high recall) catches the fish you want plus junk; sorting (precision) removes the junk. If the fish isn't in the net, no amount of sorting helps.

For RAG specifically, precision has an extra cost: irrelevant chunks in the prompt can mislead the LLM (it may cite a plausible but wrong chunk, like the reopen policy above) and cost tokens. Recall has an extra cost too: a missing chunk forces the LLM to guess or say "I don't know". Phase 4 measures **recall@5** and **MRR** (mean reciprocal rank: 1 if the first relevant chunk is at rank 1, 0.5 at rank 2, and so on).

Common mistakes: reporting only precision; tuning k on the same handful of questions you'll report results on; assuming more context is always better for the LLM.

**5. How to see it working**

```bash
RERANK_TOP_N=3 uv run python -m rag.retrieval "HTTP 429"
```

Expect 3 results instead of 5. Settings come from environment variables, as set up in Phase 0.

---

## Interview Questions & Answers

### Concept questions

**1. What is the difference between dense and sparse retrieval?**
Dense retrieval embeds the query and documents into vectors and finds the nearest ones, so it matches meaning and handles paraphrase. Sparse retrieval like BM25 scores exact token overlap weighted by rarity, so it nails identifiers and codes but misses synonyms. In my project, for "HTTP 429" dense returned two unrelated chunks in its top 3, while for a paraphrased question BM25 put an irrelevant chunk first just because it contained the word "closes".

**2. Explain BM25 as if to a colleague.**
It scores a document by summing, over query terms, how rare the term is (IDF) times a saturating function of how often it appears, discounted for long documents. `k1` controls how fast repetitions stop helping, `b` controls how much length matters. In my hand example with five documents, the one containing both "ldap" and "password" scored 1.29 and the one with only "password" scored 0.35, and a unit test checks those numbers against the library.

**3. How does BM25 improve on TF-IDF?**
TF-IDF grows linearly with term frequency and ignores length, so keyword stuffing and long documents win. BM25 saturates: at average length ten mentions are worth about 2.2 times one mention, not 10 times, and it normalises by document length relative to the average.

**4. Why does BM25 beat embeddings on error codes?**
An embedding model represents "429" as a generic number in a technical context and has no reason to separate it from "403"; the vector captures topic, not exact strings. BM25 treats "429" as a rare token with a high IDF, so any chunk containing it gets a large score and others get none.

**5. What is Reciprocal Rank Fusion?**
It merges ranked lists by giving each document `1/(k + rank)` from each list and summing, with k usually 60. It uses only ranks, so you never have to compare a cosine of 0.7 with a BM25 score of 9.5. Documents that several retrievers agree on rise to the top.

**6. Why fuse ranks instead of scores?**
Scores from different systems live on unrelated scales and their distributions change from query to query, so any normalisation is fragile. Ranks mean the same thing everywhere. The cost is that you lose information about score gaps.

**7. Bi-encoder versus cross-encoder?**
A bi-encoder encodes query and document separately, so document vectors can be precomputed and search is fast enough for millions. A cross-encoder reads the query and document together in one model pass, which is more accurate but must run for every pair at query time. That's why we retrieve with bi-encoders and rerank a short list with a cross-encoder.

**8. Define precision@k and recall@k.**
Precision@k is the share of the top k that's relevant; recall@k is the share of all relevant items that made it into the top k. If a question has two relevant chunks and one appears in the top five, precision@5 is 0.2 and recall@5 is 0.5.

**9. What is MRR?**
Mean reciprocal rank averages `1 / rank of the first relevant result` across queries. It rewards putting the first correct answer near the top: rank 1 gives 1.0, rank 2 gives 0.5. It ignores anything after the first relevant result.

### Project questions

**10. Why did you pick RRF instead of a weighted score sum?**
Cosine scores from my embedder sit around 0.5 to 0.9 and BM25 scores range from 0 to over 20, and those ranges shift per query. RRF needs no calibration and has one well-studied parameter. I kept weights configurable so I can lean towards BM25 if the eval shows it helps for code-heavy questions.

**11. Can you show RRF helping on a real query?**
For "how long until a resolved ticket closes by itself", the answer chunk was ranked second by both dense and BM25. Dense put the reopen policy first and BM25 put an approvals chunk first. RRF scored the answer 1/62 + 1/62 = 0.0323, above the others, so it ranked first after fusion.

**12. Did reranking always help?**
No. On that same query the cross-encoder moved the reopen policy above the correct chunk. Both were still in the top 5 that go to the LLM. One example isn't evidence either way; I'll measure retrieval with and without reranking over the full golden set in Phase 4.

**13. What does reranking cost?**
On my CPU, hybrid retrieval took about 36 ms and adding the cross-encoder over 20 candidates took about 1,060 ms, roughly 30 times slower. In production I'd use a GPU, a hosted reranker, fewer candidates, or skip reranking when the fused ranking already has a clear winner.

**14. How did the debug mode pay off?**
It found a chunking bug: a result labelled "HTTP 403 Forbidden" for the query "HTTP 429". The structure chunker had merged small sections but kept only the first heading. Retrieval was correct but the citation label would have been misleading, so I fixed the chunker to keep every merged heading.

**15. Why 20 candidates and 5 final chunks?**
Twenty gives each retriever room to surface the answer while keeping reranking around a second on CPU. Five gives the LLM enough evidence for multi-part questions without flooding the prompt. Both are defaults to validate with recall@k measurements, not tuned values.

**16. How would this scale to millions of documents?**
Dense search moves to an HNSW index on a Qdrant cluster, BM25 to a search engine like OpenSearch or to sparse vectors in the same database, and both run in parallel. The reranker still only sees tens of candidates, so its cost doesn't grow with the corpus. I'd also add metadata filters, such as product or access rights, before ranking.

### Harder follow-ups

**17. RRF throws away score information. When does that hurt?**
When one retriever is extremely confident and the other is noise. For example, BM25 finds an exact error code with a score far above everything else, but its rank-1 contribution is the same 1/61 as a weak rank-1 match. A dense list of loosely related chunks can then outvote it. Weighted RRF or conditional logic, such as trusting BM25 more when the query contains code-like tokens, can help, but should be justified by evaluation.

**18. Your examples show dense and sparse agreeing on top-1 most of the time. How do you justify hybrid search?**
On a 120-chunk corpus with one article per topic, both methods find the right article, so I don't claim a win from these examples. The case for hybrid is complementary failure modes, which I did observe in positions 2 and 3, and in the literature on larger corpora. I'll decide based on recall@5 and MRR for dense-only, sparse-only and hybrid over 50+ questions, and report the result even if hybrid doesn't win here.

**19. Why is the cross-encoder's score not a probability, and does that matter?**
It outputs an unnormalised logit learned for ranking passages on MS MARCO; only the order and relative gaps for one query are meaningful. If I want to use it for "I don't know", I need to calibrate a threshold on questions with known answers and no answers, and expect it to shift if the model or domain changes. For example, "HTTP 429" had a 12.8-point gap between the top two, which looks confident, but the threshold has to come from data.

**20. What are the risks of tuning k, weights and candidates on your own examples?**
You overfit to the queries you looked at, and those queries tend to share vocabulary with the documents because you wrote both, which flatters BM25. I'd keep a held-out portion of the golden set and include paraphrased, multi-hop and unanswerable questions written without looking at the chunk text.

**21. How could you make reranking cheaper without losing much quality?**
Rerank fewer candidates (say 10), cache reranker scores for repeated queries, skip reranking when the fused list already shows strong agreement between both retrievers, or distil a smaller model. Each option needs to be measured: the eval tells you how much recall@5 you lose per millisecond saved.

**22. BM25 scores from rank_bm25 and Elasticsearch differ for the same data. Why?**
They use different IDF formulas: rank_bm25 uses `ln((N − df + 0.5)/(df + 0.5))` and floors negative values to a quarter of the average IDF, while Lucene uses `ln(1 + (N − df + 0.5)/(df + 0.5))`, which is always positive. They may also tokenize differently. So BM25 scores aren't portable, which is one more reason RRF works on ranks.

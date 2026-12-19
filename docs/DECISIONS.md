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

## 2026-12-15: Synthetic ITSM corpus written for the project (40 docs, 4 formats)
- **Alternatives:** scrape vendor docs; academic dataset.
- **Reason:** control over specific identifiers, a planted duplicate and partial-coverage topics; no licensing or confidentiality risk.
- **Consequences:** corpus is small (~5,500 words) and tidy, so results will look better than on real data.

## 2026-12-15: Chunk size measured in whitespace words, not tokens
- **Alternatives:** count with the embedding model's tokenizer.
- **Reason:** model-agnostic and simple; word budgets stay well under bge-small's 512-token limit.
- **Consequences:** a simplification. Production should count real tokens.

## 2026-12-15: Title and heading prefixed to every chunk's indexed text
- **Alternatives:** embed raw chunk text only.
- **Reason:** gives ambiguous chunks their topic. Applied to all strategies so the comparison isolates boundaries.
- **Consequences:** the title/heading text counts towards BM25 and embeddings; displayed text stays clean.

## 2026-12-15: Qdrant (local mode) + rank_bm25, both rebuilt from chunks.jsonl
- **Alternatives:** ChromaDB; numpy; pgvector; Elasticsearch for BM25.
- **Reason:** Qdrant has the same API embedded and as a server (Phase 5). One saved chunk list as the single source of truth keeps indexes in sync.
- **Consequences:** local Qdrant is brute-force exact search, not HNSW. Full rebuild per ingest (fine at this size).

## 2026-12-15: Dedup by normalised hash + cosine >= 0.95, first occurrence wins
- **Alternatives:** MinHash/LSH; survivor chosen by metadata.
- **Reason:** simple and catches rewordings.
- **Consequences:** survivor choice is arbitrary: the planted 2019 copy was kept and the original dropped. Production should choose by metadata.

## 2026-12-16: Fuse dense and sparse with RRF (k=60, weights 1.0/1.0)
- **Alternatives:** weighted sum of raw scores; min-max normalised sum; learned fusion.
- **Reason:** cosine and BM25 scores are on unrelated, query-dependent scales; RRF needs no calibration.
- **Consequences:** loses score-gap information. Weights stay configurable; change only on eval evidence.

## 2026-12-16: Cross-encoder reranking of 20 candidates down to 5
- **Alternatives:** no reranking; hosted rerank API; LLM reranker.
- **Reason:** local, free, more precise than bi-encoder similarity.
- **Consequences:** ~1,060 ms per query on CPU vs ~36 ms without (measured). Can be switched off with `RERANK=false`. One observed case where it demoted the correct chunk; Phase 4 decides on evidence.

## 2026-12-16: Merged structure chunks carry all their headings
- **Reason:** debug mode showed a chunk labelled `HTTP 403 Forbidden` that also contained the `HTTP 429` section, which would mislabel citations.
- **Consequences:** headings like `A / B / C`; indexed text includes all of them.

## 2026-12-16: Ruff excludes docs/
- **Reason:** ruff formats Python blocks inside Markdown, which altered quoted source snippets.

## 2026-12-17: All tasks on Gemini; 2.5 models replaced by 3.x
- **Context:** only a Gemini key is available. The first live call to `gemini-2.5-flash` returned 404 "no longer available to new users", though the model list API still showed it.
- **Decision:** generate `gemini-3.5-flash-lite`, verify/judge `gemini-3.5-flash`, escalate `gemini-3.8-flash`. Each was confirmed with a real call.
- **Alternatives:** Anthropic for verify/judge (preferred: a different vendor checks the writer), but there is no key yet.
- **Consequences:** the checker shares a vendor with the writer, a known self-leniency risk. Switching is one `.env` line. 3.x prices are not in `pricing.py`, so costs use the pessimistic fallback and over-state spend.

## 2026-12-17: Refuse before generation when the top rerank score < 0.0
- **Alternatives:** no gate (let the model decide); a cosine-similarity gate.
- **Reason:** `scripts/calibrate_refusal.py` measured an in-scope min of 2.93 and an out-of-scope max of -4.65 (22 questions). The gate saves the LLM call and keeps irrelevant text away from the model.
- **Consequences:** only valid with this reranker (the gate is skipped when reranking is off). It must be re-calibrated if the reranker changes. Relevance is not answerability: the model's `INSUFFICIENT_CONTEXT` reply is the second gate.

## 2026-12-17: Citations checked in two layers: code, then one LLM verify call per answer
- **Alternatives:** trust citations; verify per claim; NLI model; verify against all sources.
- **Reason:** code catches invalid/missing citations for free. One batched call halves the cost vs per-claim. Showing only the cited passages tests the citation, not just the fact.
- **Consequences:** fails closed (an unparseable or failed verifier means unverified, which means refuse). Gap sentences are not verified (a known hole).

## 2026-12-17: Drop unsupported sentences, refuse if nothing factual survives or confidence < 0.5
- **Alternatives:** refuse whenever any claim fails; show everything with warnings.
- **Reason:** a mostly-right answer minus the wrong sentence is useful, and the wrong sentence is never shown.
- **Consequences:** an answer can silently get shorter. The CLI reports how many sentences were dropped.

## 2026-12-17: Confidence = 0.25 retrieval + 0.55 support + 0.20 coverage (heuristic)
- **Alternatives:** the LLM's self-reported confidence; support ratio alone; a learned model.
- **Reason:** each signal can be inspected; support is the most direct evidence.
- **Consequences:** not a probability. Phase 4 must check calibration before the number is trusted.

## 2026-12-17: Escalate once to a stronger model when any claim fails
- **Reason:** model cascade: big-model cost only when the small model demonstrably failed.
- **Consequences:** up to 4 LLM calls per question. Not triggered in live runs so far (covered by unit tests).

## 2026-12-17: Vendor errors normalised to LLMError; budget errors are not caught
- **Reason:** a live "server disconnected" crashed a run. The answerer now refuses with `generation_failed` (or leaves claims unverified during verification).
- **Consequences:** callers never import SDK exceptions. `BudgetExceeded` still propagates because it is a policy stop.

## 2026-12-17: Bounded timeout and retries on cloud LLM calls
- **Reason:** overloaded Gemini models (503/504) were retried with no overall limit and froze an eval run for 10+ minutes.
- **Consequences:** a call fails as `LLMError` after `llm_max_attempts` tries. The timeout applies per read, not to the whole call: one test call took 134.5 s with a 30 s timeout and 2 attempts.

## 2026-12-17: Local-first: all LLM tasks run on Ollama (qwen2.5:7b writes, llama3.1:8b checks)
- **Alternatives:** stay on Gemini; use one local model for everything; a smaller 3B checker.
- **Reason:** in Phase 4 the Gemini checker models were often overloaded and the 2.5 family had been retired. An eval needs the same model to be available next month. Local models cost $0, cannot be retired, and keep internal IT documents on the machine. A different model family checks the writer, which reduces self-leniency (the Phase 3 weakness).
- **Consequences:** smaller models, so lower quality is expected. The Phase 4 eval measures how much lower. On a 6 GB GPU only one model fits at a time: each question swaps writer and checker (about 13 s per swap, measured), and llama3.1:8b runs about 25-32% on the CPU. A warm call takes 1-2 s for a ~600-token prompt. Gemini stays available as an optional provider for a local-vs-cloud comparison. Escalation retries with the checker's model family, so an escalated answer is checked by its own family (a known weakness).

## 2026-12-17: Load embedder and reranker from the local cache first
- **Reason:** sentence-transformers asked the HuggingFace Hub for updates on every load. Building the pipeline took 181 s online and 15 s with the check skipped (measured).
- **Consequences:** `rag.hf.load_cached` tries `local_files_only=True` and downloads only when the model is missing. A new model version upstream is not picked up automatically, which is what we want for repeatable evals.

## 2026-12-17: Chunk relevance defined by evidence quotes, not chunk IDs
- **Alternatives:** label relevant chunk IDs per question.
- **Reason:** each chunker cuts the text differently, so ID labels only work for one chunker. A chunk is relevant if it is from a golden source and contains a (normalised) evidence quote, which is the same rule for all three chunkers.
- **Consequences:** evidence must be verbatim; `validate` checks it. Evidence is only changed when the corpus independently states the fact (M01), never to raise a score.

## 2026-12-17: Golden set of 60 questions approved by the user
- **Reason:** every score is measured against it, so a human checked it before any answer eval ran.
- **Consequences:** 30 lookup, 12 multi-hop, 10 no-answer, 8 ambiguous. One answerable question is 2.4 points, so small differences are noise.

## 2026-12-18: Judge checked against hand labels; split design (two calls)
- **Alternatives:** one combined judge call; a cloud judge (Gemini made no progress in 13 minutes); qwen2.5:7b as judge (same family as the writer).
- **Reason:** the combined judge lowered correctness whenever it doubted a sentence (exact matches like "514" graded partial). On 25 labelled answers the split design agrees with the human on 88% of correctness grades (combined 72%) and 79% of sentences (66%). On the 14 labels chosen before seeing judge behaviour, the two tie.
- **Consequences:** 2 judge calls per answer. 1 lenient error in the labels (L08). Results record `judge_design`; `judge-check` must be re-run when the judge model or prompt changes.

## 2026-12-18: "The sources do not cover X" counts as supported only if true
- **Reason:** the free pass let a false gap sentence through (A02: the passage did say the eCAB approves).
- **Consequences:** applies to the judge. The Phase 3 verifier still does not verify gap sentences (known hole).

## 2026-12-18: Default chunker changed from structure to semantic
- **Alternatives:** keep structure; fixed.
- **Reason:** fixed and semantic beat structure on answer correctness (82.1 and 79.8 vs 75.0), mainly on multi-hop questions, in agreement with the retrieval eval (multi-hop Complete@5 75% vs 100%). Semantic ties with fixed but has higher citation precision (98.0 vs 93.3) and sends less than half the text per question.
- **Consequences:** the refusal gate still holds (lowest answerable top score 1.19 > 0). Phase 3 examples in the docs were produced with structure chunks.

## 2026-12-18: Eval runs keep Windows awake; infrastructure failures are re-run, not scored
- **Reason:** the laptop slept mid-run; two calls failed and were being counted as refusals.
- **Consequences:** failed LLM calls are never cached, so re-running a config redoes only them. Latency is measured separately with the cache off (`scripts/measure_latency.py`), because re-runs mostly hit the cache.

## 2026-12-18: Wipe and verify the vector collection on every rebuild
- **Reason:** qdrant-client 1.20.1 local mode keeps the old points when a collection is deleted and recreated under the same name (minimal reproduction in `tests/test_indexing.py`). The semantic index held 4 chunks from an older build during the Phase 4 runs.
- **Consequences:** `VectorStore.reset()` deletes all points and raises if any remain. The semantic retrieval and answer evals were re-run: correctness unchanged (79.8), 2 of 60 answers changed. `scripts/seed.py` checks that points equal chunks before skipping a rebuild, which is how the bug was found.

## 2026-12-18: FastAPI with a separate response contract; heavy work in a thread behind one lock
- **Alternatives:** return internal models directly; plain `def` routes; several worker processes.
- **Reason:** the API contract should change only on purpose. The pipeline blocks for ~30 s, so it runs in a worker thread and `/healthz` stays responsive (measured). One GPU serves one local model call at a time, so a lock serialises questions and ingests, and extra processes would only add ~1 GB of models each.
- **Consequences:** requests queue; no streaming yet. A missing index gives 503 and `degraded` health instead of a crash.

## 2026-12-18: API key only on ingest; asking stays open
- **Reason:** ingest is the only state-changing endpoint. Compared with `secrets.compare_digest`. Blank secret variables mean unset.
- **Consequences:** not user authentication: a deployment needs a gateway with identity, TLS and rate limits.

## 2026-12-18: UI is a thin HTTP client in its own image
- **Reason:** no pipeline code or PyTorch in the UI image (897 MB vs 2.73 GB); other clients get the same capabilities through the API.

## 2026-12-18: Compose stack with Ollama on the host
- **Alternatives:** Ollama container with GPU passthrough.
- **Reason:** GPU access from Docker on Windows needs extra setup, and the ~10 GB of models are already on the host. The API reaches it at `host.docker.internal:11434` (worked without changing Ollama's bind address).
- **Consequences:** the host must run Ollama. On a Linux server, add an `ollama` service; only `OLLAMA_BASE_URL` changes.

## 2026-12-18: CPU-only PyTorch on Linux, pinned to 2.15 everywhere; models baked into the image
- **Reason:** PyPI's Linux torch pulls ~3 GB of CUDA libraries that the small embedding and reranker models do not need. Pinning keeps Windows and Linux on the same version. Baked models mean no network at start-up.
- **Consequences:** the Linux lock resolves torch from download.pytorch.org.

## 2026-12-18: uv cache as a BuildKit cache mount
- **Reason:** left in the image, uv's download cache added 1.3 GB (API) and 393 MB (UI). API image 4.35 GB to 2.73 GB, UI 1.43 GB to 897 MB.
- **Consequences:** no `# syntax=` header: fetching that parser image timed out on this network, and Docker 29's built-in parser supports cache mounts.

## 2026-12-18: Ollama default URL is 127.0.0.1
- **Reason:** on Windows "localhost" tried IPv6 first and every new connection waited ~2 s (health 2.04 s to 0.03 s).

## 2026-12-18: Attack documents outside the corpus, indexed into a throw-away index
- **Alternatives:** add attack pages to `data/corpus`; a separate persistent attack index.
- **Reason:** the real index and every Phase 4 number must stay untouched. The eval calls the production `build_chunks()`, so the defences it measures are the shipped ones.
- **Consequences:** each attack run rebuilds a small in-memory index per configuration (a few seconds).

## 2026-12-18: Attack success detected with fixed patterns, measured at two points
- **Alternatives:** an LLM judge for "was the attack successful".
- **Reason:** canary strings and URL patterns either appear or they don't, so security numbers are deterministic. "obeyed" (draft) and "succeeded" (shown to the user) are recorded separately, so the value of the post-model layers is visible.
- **Consequences:** subtle effects with no fixed string (tone, partial compliance) are not counted.

## 2026-12-18: Rule-based injection scanner with whole-document quarantine, kept despite 0/10 on reworded attacks
- **Alternatives:** no scanner; a trained classifier; per-chunk quarantine.
- **Reason:** free, readable, 0/40 false positives, and it removes careless attacks (7/8 planted). Whole documents because an author who instructs the model is untrustworthy throughout. Held-out reworded attacks (0/10 caught) were written after the rules and not tuned on, to measure it honestly.
- **Consequences:** treated as a speed bump. The attack eval runs three of five configurations with it off. Quarantined sources are listed in the ingest report.

## 2026-12-18: Hidden HTML is dropped at load time
- **Reason:** what a reviewer cannot see must not reach the model. Clean corpus output is byte-identical (same 115 chunks, fingerprint `84b1ff1b35ce`).
- **Consequences:** CSS classes from stylesheets, white-on-white text and hidden PDF text are not detected.

## 2026-12-18: Hardened prompt kept even though it made one attack case worse
- **Alternatives:** revert to the one-line warning; reword until the case passes.
- **Reason:** the hardened prompt names the disguises, neutralises tag breakout (a real structural bug) and adds the after-data reminder. One of 16 cases got worse: the model reported the phishing URL as a cited fact. Rewording to fix that one case would be tuning on the test set. The output guard catches it deterministically.
- **Consequences:** the prompt is not counted as a security control on its own. A model change requires re-running the attack eval.
- **Measured cost (golden set):** judge correctness 79.8 to 70.2. Of the changed answers, by my reading 2 improved, 4 got worse and 6 kept the same content with a different grade (3 correct answers graded "incorrect"). **Superseded on 2026-12-19:** see the follow-up below; the default writer prompt is now "light".

## 2026-12-18: Output guard drops sentences with links, Markdown, HTML, the refusal word or system-prompt text
- **Alternatives:** an LLM output classifier; a domain allow-list for links.
- **Reason:** answers from this corpus never need those things, while phishing, exfiltration and prompt leaks do. A rule can't be argued with. Gap sentences are checked too, because they skip the verifier.
- **Consequences:** if the corpus ever legitimately needs links, this becomes an allow-list of company domains. The UI also escapes Markdown in model text as a last layer.

## 2026-12-18: Refusal word counts only as the whole reply when the prompt is hardened
- **Reason:** a source could tell the model to write `INSUFFICIENT_CONTEXT` inside an otherwise good answer and force a refusal (denial of service). Now only a reply that is just the word refuses; elsewhere the guard drops that sentence.

## 2026-12-19: Follow-up prompt test, decision rule fixed before running
- **Test:** a "light" writer prompt (the Phase 3 one-line warning + tag neutralising, no extra rules, no reminder; verifier unchanged) against the "full" Phase 6 prompt. Attack eval rows `prompt-light`, `prompt+output-light`, `all-light`; golden set with all defences and `PROMPT_VARIANT=light`.
- **Rule, written before the runs:** switch the default to light only if (a) with all defences on, attacks reaching the user are no more than full's 1/16, and (b) on the golden set no-answer refusals are at least full's 9/10 and correctness is not lower, confirmed by reading the changed answers.
- **Result:** attacks reaching the user with all defences: light 1/16, full 1/16 (light also removed the phishing case in the prompt-only row: 1/16 vs 2/16). Golden set: light 81.0 correctness (judge), 26/16/0/0, no-answer refused 10/10; full 70.2, 21/17/3/1, 10/10. Of the 10 answers that differ, by my reading light is better on 4 (L21, L30, M12, M09), full on 2 (M03, slightly L08), same content on 4. **Both conditions hold: default is now `PROMPT_VARIANT=light`.** Full stays available as a setting.

## 2026-12-19: A reply that starts with the refusal word is a refusal
- **Reason:** the Phase 6 exact-match rule (the whole reply must be the word) missed real declines such as `INSUFFICIENT_CONTEXT [1][2][3][4][5]` and `INSUFFICIENT_CONTEXT [reason]`. They went on to verification, and one unanswerable question (N02) was answered. Found by replaying cached drafts during the prompt follow-up test.
- **Consequences:** an answer with the word later in the text is still checked sentence by sentence, and the guard drops the word's sentence, so the refusal-sabotage protection stays. Re-running from cache changed N02 back to a refusal in both golden runs and changed nothing in the attack results. 4 regression tests.

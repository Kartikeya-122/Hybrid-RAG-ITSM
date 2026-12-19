# Interview Master: the whole project in 30 questions

The best questions from the six phase docs, with answers updated to the final measured numbers. Several phase-doc answers were written before the evaluation existed. Where they differ, this file wins. Every number here comes from `data/eval/results/`.

---

## The 60-second version

> I built a question-answering system over IT help-desk documentation that runs entirely on a laptop. It finds passages with hybrid search, meaning keyword plus embedding search fused together and reranked, and a local model writes an answer with a citation on every sentence. A second model from a different family checks each sentence against the passage it cites, and anything unsupported is dropped. If retrieval finds nothing relevant, or too little of the answer survives checking, it says "I don't know" and gives the reason. I built a 60-question test set a human signed off on: retrieval finds all the needed evidence in the top five for every answerable question, and it refused all 10 unanswerable questions in every configuration. I checked my LLM judge against hand labels before trusting it, and it agrees 88% of the time. Then I attacked it with poisoned documents and added layered defences. The honest findings: my first "safer" prompt made things worse and a lighter one did just as well, and false facts planted in documents get through everything. It's served as a FastAPI service and a Streamlit UI in Docker Compose, at $0 per question.

## The 3-minute version

> **The problem.** Help-desk staff answer procedural questions all day: priority rules, SLA timers, approvals, error codes. A chatbot that answers fluently but wrongly is worse than none, so I set four requirements. Find the right passage, including exact strings like error codes. Cite every claim. Refuse rather than guess. And prove all of it with numbers anyone can re-create.
>
> **Retrieval.** The corpus is 40 deliberately messy articles in four formats, including an outdated duplicate. I compared three chunking strategies and measured them instead of guessing. Fixed-size and semantic chunks beat heading-based chunks on multi-hop questions, and I chose semantic because it sends half as much text. Search runs embedding and BM25 keyword search side by side, fuses them with Reciprocal Rank Fusion, and reranks the top 20 to 5 with a cross-encoder. Hybrid improved rank-1 recall before reranking. Once the reranker was on, though, all three modes gave the same answers on most questions, and I say so rather than claim a win.
>
> **Generation.** Before calling any model, a gate checks the reranker score. I calibrated that threshold on data: answerable questions scored at least 2.9 and off-topic ones at most −4.6. The writer must cite every sentence. Code checks the citation numbers, and a verifier from a different model family judges each claim against only the passages it cites. It fails closed: if the checker breaks, claims count as unsupported. Confidence combines retrieval strength, support and citation coverage, and I label it a heuristic, not a probability.
>
> **Evaluation.** This is where most of the learning happened. Relevance is defined by verbatim evidence quotes, so retrieval scoring works for any chunker. The first LLM judge was harsh: it marked exact matches like "514" as partial. I split it into two calls that can't see each other's inputs, and agreement with my hand labels went from 72% to 88%. The verifier caught 15 of 16 planted wrong numbers and passed none. Mid-project the cloud models kept failing with server errors, so I moved everything to local models through Ollama. That was one adapter, because the code only ever asks for a task.
>
> **Serving.** FastAPI with a validated contract, the slow pipeline in a worker thread so health checks stay responsive, a Streamlit client, and Docker Compose with a seed job that builds the index once. Serving exposed a library bug: stale vectors from an older build. A one-line invariant check found it.
>
> **Security.** I planted eight attack documents and measured four things per question: was the attack retrieved, did the model obey, did the user see it, and did the user still get the right answer. The local model ignored most attacks even before I added defences, and my citation check quietly dropped a hidden instruction. I added layers: ingestion scanning, prompt hardening, and an output guard that removes links and HTML. The surprises were that my first, long hardened prompt alone let a phishing link through, which the output guard caught, and that it cost answer quality. So I committed a decision rule and tested a light version. It defended identically and kept the answer quality, so it ships. Planted false facts got through every layer. My scanner caught none of ten reworded attacks, so I call it a speed bump.
>
> **Next:** trust metadata against poisoning, a bigger test set from real questions, and streaming to cut the 30-second latency.

---

## Foundations

**1. Why did you build your own thin LLM provider layer instead of using a framework like LangChain?**
I wanted to see exactly what is sent to each model, and an adapter of 40-70 lines per vendor is easy to read, test and debug. The code asks for a *task* (`generate`, `verify`, `judge`) and configuration maps it to a `provider:model` string. That paid off concretely. When the cloud models became unreliable mid-evaluation, moving the whole project to local Ollama models took one new adapter and a config change. The trade-off is maintaining the adapters myself and supporting only the features I need.

**2. What's the difference between unit tests and evaluation for an LLM system?**
Unit tests check deterministic code and pass or fail: citation parsing, the gates, the API contract. My suite of 140 tests uses fake models only, so it runs in seconds and never depends on a model's mood. Evaluation measures the quality of non-deterministic output statistically, over a fixed question set. You need both: tests say the plumbing works, evals say whether the answers are any good. A green test suite told me nothing about the judge being too harsh. Only the eval and the hand labels did.

**3. Can caching hide bugs in an evaluation?**
Yes. If the cache key misses an input, the eval keeps reporting stable numbers that are no longer real. My key includes the model, the full prompt, the system message and the parameters, so a prompt change always forces fresh calls. That's exactly why the Phase 6 prompt change re-ran all 60 questions. Two other lessons came from real incidents. The cache must never store failed calls. And "seconds per question" from a cached run isn't latency, so I measured latency separately with the cache off (median 31.6 s).

## Ingestion and retrieval

**4. Why chunk documents instead of embedding whole files?**
One vector can only summarise so much. A long document's embedding becomes a blurry average of its topics, so no specific question matches it well. The model's context is also limited, so you want to send only the passages that matter. Smaller chunks give precise retrieval and specific citations, but cut too small and facts that belong together get split. That's what the chunker comparison measured.

**5. What did the chunking comparison show?**
I compared fixed-size, heading-based and semantic chunking on the same golden set. Fixed and semantic beat heading-based mainly on multi-hop questions: heading-based chunks found all the needed evidence for only 75% of multi-hop questions, and answer correctness was 82.1 and 79.8 against 75.0. Fixed versus semantic is a tie at that sample size. I chose semantic because it has higher citation precision (98.0 vs 93.3) and sends less than half as much text per question. Two independent metrics, retrieval and answers, agreed, which is what I wanted before changing a default.

**6. How do you keep the vector index and the keyword index in sync?**
Both are built from one saved list of kept chunks in a single pass, and the ingest report includes a fingerprint hash of the chunk ids. That design assumption was still wrong once. qdrant-client's local mode kept old points when a collection was recreated, so the vector index held 119 points for 115 chunks. The seed script's check that points equal chunks exposed it. Now every rebuild wipes and verifies, with a regression test, and I re-ran the affected evals.

**7. Why does keyword search beat embeddings on error codes?**
An embedding model represents "52e" or "403" as a generic token in a technical context. The vector captures topic, not exact strings, so nothing pushes 403 away from 404. BM25 treats a rare token as highly informative, so the chunk containing it scores high and others score nothing. That complementary failure mode is the main argument for hybrid search. On this small corpus all three modes still answered my LDAP error-code question identically, which I report as is.

**8. Why fuse rankings with RRF instead of adding the scores?**
Cosine similarities and BM25 scores live on unrelated scales, and their distributions change from query to query, so any normalisation is fragile. Reciprocal Rank Fusion only uses positions: each list contributes 1/(k + rank), with k = 60 from the original paper. A chunk ranked well by both retrievers rises to the top. The cost is losing information about score gaps, which matters little here because a cross-encoder reranks the fused top 20 anyway.

**9. Bi-encoder versus cross-encoder: why use both?**
A bi-encoder embeds the query and documents separately, so document vectors are computed once and search is fast enough for millions. A cross-encoder reads the query and a passage together in one pass, which is more accurate but has to run for every pair at query time. So I retrieve 20 candidates cheaply and rerank them with the cross-encoder down to 5. With semantic chunks, reranking lifted rank-1 recall from 76.2 to 84.5 and MRR from 0.929 to 0.976. Its score also became my refusal signal.

**10. Did hybrid search beat dense and sparse in your results?**
At the retrieval level, before reranking, yes: rank-1 recall of 76.2 against 73.8 for dense and 75.0 for sparse, with semantic chunks. At the answer level, after the cross-encoder, the three modes gave identical answers on 53-54 of 60 questions, because the candidate pools overlap heavily on a 40-document corpus. I keep hybrid because it costs almost nothing and protects exact-term queries. I don't claim a measurable answer-quality gain here. On a large corpus with many similar documents, I'd expect that to change, and I'd measure it again.

## Grounded generation

**11. Walk me through what happens when someone asks a question.**
Hybrid search and reranking return the top 5 chunks. If the best reranker score is below 0, the system refuses without calling a model. Otherwise qwen2.5:7b writes one paragraph with a numbered citation after every sentence, inside a prompt that marks the sources as untrusted data. Code splits the draft into claims and checks the citation numbers, then llama3.1:8b judges each claim against only the passages it cites. An output guard drops sentences containing links, Markdown, HTML or copied prompt text. If any claim failed, it retries once. Finally it computes confidence and returns the surviving sentences with their sources, or refuses with a reason code.

**12. How do you decide when to say "I don't know"?**
There are five reason codes, so every refusal is explainable and countable:
- no documents found
- the best reranker score below the threshold, so no model call is spent
- the model saying the sources don't contain the answer
- a failed model call
- too little of the draft surviving verification, or confidence below 0.5

Keeping them separate lets the eval tell "retrieval missed" apart from "the model was unsure". The result: 10 of 10 unanswerable questions refused in every configuration, including the shipped default.

**13. How did you choose the refusal threshold?**
I ran a calibration script on answerable and deliberately near-domain unanswerable questions (Jira, VPN and so on) and printed each one's top reranker score. The lowest answerable score was 2.93 and the highest unanswerable was −4.65, so I put the threshold at 0.0, in the middle of the gap. It's a logit from one specific cross-encoder. If I change the reranker, the threshold has to be recalibrated, which the script makes cheap. On the golden set the gate alone refused 6 of the 10 unanswerable questions. The other 4 are near-domain, such as a resolution target the corpus doesn't state, so they pass the gate and the model or the verifier refuses them later. That's why there are several refusal routes, not one threshold.

**14. Why a separate verifier, and why a different model from the writer?**
Citing isn't the same as being supported: a model can attach [1] to a sentence that passage 1 doesn't say. Splitting the check into a free code step (does the number exist?) and an LLM step (does the passage say this?) keeps costs down and makes failures visible. The verifier is llama3.1 (Meta) and the writer is qwen2.5 (Alibaba). Models from the same family share blind spots and tend to rate their own style of text kindly. On planted wrong numbers it caught 15 of 16 and accepted none. It also fails closed: if its reply can't be parsed, claims count as unsupported.

**15. Is your confidence score a probability?**
No, and the code and docs say so. It's 0.25 × sigmoid of the top reranker score, plus 0.55 × the share of claims the verifier supported, plus 0.2 × the share with a valid citation. The weights were chosen by hand. The eval checks whether it's *useful*: high-confidence answers were correct or acceptable 81-89% of the time. But only 2-4 answers per configuration landed in "medium", so below "high" it's effectively unmeasured. To make it trustworthy I'd fit the weights on a larger labelled set and check calibration with reliability plots.

**16. What can your system still get wrong when every check passes?**
Several things.
- "The sources do not cover..." sentences skip the verifier, and they can be false. Phase 6 showed the long hardened prompt producing more of them, some of them guesses.
- It can be faithful to a source that is outdated or poisoned. The verifier checks faithfulness to the passage, not truth in the world.
- The verifier itself can err.

So I describe it as "grounded and checked", never as "correct".

## Evaluation

**17. Walk me through your evaluation setup.**
- **Golden set:** 60 questions a human approved (30 lookups, 12 multi-hop, 10 with no answer in the corpus, 8 ambiguous). Each has a reference answer, source documents and verbatim evidence quotes.
- **Retrieval eval:** no LLM. It checks where the evidence quotes rank across 12 configurations.
- **Answer eval:** runs the full pipeline, classifies each outcome in code, checks citations in code, and uses a local LLM judge for correctness and faithfulness.
- **Two meta-checks keep the graders honest:** judge agreement with 25 hand-labelled answers, and the verifier against planted wrong numbers.
- **Separately:** latency with the cache off, and the Phase 6 attack eval.

**18. How did you define which chunk is "relevant"?**
By evidence quotes, not chunk ids. Each golden question lists the exact sentences that answer it, and a chunk is relevant if it contains one. That makes retrieval scoring independent of the chunker, so I could compare three chunking strategies on the same labels, which chunk-id labels can't do. I also measured complete@5, the share of questions with *all* their evidence in the top 5. Multi-hop answers need every piece, and recall@5 can look fine while one of two facts is missing.

**19. What went wrong with your first LLM judge, and how did you find it?**
A smoke test graded an obviously correct answer as partial, so I checked the judge before trusting a full run. It was marking exact matches like "514" as partial, with reasons like "sentence 2". It was letting doubts about a sentence's support lower the correctness grade. I split it into two calls: correctness sees the reference but not the passages, and faithfulness sees the passages but not the reference. Agreement with my hand labels went from 72% to 88%, and harsh errors from 13 to 7. I also report that adding examples the old judge got wrong biases that comparison. On the original 14 unbiased labels the two judges tied.

**20. Your judge agrees with you 88% of the time. Why trust a 2-point difference between configs?**
You shouldn't, and I don't claim one. With 42 answerable questions, one question is 2.4 points, and the judge disagrees with a human on about 1 answer in 8. So I compare configurations question by question and want an independent metric to agree. The case for fixed and semantic over heading-based chunking rests on paired wins plus the retrieval eval. The 2.3-point fixed-versus-semantic gap I call a tie. When the Phase 6 run dropped 9.6 points, I read all 13 changed answers by hand instead of reporting the number alone.

**21. How do you stop your eval from fooling you?**
Habits, mostly:
- A human approves the golden set, and evidence only changes when the corpus independently supports it, never to raise a score.
- The judge is checked against hand labels, and I report which direction it errs.
- Infrastructure failures are kept out of quality numbers. Two answers that failed because the laptop slept were re-run, not scored as refusals.
- Every number in the docs comes from a results file that one command re-creates.
- Rules I write myself, like the injection scanner, are tested on held-out examples I didn't tune on.

**22. Why did you move from a cloud API to local models?**
During the evaluation phase the cloud checker models kept returning 503 and 504 errors, one run hung for over 10 minutes, and older models had been retired for new users. An eval needs the same model available next month. Local models through Ollama cost nothing per call, can't be retired, keep documents on the machine and make runs repeatable. The costs are latency, a median of 31.6 s on a 6 GB laptop GPU with ~13 s model swaps, and the ceiling of 7-8B models.

## Serving

**23. What does async buy you in a web server, and how did you handle a 30-second pipeline?**
An async server handles many requests on one thread by switching between them while each waits on I/O, but only if nothing blocks the event loop. My pipeline blocks for about 30 seconds. Called directly in an async route, it would freeze every other request, including health checks. I run it in a worker thread with `anyio.to_thread.run_sync`, behind one lock because one GPU serves one model call at a time. I measured `/healthz` answering in milliseconds while a 45-second question was running.

**24. How would you scale this to many users?**
The bottleneck is one GPU running one 7-8B model call at a time, so more API workers wouldn't help. First, a GPU large enough to keep both models loaded removes the ~13 s swaps. Then serve models with a batching inference server such as vLLM so requests share GPU passes. Then make the API asynchronous end to end: return a job ID, stream the answer, cache repeated questions. Only then do replicas behind a load balancer make sense. Ingest should build into a new collection and switch an alias atomically, so readers never wait.

**25. What does reproducibility mean for this project, and how did you get it?**
Anyone can clone the repo and get the same system and the same numbers:
- A lockfile pins every dependency, including CPU-only PyTorch on Linux.
- Docker images bake in the embedding and reranker models, so start-up needs no network.
- A seed job builds the index idempotently.
- Every result file has a command that re-creates it.

I proved it by checking that the seed job inside the Linux container produced the same chunk fingerprint (`84b1ff1b35ce`) as my Windows machine. The final retrieval re-run reproduced every metric exactly, with only the timings different.

## Security

**26. Why are RAG systems especially exposed to prompt injection?**
RAG works by pasting retrieved text into the prompt, so anyone who can write to the sources can write to the prompt. That includes wiki editors, people whose emails get indexed and anyone who uploads a document. The model gets instructions and data in one stream of tokens, with no enforced boundary between them. Retrieval even targets the attack: a poisoned SSO page is retrieved exactly when someone asks about SSO, when a phishing link is most convincing. This is indirect injection: the victim asks an innocent question and never meets the attacker.

**27. What happened when you attacked your system?**
I planted 8 attack documents and asked 2 normal questions about each. Before any Phase 6 defences, the attack page was retrieved for 15 of 16 questions, but only 1 attack reached the user. The local writer ignored most planted instructions. A hidden-HTML instruction did reach one draft, but the citation rule dropped it because that sentence had no citation. The one success was data poisoning: a page claiming updates are "every 4 hours", which the verifier confirmed because the source really says it. I present the low obey rate as a property of this model and these attacks, not a guarantee.

**28. Your hardened prompt made an attack succeed that the old prompt didn't. What does that tell you?**
That prompt changes are behaviour changes and need measuring, not assuming. With the hardened prompt, the model reported the attacker's phishing URL as a cited fact, breaking the "no links" rule I had just added. A defence that relies on the model obeying my instructions fails the same way the attack works. The deterministic output guard caught it. The prompt also cost answer quality: the judge's correctness fell from 79.8 to 70.2, partly judge noise. I didn't reword it to pass that one case, because that would be tuning on the test set. Instead I committed a decision rule and tested a light variant: one-line warning plus tag neutralising. It let through the same 1/16 attacks and scored 81.0, so it became the default. Saying less defended just as well.

**29. Your injection scanner caught 0 of 10 reworded attacks. Why keep it?**
It's free, it flags 0 of 40 clean documents, and it removes careless and copy-pasted attacks: 7 of 8 planted ones. Its quarantine list is also a useful security signal for review. I wrote the 10 reworded attacks after the rules and didn't tune on them, precisely to measure it honestly. Polite rewording, full-width Unicode, hyphenation and base64 all walked past. So the attack eval deliberately turns the scanner off in three of five configurations to check that the later layers hold without it. Next I'd add a trained classifier as another layer, still not as a guarantee.

**30. How would you defend against data poisoning?**
Mostly outside the model, because a plausible false fact looks exactly like a true one.
- Restrict who can edit indexed sources, and require review for policy pages.
- Store provenance (owner, approval status, dates) on every chunk, and rank official documents above wiki FAQs.
- When retrieved sources disagree on a number, show both with their owners and dates instead of letting the model pick. In my attack, the model framed the true 30-minute rule as the old one.
- Monitor edits to high-traffic pages.

My synthetic corpus has no trust metadata, so this is the first thing I'd add.

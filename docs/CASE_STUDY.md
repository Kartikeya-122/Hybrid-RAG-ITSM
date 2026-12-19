# Case study: a help-desk assistant that cites its sources and says "I don't know"

**In one line:** a retrieval-augmented question-answering system over IT service management (ITSM) documentation, running entirely on a laptop. It answers with a citation on every sentence, checks those citations with a second model, refuses when it can't support an answer, and comes with the evaluation and attack suites that produced every number below.

Repo layout, setup and configuration are in the [README](../README.md). Each phase has a teaching doc in [docs/learning/](learning/).

---

## 1. The problem

Help-desk staff answer the same procedural questions all day: priority rules, SLA timers, approval paths, error codes. The answers are in a knowledge base, spread across formats (Markdown, plain text, HTML, PDF), with near-duplicate and outdated copies. A chatbot that answers fluently but wrongly is worse than none, because staff act on it. The requirements were:

1. **Find the right passage**, including for exact strings like `52e` or `HTTP 403` that embedding search handles badly.
2. **Show where every claim came from**, so a person can check it in seconds.
3. **Refuse rather than guess** when the documents don't contain the answer.
4. **Prove all of the above with numbers** that anyone can re-create with one command.
5. **Survive hostile documents:** anyone who can edit a knowledge-base page can put text in front of the model.

The corpus is 40 synthetic ITSM articles written for this project, deliberately messy: four formats, a 2019 copy of the priority matrix, short sections and tables.

## 2. The approach

```
question
  -> dense search (bge-small, Qdrant) + keyword search (BM25)   top 20 each
  -> Reciprocal Rank Fusion -> cross-encoder rerank              top 5
  -> gate 1: best rerank score < 0? refuse, no model call
  -> writer (qwen2.5:7b): one paragraph, [n] citation on every sentence
  -> code: split into claims, check citation numbers
  -> verifier (llama3.1:8b, a different model family): is each claim supported by the passages it cites?
  -> output guard: drop sentences with links, Markdown, HTML or prompt text
  -> one retry if a claim failed; gate 2: refuse if confidence < 0.5
  -> answer with cited sources and a confidence breakdown, or "I don't know" with a reason
```

It's served as a FastAPI service and a Streamlit UI, with Qdrant, a one-shot seed job and the API in Docker Compose. Ollama runs on the host GPU (a 6 GB laptop RTX 4050). Each question costs $0.

## 3. Key decisions, and what the data said about them

| decision | why | what the measurements showed |
|---|---|---|
| **Hybrid search + reranking** | embeddings miss exact identifiers; keywords miss paraphrases | hybrid improved rank-1 recall before reranking (semantic chunks: 76.2 vs 73.8 dense, 75.0 sparse); with the reranker on top, all three modes gave the same answers on 53-54 of 60 questions. Kept for exact-term robustness, with no claimed quality gain on this small corpus |
| **Three chunkers compared, semantic chosen** | chunk boundaries decide what can be retrieved together | fixed and semantic beat structure on multi-hop questions; fixed vs semantic is a tie (82.1 vs 79.8 correctness); semantic sends less than half the text per question |
| **Two refusal gates plus a verifier** | refusals should be designed, not accidental | 10/10 unanswerable questions refused in every configuration, including the shipped default; the gate alone stops 6, and the later checks catch the near-domain ones. The verifier rejected 15/16 planted wrong numbers and accepted none |
| **Refusal threshold 0.0 on the reranker** | chosen from data, not intuition | calibration: lowest answerable top score 2.93, highest out-of-scope −4.65 |
| **Local models instead of a cloud API** | the cloud checker models returned 503/504 for long stretches mid-evaluation, and older models were retired | one 70-line adapter; the code asks for a task (`generate`, `verify`), never a vendor. Repeatable runs at $0; the cost is ~31.6 s median latency |
| **Split LLM judge** | the first, combined judge marked exact matches like "514" as partial | agreement with my 25 hand labels on correctness went from 72% to 88%; harsh errors 13 to 7 |
| **Layered prompt-injection defences** | a RAG system pastes other people's text into its prompt | see section 5 |

## 4. Results

60-question golden set, approved by a human: 30 lookups, 12 multi-hop, 10 with no answer in the corpus, 8 ambiguous. Every figure comes from `data/eval/results/`.

| | value |
|---|---|
| retrieval, semantic + hybrid + rerank | recall@5 100%, all evidence in the top 5 for 100% of answerable questions, MRR 0.976 |
| answer correctness (LLM judge), shipped default | 81.0 (before Phase 6: 79.8; with the full hardened prompt: 70.2) |
| no-answer questions refused | 10/10 |
| citation precision | 96.8% (98.0% before Phase 6) |
| verifier on planted wrong numbers | 15/16 caught, 0 accepted |
| judge agreement with human labels | 88% correctness, 79% sentence support |
| latency (cache off) | median 31.6 s per question; off-topic refusals under 1 s |
| cost | $0 per question |

How to read these: one answerable question is 2.4 points, and the judge disagrees with a human on about 1 answer in 8. So I compare configurations question by question and want two independent metrics to agree before acting.

## 5. Security: what happened when the documents attacked

I planted 8 attack documents on real topics: instruction overrides, a phishing link, a data-leaking Markdown image, a fake system message, refusal sabotage, a false fact with no instructions, hidden HTML and a prompt-leak request. Each was asked about with 2 normal questions, under 5 defence configurations.

- **Before any defences:** the attack page was retrieved for 15 of 16 questions, but only 1 attack reached the user. The local writer ignored most planted instructions. A hidden instruction did get into one draft, but the citation check removed it, because that sentence had no citation. That's a property of this model, not a guarantee.
- **Defences, in layers:** hidden HTML stripped and a rule-based scanner at ingestion; a prompt that marks sources as untrusted data and neutralises fake tags; an output guard that drops sentences with links, images, HTML or prompt text; Markdown escaped in the UI.
- **The first, full hardened prompt alone made things worse** (2/16 reached the user): the model reported the phishing URL as a cited fact. The output guard caught it.
- **Data poisoning got through every configuration.** No text filter can tell a plausible false fact from a true one.
- **The scanner** flags 0/40 clean documents and catches 7/8 planted attacks, but 0/10 reworded attacks written afterwards and never tuned on. It's a speed bump, not a wall.
- **Cost, and a follow-up:** the full prompt lowered the judge's correctness from 79.8 to 70.2, partly judge noise and partly speculative extra sentences. I committed a decision rule, then tested a light prompt: one-line warning plus tag neutralising. It let through the same 1/16 attacks, scored 81.0 with 10/10 unanswerable questions refused, and became the default. Replaying cached drafts during that test also exposed a bug in my refusal check, which is now fixed with regression tests.

## 6. What went wrong, and what it taught

- **A library bug served stale chunks.** qdrant-client's local mode kept points from an older build when a collection was recreated. A one-line invariant check (vector points must equal chunks) in the seed script exposed it. Fixed with wipe-and-verify on every rebuild, and the affected evals were re-run.
- **The judge was wrong before the system was.** Checking the grader against hand labels changed the conclusions more than any model change did.
- **The laptop slept mid-evaluation** and two server errors were scored as refusals. Infrastructure failures are now kept out of quality numbers, and long runs keep the machine awake.
- **"localhost" on Windows cost 2 s per connection** (it tries IPv6 first). Switching to `127.0.0.1` took health checks from 2.04 s to 0.03 s.
- **A "safer" prompt was measurably less safe on one case** and cost answer quality. A lighter prompt did just as well. Prompt changes are behaviour changes, and they get measured like any other change.
- **I blamed the wrong cause once.** An over-answered question looked like a prompt effect. Replaying the raw drafts showed a too-strict refusal check. When a number moves, read the outputs before explaining it.

## 7. What I'd do next

1. **A stronger, held-out attack suite:** the reworded attacks as full documents, encoded and multi-chunk payloads, and attacks rewritten by another model, run against every model change.
2. **Trust metadata against poisoning:** owners, approval status and dates on every chunk; rank official pages above wiki edits; show conflicting sources to the user instead of silently picking one.
3. **A bigger, real golden set,** grown from real user questions, so differences of a few points become measurable.
4. **Speed:** a GPU that keeps both models loaded (removing ~13 s model swaps), streaming answers, and a batching inference server for concurrent users.
5. **Permissions at retrieval time,** so users are never shown a document they can't open.
6. **Run the evals in CI** on every model, prompt or chunking change.

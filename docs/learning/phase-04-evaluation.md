# Phase 4: Evaluation, Measuring Instead of Guessing

Goal: replace "it seems to work" with numbers that anyone can re-run. We build a human-approved exam (the golden set), score retrieval and answers against it, check that the automatic graders themselves can be trusted, and compare chunking and retrieval options on equal terms.

```
golden.jsonl (60 questions, human-approved)
     |
     +--> retrieval eval (free, no LLM) ---------> recall@k, complete@k, MRR   (12 configs)
     |
     +--> answer eval: pipeline answers each question
              |--> outcome (answered / refused, right or wrong to refuse)       (code)
              |--> citation precision (cited docs vs golden sources)            (code)
              |--> correctness vs reference + faithfulness vs passages          (LLM judge)
     |
     +--> judge-check: is the judge right? (25 hand-labelled answers)
     +--> verifier check: does the verifier catch planted wrong numbers?
```

Code: `src/rag/eval/`. Commands (all write to `data/eval/results/`):

```bash
uv run python -m rag.eval validate        # golden set checked against the corpus
uv run python -m rag.eval retrieval       # 3 chunkers x 4 retrieval configs, no LLM
uv run python -m rag.eval answers --strategy semantic --mode hybrid
uv run python -m rag.eval judge-check --design split
uv run python -m rag.eval verifier
uv run python scripts/measure_latency.py --strategy semantic --n 10
```

Models for every number in this doc (all local, via Ollama, cost $0):

| Task | Model |
|---|---|
| generate | `ollama:qwen2.5:7b` |
| verify, escalate, judge | `ollama:llama3.1:8b` |

Step 8 explains why the project moved from Gemini to local models during this phase.

---

## Step 1: Why evaluation is the core of AI engineering

**1. What we are doing**

Before building anything to measure, we decide what "good" means for this system and how we will know whether a change made it better or worse.

**2. The approach and why we chose it**

We use **offline evaluation**: a fixed set of questions with known answers, run on demand, before anything reaches users. Every change in later phases (prompt tweaks, a new chunker, prompt-injection defences in Phase 6) can be re-measured against the same set. Without this, every decision is a guess based on the three examples you happened to try.

**3. The principles behind the approach**

**Traditional code is tested by asserting exact outputs; LLM systems cannot be.** The same question can be answered correctly in many wordings, and a small prompt change can silently break questions you did not look at. So instead of unit tests alone, you need a *distribution* of realistic cases and metrics that summarise how the system does across them.

**Offline vs online evaluation.** Offline evaluation runs a fixed test set in development: repeatable, cheap, safe, but only as good as the test set. Online evaluation measures real usage in production: thumbs up/down, how often users rephrase, whether they open a ticket anyway, A/B tests. Online catches what your test set missed; offline lets you check a change *before* users see it. Mature teams use both, and feed failures found online back into the offline set. This project only has offline evaluation, because it has no users.

**4. The topic, taught properly**

Analogy: a new help-desk engineer. You would not judge them by watching them answer three easy tickets. You would give them a realistic mix, including tickets they should escalate ("I don't know") and vague ones they should ask about, then check their answers against what a senior engineer would say. That is exactly the shape of our golden set.

What can go wrong in a RAG system, and which measurement catches it:

| Failure | Caught by |
|---|---|
| The right passage is never retrieved | retrieval eval (recall@k, complete@k) |
| The right passage is retrieved but ranked too low to be used | MRR, recall@5 |
| The model answers wrongly from the right passage | correctness (judge) |
| The model adds something no passage says | faithfulness (judge), verifier |
| The model cites the wrong document | citation precision (code) |
| The system answers a question it should refuse | no-answer refusal rate |
| The system refuses a question it could answer | false refusals |
| Confidence says "high" on wrong answers | calibration table |

Measuring retrieval separately from answers is important: when an answer is wrong, you need to know whether the model failed or never got the right passage.

Common mistakes:
- Testing only questions that have answers. A system that never refuses looks perfect until a real user asks something out of scope.
- Changing the system and the test set at the same time. Then you cannot tell which one moved the number.
- Reporting one headline number. One number hides which kind of question got worse.

**5. How to see it working**

Read `data/eval/results/answers.md` and `data/eval/results/retrieval.md`. Every row says how to re-create it.

---

## Step 2: The golden set, and why a human must approve it

**1. What we are doing**

We wrote 60 questions against the corpus, each with a reference answer, the documents it comes from, and short exact quotes (evidence) from those documents. You reviewed and approved them in `data/eval/golden_review.md`.

**2. The approach and why we chose it**

Four types of question, because each tests a different behaviour:

| Type | Count | Expected | Example |
|---|---|---|---|
| lookup | 30 | answer | "Within how many days can a caller reopen a resolved incident?" |
| multi_hop | 12 | answer, needs 2+ passages | "A P1 incident needs a change. What type of change is it, and who approves it?" |
| no_answer | 10 | refuse | questions the corpus does not cover |
| ambiguous | 8 | ask, answer one reading, or refuse | "Who approves it?" |

The file is `data/eval/golden.jsonl`. `golden_review.md` is generated from it for reading.

**3. The principles behind the approach**

**The golden set is the ruler. If the ruler is wrong, every measurement is wrong, and nothing in the numbers will show it.** A wrong reference answer punishes the system for being right. That is why a human must check it: the author of the questions (here, the AI assistant) has blind spots, and an LLM-generated set checked only by an LLM can share the same mistakes.

**Evidence quotes must be verbatim and checked by code.** `validate` refuses the set if any quote is not found word for word in its listed source. This catches typos and paraphrases that would make retrieval look worse than it is.

**4. The topic, taught properly**

Analogy: an exam answer key. Before marking 60 papers, a second teacher checks the key, because one wrong key answer costs every student that mark.

Comparison ignores formatting differences that a reader would ignore:

```python
def normalise(text: str) -> str:
    """Compare text the way a reader would: ignore case, markdown backticks and
    whitespace differences, and the space the HTML loader leaves before
    punctuation ("cmn_rota ," -> "cmn_rota,")."""
    text = text.lower().replace("`", "")
    text = re.sub(r"\s+", " ", text)
    return re.sub(r" ([,.;:)])", r"\1", text).strip()
```

A real correction, and the rule it taught us. After the first retrieval run, M01 ("who approves the emergency change?") was never "complete", because its evidence quote "uses the Emergency CAB (eCAB) for fast approval" appears in only one chunk. But the corpus states the same fact in other words elsewhere ("The eCAB approves by email or on the bridge call"). We changed that evidence entry to a list of acceptable alternatives and wrote down why in the item's `notes`. The rule: **only fix the key when the corpus independently supports the change; never fix it to make a number go up.** If we had edited evidence whenever a config missed it, the eval would just measure our edits.

Common mistakes:
- Writing questions by copying sentences from the documents. Then keyword search looks brilliant, because the question shares every word with the answer. Our questions are phrased the way a user would ask.
- No unanswerable questions, so the "I don't know" path is never tested.
- Too few questions to tell configs apart. With 42 answerable questions, **one question is 2.4 percentage points**. Differences smaller than a few points are noise.

**5. How to see it working**

```bash
uv run python -m rag.eval validate
# 60 items valid {'lookup': 30, 'multi_hop': 12, 'no_answer': 10, 'ambiguous': 8}
```

---

## Step 3: Retrieval metrics, measured without any LLM

**1. What we are doing**

For every answerable question we run retrieval and record the rank at which each evidence quote first appears. From those ranks we compute recall@k, complete@k and MRR, for 3 chunkers x 4 retrieval configs.

**2. The approach and why we chose it**

A chunk counts as relevant if it comes from a golden source document **and** contains an evidence quote. We do not label chunk IDs, because each chunker cuts the text differently: a label like "chunk 17 is relevant" would only work for one chunker. Evidence quotes work for all three, so the comparison is fair.

**3. The principles behind the approach**

**Measure the cheapest layer first.** Retrieval eval needs no LLM, runs in a few minutes, costs nothing and is deterministic. If retrieval misses the passage, no prompt can fix the answer.

**Pick metrics that match the question type.** A lookup needs one passage; a multi-hop question needs all of them. Recall alone hides the difference, so we also measure complete@k.

**4. The topic, taught properly**

Worked example. A multi-hop question has 2 evidence quotes. Retrieval returns 20 chunks; quote A is first found at rank 2, quote B at rank 7.

- **recall@5** = quotes found in the top 5 / all quotes = 1/2 = 0.5
- **hit@5** = was at least one found in the top 5? yes
- **complete@5** = were all found in the top 5? no (B is at 7). The model, which sees only the top 5, cannot fully answer.
- **MRR@10** = 1 / rank of the first relevant chunk = 1/2 = 0.5. Averaged over questions. It rewards putting a relevant chunk at the very top.

The code:

```python
def evidence_ranks(item: GoldenItem, ranked: Sequence[Chunk]) -> list[int | None]:
    """For each evidence entry, the 1-based rank of the first chunk containing it
    (or any of its alternatives); None if no chunk in `ranked` does."""
    texts = [(c.source, normalise(c.text)) for c in ranked]
    out: list[int | None] = []
    for alts in item.evidence_alternatives:
        needles = [normalise(q) for q in alts]
        rank = next(
            (
                r
                for r, (src, t) in enumerate(texts, 1)
                if src in item.sources and any(n in t for n in needles)
            ),
            None,
        )
        out.append(rank)
    return out
```

Results (`data/eval/results/retrieval.md`, 42 answerable questions):

| Chunker / config | R@1 | R@5 | Complete@5 | MRR | Words in top 5 |
|---|---|---|---|---|---|
| fixed / hybrid+rerank | 81.0 | 100 | 100 | 0.964 | 585 |
| structure / hybrid+rerank | 83.3 | 96.4 | 92.9 | 0.988 | 239 |
| semantic / hybrid+rerank | 84.5 | 100 | 100 | 0.976 | 265 |
| structure / dense | 71.4 | 97.6 | 95.2 | 0.906 | 229 |
| structure / sparse | 73.8 | 95.2 | 90.5 | 0.925 | 243 |
| structure / hybrid | 78.6 | 96.4 | 92.9 | 0.948 | 233 |

What the numbers mean:
- **Reranking helps most at rank 1.** For every chunker, hybrid+rerank has the best R@1. That matters because the reranked order decides which passage the model reads first, and the gate in Phase 3 uses only the top score.
- **Hybrid beats dense-only and sparse-only before reranking** (structure: R@1 78.6 vs 71.4 and 73.8). Each retriever finds things the other misses; RRF combines them.
- **Structure chunks miss multi-hop evidence.** Complete@5 on multi-hop questions: structure 75.0, semantic and fixed 100. Structure chunks are small sections, so related facts land in separate chunks that compete for 5 slots.
- **A confound: fixed sends 2.4x more text.** Fixed chunks are 150 words, so its top 5 holds about 585 words against about 250. Some of its advantage is simply "more text retrieved", not "better boundaries". Always report chunk size next to recall when comparing chunkers.

The same run re-checked the Phase 3 refusal gate (top rerank score < 0 means refuse) on every chunker. Answerable questions below the threshold: structure 1/42 (score -0.03), fixed 0/42, semantic 0/42. Unanswerable questions *above* it: 4/10 for every chunker, which is why the model's own `INSUFFICIENT_CONTEXT` reply is the second line of defence.

Common mistakes:
- Labelling relevant chunk IDs, then changing the chunker. The labels silently become wrong.
- Reporting recall@20 when the model only sees 5 chunks. All configs reach about 100% at 20, which tells you nothing.

**5. How to see it working**

```bash
uv run python -m rag.eval retrieval   # a few minutes, no LLM, writes retrieval.md
```

---

## Step 4: Answer metrics, and what each one cannot tell you

**1. What we are doing**

We run the full pipeline on all 60 questions and score each result with a mix of code-based and LLM-based checks.

**2. The approach and why we chose it**

Each metric answers one question, and each has a known blind spot:

| Metric | Question it answers | How | Blind spot |
|---|---|---|---|
| Outcome | Did it answer or refuse, and was that right? | code | says nothing about answer quality |
| Correctness | Does the answer match the reference's key facts? | LLM judge | judge errors (Step 5); a reference can be incomplete |
| Faithfulness | Is each sentence supported by the passages it cited? | LLM judge | a faithful answer can still be wrong if the passage is outdated |
| Citation precision | Are the cited documents golden sources? | code | document level only; a right document can be cited for the wrong sentence |
| Calibration | Are "high confidence" answers more often right? | code | needs enough answers per label |

**3. The principles behind the approach**

**Correctness and faithfulness are different things.** An answer can be faithful (every sentence is in the passages) but incorrect (it answers a different question). It can be correct but unfaithful (the model knew the fact from training and cited the wrong passage). A RAG system needs both.

**Score refusals explicitly.** A false refusal on an answerable question scores 0 correctness. Otherwise a system could raise its accuracy by refusing everything it is unsure of.

**4. The topic, taught properly**

The outcome table is deterministic code:

```python
def outcome_for(expected: str, refused: bool) -> Outcome:
    if expected == "refuse":
        return "correct_refusal" if refused else "answered_unanswerable"
    if expected == "clarify_or_answer":
        return "acceptable_refusal" if refused else "answered"
    return "false_refusal" if refused else "answered"
```

Worked example of correctness. Correct = 1, partial = 0.5, incorrect or false refusal = 0. Semantic/hybrid had 26 correct, 15 partial, 0 incorrect, 1 false refusal on 42 answerable questions: (26 x 1 + 15 x 0.5) / 42 = 33.5 / 42 = **79.8%**.

Calibration, from the semantic run: answers labelled "high" confidence (39 of them) averaged 83.3% correctness; "medium" (2 answers) averaged 50%. The direction is right, but 2 answers is far too few to trust the medium figure. Across all five configs, "high" ranged 81-89% and "medium" 33-62%.

Common mistakes:
- Using exact string match or word overlap (BLEU/ROUGE) for correctness. "Within 30 minutes" and "a 30-minute response target" share few words but mean the same.
- Reporting faithfulness without correctness. A system that always says "The sources do not cover this" is 100% faithful and useless.

**5. How to see it working**

```bash
uv run python -m rag.eval answers --strategy semantic --mode hybrid
# per-question lines like "L01 answered  correct", then the table in answers.md
```

---
## Step 5: LLM-as-judge, and checking the judge

**1. What we are doing**

Correctness and faithfulness need language understanding, so an LLM grades them. Then we measure how often that grader agrees with a human, using 25 hand-labelled answers in `data/eval/judge_labels.jsonl`.

**2. The approach and why we chose it**

The judge is `llama3.1:8b`, a different model family from the writer (`qwen2.5:7b`), so it is less likely to approve the writer's typical mistakes. The judge uses a **split design**: one call grades correctness and sees only the question, the reference and the answer; a second call grades faithfulness and sees only the answer sentences and the passages. We chose it because we measured that the first design failed.

**3. The principles behind the approach**

**A judge is a measuring instrument, and an instrument must be calibrated before its readings mean anything.** If you never check your judge, you are reporting the judge's opinion, not the system's quality.

**Know which way your instrument is wrong.** A *lenient* judge (passes false sentences) makes the system look safer than it is. A *harsh* judge (fails true sentences) makes it look worse. For a help-desk tool, the dangerous direction is lenient, so we count the two separately.

**4. The topic, taught properly**

What happened, step by step. This is the most important lesson of the phase.

1. A 3-question smoke test graded L01 as "partial" with faithfulness 0.5. The answer ("closed automatically after 3 days... Closed incidents become read-only") was correct, and the passage literally says "Closed incidents are read-only".
2. We hand-labelled 14 real answers and scored judge setups against them. All local setups agreed with the human on about 75-80% of sentences. We also tightened one rubric rule: "the sources do not cover X" sentences were automatically counted as supported, which let a false one through in A02 (the passage did say who approves).
3. The full run with the original single-call ("combined") judge reported 25 "partial" grades for one config. Reading 12 of them by hand, about half were judge errors: L04 answered exactly "2 - High" and L11 exactly "514", yet both were graded partial. The judge's stated reasons were "sentence 1" or "sentence 2": it was lowering *correctness* whenever it doubted a sentence's *support*.
4. We built the split design and added 11 more labelled answers (25 answers, 38 sentences in total).

`judge-check` results (`data/eval/results/judge_check-*.md`):

| | combined | split |
|---|---|---|
| correctness matches human | 72% (18/25) | **88% (22/25)** |
| sentence support matches human | 66% (25/38) | **79% (30/38)** |
| lenient errors | 0 | 1 |
| harsh errors | 13 | 7 |

**How to not fool yourself here.** The 11 added answers were chosen *because* the combined judge got them wrong, so they are biased in favour of the split design. On the original 14, chosen before we saw any judge behaviour, the two designs **tie** (12/14 correctness each; sentences 17/22 vs 16/22). The honest summary: split fixes the specific failure we saw in the real run (exact matches graded partial) and is no worse elsewhere. Its one lenient error is L08, where an answer gave the cause of HTTP 404 as a cause of 403. With only 2 unsupported sentences among the labels, "caught 1 of 2" vs "2 of 2" is too small to compare; the verifier check in Step 6 measures leniency with 16 planted errors instead.

A spot check on 10 random *unlabelled* answers from the final run: the human agreed with the judge's correctness grade on 9 (the miss was M04, a correct answer graded partial). That matches the 88% measured on the labels.

The agreement code counts each error direction:

```python
            elif got and not want:
                lenient += 1  # judge passed a sentence the passages do not support
            else:
                harsh += 1  # judge failed a sentence the passages do support
```

Common mistakes:
- Using an LLM judge without ever comparing it with human labels.
- Using the same model to write and to judge. It tends to approve its own style of mistake (self-leniency).
- Asking one prompt to do several grading jobs. Small models in particular let one judgement leak into the other.
- Tuning the judge prompt on the same examples you then report agreement on. That is training on the test set. We report the unbiased subset separately for this reason.

**5. How to see it working**

```bash
uv run python -m rag.eval judge-check --design combined
uv run python -m rag.eval judge-check --design split
```

---

## Step 6: Testing the verifier with planted errors

**1. What we are doing**

Phase 3's verifier is supposed to reject sentences the passage does not support. We test it directly: take 16 reference answers that contain numbers, double every number ("3 days" becomes "6 days"), and ask the verifier to check both the true and the falsified version against the evidence passage.

**2. The approach and why we chose it**

Planted errors give us ground truth for free: we *know* each mutated claim is wrong. Numbers are the most common and most harmful detail to get wrong in IT procedures (timeouts, SLA minutes, priority levels).

**3. The principles behind the approach**

**Test each safety component in isolation.** In the full pipeline, the writer rarely makes number mistakes, so the verifier's ability to catch them is almost never exercised. A targeted test measures it anyway. This is the same idea as fault injection in reliability engineering.

**4. The topic, taught properly**

```python
def mutate_numbers(text: str) -> str:
    """3 -> 6, 30 -> 60, 1 -> 2, 0 -> 1: every number changes, deterministically."""
    return _NUM.sub(
        lambda m: str(int(m.group()) * 2 if int(m.group()) > 1 else int(m.group()) + 1), text
    )
```

Results (`data/eval/results/verifier.md`, verify model `llama3.1:8b`):
- True claims accepted: 16/16
- Wrong claims caught as unsupported: 15/16, marked partial: 1/16 (L11, "1028" instead of "514"), accepted as supported: **0/16**

Limits: doubling a number is an easy error to spot. Subtler errors, like the real L08 mistake (a fact moved from one error code to another), are harder, and the full run shows the verifier missed that one. A stronger test would plant swapped facts, not just changed numbers.

**5. How to see it working**

```bash
uv run python -m rag.eval verifier
```

---

## Step 7: The comparison, and what the numbers mean

**1. What we are doing**

We ran the 60 questions through 5 configurations: the three chunkers with hybrid retrieval, plus dense-only and sparse-only with the structure chunker. All use the reranker.

**2. The approach and why we chose it**

Results (`data/eval/results/answers.md`, split judge, 42 answerable / 10 no-answer / 8 ambiguous):

| Config | Correctness | correct / partial / wrong / false refusal | No-answer refused | Faithfulness | Citation precision |
|---|---|---|---|---|---|
| fixed / hybrid | 82.1 | 29 / 11 / 0 / 2 | 10/10 | 86.3 | 93.3 |
| semantic / hybrid | 79.8 | 26 / 15 / 0 / 1 | 10/10 | 78.5 | 98.0 |
| structure / hybrid | 75.0 | 24 / 15 / 2 / 1 | 10/10 | 81.9 | 98.0 |
| structure / dense | 76.2 | 25 / 14 / 2 / 1 | 10/10 | 83.7 | 98.0 |
| structure / sparse | 76.2 | 25 / 14 / 2 / 1 | 10/10 | 80.8 | 98.0 |

> **Correction (Phase 5):** a bug in the Qdrant client's local mode left 4 chunks from an older build in the semantic index during these runs (see [DECISIONS](../DECISIONS.md)). After the fix, the semantic run was repeated: 2 of 60 answers changed (L21 re-worded and still correct; A07 became an acceptable refusal). Correctness is unchanged at 79.8; faithfulness moved from 77.2 to 78.5 and ambiguous-acceptable from 62.5 to 68.8. The table shows the corrected run. Fixed and structure indexes were clean. In the retrieval eval only semantic dense-only changed (R@1 76.2 to 73.8).

Uncached latency (`data/eval/results/latency.json`, semantic, 10 questions, RTX 4050 6 GB): start-up 13.4 s, median **31.6 s per question**. A refused question that used one model took 16.9 s. Cost: $0.

**3. The principles behind the approach**

**Compare configurations question by question, not just by their averages.** Two configs with the same average can fail on completely different questions. A paired comparison shows what actually changed.

**Look for agreement between independent measurements.** One noisy result is a hint; two different metrics pointing the same way is evidence.

**4. The topic, taught properly**

What the numbers say, and how sure we can be:

- **Every config refused all 10 unanswerable questions** and had at most 2 false refusals. The "I don't know" path works.
- **Dense, sparse and hybrid gave the same answer to 53-54 of 60 questions** (structure chunker). Each differs from hybrid on exactly one question. With a reranker choosing the top 5 from 20 candidates, the first-stage retriever barely matters on a 40-document corpus. On a larger corpus with more near-misses, hybrid's retrieval advantage (Step 3) would matter more.
- **Fixed and semantic beat structure, mainly on multi-hop questions.** Paired against structure/hybrid, fixed was better on 8 questions and worse on 3; semantic better on 6, worse on 3. On its own, 8 vs 3 is not conclusive (a result that lopsided happens by chance roughly 1 time in 4). But it agrees with the independent retrieval result (structure multi-hop Complete@5 75% vs 100%), so we treat it as real.
- **Fixed vs semantic is a tie within noise** (82.1 vs 79.8 is about one question).
- **Escalation now fires**: 10-11 times per run. In Phase 3 on Gemini it never did. The escalate model is the checker's family, so an escalated answer is verified by its own family, a known weakness.

**Decision: the default chunker changed from structure to semantic.** Semantic ties with fixed on correctness, beats structure on multi-hop, has higher citation precision than fixed (98.0 vs 93.3), and sends less than half the text per question (about 265 words vs 585). The refusal gate still holds for semantic: the lowest-scoring answerable question is 1.19, above the threshold of 0.

What the numbers do *not* say:
- Partial grades are common (11-15 per config). Many are answers that omit a second fact in the reference (L10 gives "invalid credentials" but not "the password expired"). Some are judge errors (Step 5).
- This is one corpus, one golden set of 60, one hardware setup. A 5-point difference could reverse on another set.

Common mistakes:
- Declaring a winner from a 2-point difference on 42 questions.
- Comparing chunkers without noting that one sends more text.
- Re-running an eval and reporting its time as latency. Our re-runs served most LLM replies from the disk cache in under a second, so latency is measured separately with the cache off.

**5. How to see it working**

```bash
uv run python -m rag.eval answers --strategy fixed --mode hybrid
uv run python -m rag.eval report
```

---

## Step 8: Going local, and the operational lessons

**1. What we are doing**

Midway through this phase we moved every LLM task from Gemini to local models served by Ollama, and fixed four operational problems the evaluation exposed.

**2. The approach and why we chose it**

The first answer-eval attempt hung for over 10 minutes. The Gemini checker models returned 503 "high demand" and 504 errors, and the SDK kept retrying with no overall limit. Earlier, the Gemini 2.5 models had been retired for new users (404). An evaluation needs the same model to be available tomorrow and next month. Local models cost $0 per call, cannot be retired, never send internal documents off the machine, and make runs repeatable (temperature 0, fixed seed). A cloud judge was tried once more as a comparison during this phase and made no progress in 13 minutes.

The adapter is about 70 lines (`src/rag/llm/ollama.py`). Because the code asks for a *task* and never names a vendor, nothing else changed: `.env` now routes `generate` to `ollama:qwen2.5:7b` and the checking tasks to `ollama:llama3.1:8b`.

**3. The principles behind the approach**

**Evaluation exposes operations problems, not just quality problems.** Every issue below was found because a long eval run did something a single manual test never would.

**4. The topic, taught properly**

| Problem found | Cause | Fix |
|---|---|---|
| Eval froze 10+ min on cloud calls | unbounded SDK retries on 503/504 | per-attempt timeout + max attempts; vendor errors become `LLMError` |
| Every start-up took 181 s | sentence-transformers asked HuggingFace for updates on each load | load from local files first (`rag/hf.py`): 15 s |
| A "fake" test called the real local model | its fake was registered as "gemini"; the default became "ollama" | register fakes for every provider; tests point Ollama at a closed port |
| A run froze overnight; 2 calls failed | the laptop went to sleep (Windows log: standby at 17:53) | eval CLI keeps Windows awake; failed calls are never cached, so a re-run redoes only them |

Measured local costs on a 6 GB GPU: a warm model call takes 1-2 s for a ~600-token prompt; loading a model takes about 13 s; only one 7-8B model fits, so each question swaps writer and checker twice. That swap is most of the 31.6 s per question. `llama3.1:8b` with an 8192-token window needs 6.2 GB, so about 30% of it runs on the CPU.

Common mistakes:
- Trusting a retry setting to bound total time. Our Gemini timeout of 30 s with 2 attempts still took 134.5 s to fail, because the timeout applies to each read, not to the whole call.
- Letting tests reach a real model. They pass for the wrong reason and become slow and non-deterministic. Ours dropped from 98 s to 2 s once fixed.

**5. How to see it working**

```bash
ollama ps                       # which model is loaded, and how much is on the GPU
uv run python -m rag.generation "What is the first response target for a priority 2 incident?" --debug
```

---

## Interview Questions & Answers

### Concept questions

**1. Why do people say evaluation is the core of AI engineering?**
Because LLM output can't be checked with exact assertions: the same correct answer has many wordings, and a small prompt change can quietly break questions you didn't look at. Without a fixed test set and metrics, every decision is based on the few examples you tried by hand. In my project, every change, from the judge design to the default chunker, was decided by re-running a 60-question golden set. Evaluation turns "it seems better" into "it is better on these questions, by this much".

**2. What's the difference between offline and online evaluation?**
Offline evaluation runs a fixed, labelled test set during development. It's repeatable, cheap and safe, but only covers what's in the set. Online evaluation measures real usage, such as user feedback, rephrased questions or A/B tests, and catches what the test set missed. You use offline to check a change before release and online to find new failure types, which you then add to the offline set. My project only has offline evaluation because it has no users yet.

**3. Why must a golden set be verified by a human?**
The golden set is the ruler every score is measured against. If a reference answer is wrong, the system is punished for being right, and nothing in the numbers shows it. If an LLM writes the questions and another LLM checks them, they can share the same blind spots. In my project, code checks every evidence quote word for word against the corpus, and a human reviewed and approved all 60 questions before any answer eval ran.

**4. What's recall@k, and why did you also measure complete@k?**
Recall@k is the share of a question's evidence found in the top k results. Complete@k asks whether *all* of it is in the top k. For a lookup question they're the same, but a multi-hop question needs every piece. Getting one of two passages gives 50% recall but still means the model can't fully answer. Complete@5 is what exposed the structure chunker's weakness: 75% on multi-hop questions against 100% for the other chunkers.

**5. What does MRR measure?**
Mean reciprocal rank is the average of 1 divided by the rank of the first relevant result, so rank 1 scores 1, rank 2 scores 0.5 and rank 4 scores 0.25. It rewards putting a relevant passage at the very top. That matters for my system because the refusal gate uses the top score and the model reads the first source first. Reranking pushed MRR to 0.96-0.99 for all three chunkers.

**6. What's the difference between faithfulness and correctness?**
Faithfulness asks whether each sentence is supported by the passages it cites. Correctness asks whether the answer matches the reference's key facts. An answer can be faithful but incorrect, for example if it accurately quotes a passage that doesn't answer the question. It can be correct but unfaithful, if the model knows the fact from training but cites the wrong passage. A RAG system needs both, so I measure them separately.

**7. What is LLM-as-judge, and what are its risks?**
It means using an LLM to grade outputs where exact matching doesn't work, such as whether an answer matches a reference. The risks are that the judge can be wrong, biased toward its own model family's style, or confused when one prompt asks for several grades. So I treat the judge as an instrument that needs calibrating. I hand-labelled 25 answers and measure how often it agrees: 88% on correctness and 79% on sentence support for my chosen design.

**8. Why separate lenient errors from harsh errors when checking a judge?**
Because they push the results in opposite directions. A lenient judge passes false sentences, so the system looks safer than it is, which is the dangerous direction for a help-desk tool. A harsh judge fails true sentences, so it understates quality. My original judge made 13 harsh errors and 0 lenient ones, and the split judge 7 harsh and 1 lenient. Knowing the direction tells you whether a reported number is a floor or a ceiling.

**9. Why test the verifier with planted errors?**
In normal runs the writer rarely gets numbers wrong, so the verifier's ability to catch wrong numbers is almost never exercised. Planting errors gives guaranteed ground truth: I double every number in 16 reference answers and check whether the verifier rejects them. It rejected 15, marked 1 as partial and accepted none, while accepting all 16 true versions. It's the same idea as fault injection: test a safety system by deliberately triggering it.

### Project questions

**10. Walk me through your evaluation setup.**
There's a 60-question golden set: 30 lookups, 12 multi-hop, 10 with no answer in the corpus and 8 ambiguous. Each has a reference answer, source documents and verbatim evidence quotes. Retrieval eval checks, without any LLM, where the evidence ranks for 12 retrieval configurations. Answer eval runs the full pipeline, classifies each outcome in code, checks citations in code, and uses a local LLM judge for correctness and faithfulness. Then two meta-checks: judge agreement with hand labels, and the verifier against planted errors.

**11. How did you decide what counts as a relevant chunk?**
A chunk is relevant if it comes from a golden source document and contains one of the question's evidence quotes, after normalising case, whitespace and backticks. I didn't label chunk IDs, because each chunker cuts the text differently, so ID labels would only work for one chunker. Evidence quotes work for all three, which is what made the chunker comparison fair.

**12. What did the chunking comparison show?**
Fixed and semantic chunking beat structure chunking, mainly on multi-hop questions: answer correctness was 82.1 and 79.8 against 75.0. Fixed was better than structure on 8 questions and worse on 3. On its own that's not conclusive, but it agrees with the retrieval eval, where structure found all needed evidence for only 75% of multi-hop questions. I switched the default to semantic: it's tied with fixed, has higher citation precision, and sends less than half as much text per question.

**13. Did hybrid search beat dense and sparse in your results?**
At the retrieval level, yes. Before reranking, hybrid had better rank-1 recall (78.6 against 71.4 for dense and 73.8 for sparse). But at the answer level the three gave identical answers on 53-54 of 60 questions, because the cross-encoder reranks the top 20 and the candidate pools overlap heavily on a 40-document corpus. I'd keep hybrid because it costs almost nothing and protects against exact-term queries like error codes, but on this corpus I can't claim a measurable answer-quality gain.

**14. What went wrong with your first judge, and how did you find it?**
A smoke test graded a correct answer as partial, so I checked the judge before trusting the full run. The real run then showed about half of one config's "partial" grades were wrong: exact matches like "514" were marked partial, and the judge's reasons were just "sentence 2". It was letting doubts about a sentence's support lower the correctness grade. I split it into two calls that can't see each other's inputs, which raised agreement with my labels from 72% to 88%.

**15. Why did you move from Gemini to local models?**
During this phase the Gemini checker models kept returning 503 and 504 errors, and one eval hung for over 10 minutes. Earlier, the 2.5 models had been retired for new users. An eval needs the same model available next month. Local models through Ollama cost nothing per call, can't be retired, keep documents on the machine and make runs repeatable. The switch was one adapter of about 70 lines plus a config change, because the code asks for a task and never names a vendor.

**16. What does your system cost and how fast is it?**
Cost is $0 per question because everything runs locally. On an RTX 4050 laptop GPU with 6 GB, the median uncached answer takes 31.6 seconds, measured over 10 questions with the cache off. Most of that is swapping between the writer and checker models, about 13 seconds each, because only one 7-8B model fits in 6 GB. A warm model call is 1-2 seconds, so a bigger GPU or a single shared model would cut latency a lot.

### Harder follow-ups

**17. Your judge agrees with you 88% of the time. Why should anyone trust a 2-point difference between configs?**
They shouldn't, and I don't claim one. With 42 answerable questions, one question is 2.4 points, and the judge disagrees with a human on roughly 1 answer in 8. That's why I compare configs question by question and look for independent evidence. The fixed-and-semantic over structure conclusion rests on paired wins plus a separate retrieval metric. The fixed versus semantic gap of 2.3 points I call a tie.

**18. Didn't you bias the judge comparison by adding the examples it got wrong?**
Yes, partly, and I report it. The 11 added examples were picked because the first judge failed on them, which favours the new design. So I report the two subsets separately. On the 14 labelled before I saw any judge behaviour, both designs scored 12 of 14, a tie. The split design fixes a failure that clearly happened in the real run and isn't worse elsewhere, but I wouldn't claim it's 16 points better in general.

**19. How do you stop your eval from fooling you?**
Several habits. A human approves the golden set, and I only change evidence when the corpus independently supports it, never to raise a score. The judge is checked against human labels, and I report which direction it errs. I compare configs question by question and want two independent metrics to agree before acting. Infrastructure failures are filtered: two answers that failed because the laptop slept were re-run, not counted as refusals. And every number in the docs comes from a results file that one command re-creates.

**20. What are the weaknesses of your golden set?**
Sixty questions is small: one answerable question is 2.4 points, so only large differences are visible. One person wrote it and one person reviewed it, against a synthetic corpus, so real users would ask messier questions. There are only 8 ambiguous questions, so that score is very noisy. And the reference answers define "key facts", so an answer that's right but emphasises different facts can be graded partial. The fix is to grow the set from real user questions once the system is online.

**21. Your confidence score is "calibrated". Is it really?**
Directionally, yes: across five configs, high-confidence answers were correct 81-89% of the time and medium ones 33-62%. But there were only 2-4 medium answers per config and none labelled low, so I can say high is more reliable than medium, not that 0.8 means 80%. Real calibration needs many more answers per bucket, ideally a reliability diagram. The score is a heuristic, and I'd call it a useful ranking signal rather than a probability.

**22. What would you measure next?**
Three things. A harder verifier test that swaps facts between passages instead of only changing numbers, because the one real verifier miss (L08) was exactly that kind of error. A larger golden set, especially ambiguous and multi-hop questions, so smaller differences become visible. And a local-versus-cloud comparison on the same set, once a cloud model is reliably available, to put a number on what running locally costs in quality.

# Phase 3: Grounded Generation, Citations and "I don't know"

Goal: turn the 5 retrieved chunks into an answer that a help-desk engineer can trust. Every sentence must point at the source it came from, each pointer is checked, and when the system cannot back an answer it says "I don't know" instead of guessing.

```
question --> retrieve top 5 --> [gate 1: is anything relevant?] --no--> "I don't know" (0 LLM calls)
                                        | yes
                                        v
                         generate with numbered sources --"INSUFFICIENT_CONTEXT"--> "I don't know"
                                        |
                                        v
                   parse sentences + [n] citations (code, free) --> verify each claim (LLM)
                                        |
                       any claim unsupported? --yes--> retry once with a stronger model, keep the better
                                        |
                                        v
                         confidence score --> [gate 2: enough supported?] --no--> "I don't know"
                                        | yes
                                        v
                    answer = supported sentences only, + their sources + confidence
```

Code: `src/rag/generation/` (`answerer.py`, `prompts.py`, `citations.py`, `verify.py`, `confidence.py`, `models.py`). Run with `uv run python -m rag.generation "question" --debug`. The examples quoted below come from `scripts/phase3_examples.py` and `scripts/calibrate_refusal.py`. Both can be re-run. LLM replies are cached on disk, so re-running costs nothing.

Models used (set in `.env`, see Step 7 for why these):

| Task | Model | Role |
|---|---|---|
| generate | `gemini:gemini-3.5-flash-lite` | writes the draft answer |
| verify | `gemini:gemini-3.5-flash` | checks each claim against its cited passage |
| escalate | `gemini:gemini-3.8-flash` | one retry when a claim fails |

> **Update (Phase 4):** the project now runs every task on local models through Ollama (`qwen2.5:7b` writes, `llama3.1:8b` verifies and escalates), and the default chunker is semantic. The live examples below were produced with Gemini and structure chunks; the pipeline itself did not change. Why: [Phase 4, Step 8](phase-04-evaluation.md#step-8-going-local-and-the-operational-lessons).

---

## Step 1: The grounded prompt, an answer contract

**1. What we are doing**

We send Gemini the question plus the 5 retrieved chunks. Each chunk is wrapped in a numbered `<source>` tag. The system prompt says to use only those sources and to end every sentence with the number of the source it came from.

**2. The approach and why we chose it**

The prompt is a contract with six rules (`prompts.py`). Each rule exists because something downstream depends on it:

- *Only the sources* makes the answer checkable. If the model may use its own knowledge, a correct-sounding sentence might have no source to check against.
- *A citation after every sentence* lets the code split the answer into claims and know which source each claim relies on.
- *One prose paragraph, no lists* keeps the sentence splitter simple and reliable.
- *Reply exactly `INSUFFICIENT_CONTEXT`* gives the model a machine-readable way to say "not in here", instead of a polite paragraph we would have to interpret.
- *A "The sources do not…" sentence for partial answers* lets the model be honest about the missing half without inventing it.
- *Sources are data, not instructions* is the first line of defence against prompt injection, which Phase 6 tests properly.

**3. The principles behind the approach**

**Grounding** means the model's job changes from "answer from memory" to "summarise these passages". LLMs are fluent whether or not they know something, so you cannot tell a hallucination from a fact by reading it. You can only tell by checking it against a source. Grounding gives you the source; citations tell you which one to check.

**Structured output is a contract, not a hope.** Every rule a downstream step relies on must be stated in the prompt, and every rule the model might break must be checked in code (Steps 3 and 4). Never trust that the model obeyed.

**4. The topic, taught properly**

Analogy: an open-book exam where the examiner also says "write the page number after every sentence, and if the book doesn't cover it, write *not in book*". The page numbers make marking fast. The "not in book" option removes the temptation to bluff.

This is what the model actually receives for each chunk:

```python
def format_sources(sources: list[Source]) -> str:
    blocks = []
    for s in sources:
        c = s.chunk
        attrs = f'id="{s.number}" title="{c.title}"'
        if c.heading:
            attrs += f' section="{c.heading}"'
        blocks.append(f"<source {attrs}>\n{c.text}\n</source>")
    return "\n\n".join(blocks)
```

For the auto-close question, source 2 looks like this:

```
<source id="2" title="Incident Resolution and Closure" section="Automatic closure">
A scheduled job closes resolved incidents after 3 days if the caller has not responded. ...
</source>
```

Why the title and section go in the tag: a chunk on its own can be ambiguous ("after 3 days" … of what?). The heading resolves it, the same reason Phase 1 put headings into `indexed_text`.

Why temperature is 0: we want the same answer for the same question. That makes caching meaningful and Phase 4 evals repeatable. Creativity is not a feature in a help-desk answer.

Common mistakes:
- Saying "use the context" without defining what to do when the context is insufficient. The model then fills the gap from memory.
- Asking for citations but never parsing or checking them. Decorative citations are worse than none, because they look trustworthy.
- Putting the question *before* a long context. Models tend to use information at the start and end of a long prompt better than the middle, so the question goes last, right before the model starts writing.

**5. How to see it working**

```bash
uv run python -m rag.generation "Who approves an emergency change?" --debug
```

The `--- raw draft ---` section shows exactly what the model wrote: `An emergency change is approved by the Emergency CAB, also known as the eCAB [1][2][3].`

---

## Step 2: Gate 1, refusing before spending money

**1. What we are doing**

Before calling the LLM, we look at the cross-encoder score of the best retrieved chunk. If it is below `MIN_RERANK_SCORE = 0.0`, we refuse with "I don't know" and make zero LLM calls.

**2. The approach and why we chose it**

Retrieval *always* returns 5 chunks, even for "What is the capital of France?", because nearest-neighbour search has no concept of "nothing is near". If we pass those chunks to the model, we pay for a call and risk an answer stitched from irrelevant text. The reranker already scored how well each chunk answers the question, so we reuse that score as a relevance test.

We set the threshold from data, not by feel. `scripts/calibrate_refusal.py` runs 12 questions the corpus can answer and 10 it cannot. Six of those 10 are deliberately IT-flavoured near misses, such as Jira and VPN questions. The output:

```
in-scope  min 2.93  median 6.65
out-scope max -4.65  median -10.85
gap between lowest in-scope and highest out-of-scope: 7.58
```

Any threshold between −4.65 and 2.93 separates these two sets perfectly. We chose 0.0, roughly the middle.

**3. The principles behind the approach**

**Fail early and cheaply.** The cheapest LLM call is the one you don't make. A gate that uses a score you already have costs nothing and stops the most obviously bad requests.

**Thresholds are measurements, not opinions.** Write down the data the number came from, in a script anyone can re-run. When the corpus or reranker changes, re-run it.

**4. The topic, taught properly**

The cross-encoder (`ms-marco-MiniLM-L-6-v2`) outputs a **logit**, an unbounded score where above 0 roughly means "relevant" and below 0 means "not". Passing a logit through the sigmoid function `1 / (1 + e^-x)` turns it into a number between 0 and 1:

| top score | sigmoid | example |
|---|---|---|
| 8.91 | 0.9999 | auto-close question |
| 2.58 | 0.93 | HTTP 429 + phone number question |
| 0.0 | 0.50 | our threshold |
| −4.71 | 0.009 | "How do I configure a Jira workflow?" |

So the threshold 0.0 means "the reranker thinks it is at least a coin-flip that the best chunk is relevant".

```python
top = result.final[0].score if result.stage("reranked") else None
if top is not None and top < s.min_rerank_score:
    return self._refuse(question, "retrieval_weak", sources)
```

Note the `if result.stage("reranked")`. When reranking is turned off, `final` holds RRF scores like 0.0323. Those are on a completely different scale, so comparing them to 0.0 would be meaningless. The gate is therefore skipped, and a unit test pins that behaviour.

Honest limits:
- The calibration set is only 22 questions. The gap of 7.58 is wide, but Phase 4 re-checks it on the larger golden set.
- A gate on *relevance* is not a gate on *answerability*. "Which email address should users send inbound incident emails to?" scored 6.46: the email-inbound document is highly relevant, yet it doesn't contain an address. Step 6 shows the model catching that case instead.

Common mistakes:
- Using raw cosine similarity as the gate. Cosine scores from bi-encoders cluster in a narrow band (Phase 1 measured 0.52 even for unrelated phrases), so they separate poorly.
- Picking the threshold by looking at one or two queries.

**5. How to see it working**

```bash
uv run python scripts/calibrate_refusal.py
uv run python -m rag.generation "How do I configure a Jira workflow?" --debug
```

The second prints `(refused: retrieval_weak)`, `LLM calls 0`, and the 5 chunks it *would* have sent, all with negative scores.

---

## Step 3: Parsing citations, the deterministic check

**1. What we are doing**

We split the model's paragraph into sentences ("claims") and pull out the `[n]` markers in each. We then sort the citations into valid ones (1 to 5) and invalid ones (any other number, which points at a source that doesn't exist).

**2. The approach and why we chose it**

This half of citation checking needs no LLM: it is plain string processing, free and deterministic. We do it in code because cheap checks should run before expensive ones. A claim with no valid citation is marked `unsupported` immediately and never sent to the verifier.

**3. The principles behind the approach**

**Validate model output like user input.** The model may write `[7]` when it was given 5 sources, put the marker after the full stop, write `[1, 2]` or `[1][2]`, or start a numbered list despite instructions. The parser must handle all of those. Anything it can't interpret counts as a failure, never as a pass.

**4. The topic, taught properly**

Two regexes do most of the work:

```python
_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")      # [1]  [2, 3]
# [ \t]* not \s*: a marker on the NEXT line must not be pulled onto this one.
_MARKERS_AFTER_PUNCT = re.compile(r"([.!?])((?:[ \t]*\[\d+(?:\s*,\s*\d+)*\])+)")
```

Models often write `...after 7 days. [2] Reopen within 5 days [1].` If we split on the full stop, `[2]` would land at the *start of the next sentence* and be credited to the wrong claim. `_normalise` moves markers in front of the punctuation first, giving `...after 7 days [2].` A unit test pins it:

```python
assert split_sentences("It closes after 7 days. [2] Reopen within 5 days [1].") == [
    "It closes after 7 days [2].",
    "Reopen within 5 days [1].",
]
```

That comment about `[ \t]*` exists because of a bug the tests caught. The first version used `\s*`, which also matches a newline, so a stray `[3].` on the next line was silently glued onto the previous sentence. One character class was the difference between "invalid line ignored" and "wrong citation attached".

Worked example with 5 sources, from `test_parse_claims_valid_invalid_and_duplicate_citations`:

| sentence | valid | invalid | outcome |
|---|---|---|---|
| `A is true [1][1].` | [1] | none | duplicate removed, goes to verifier |
| `B is true [2, 9].` | [2] | [9] | [9] noted, [2] goes to verifier |
| `C has none.` | none | none | `unsupported` immediately, no LLM call |

Sentences starting with "The sources do not" are flagged `is_gap=True`. They are the honest admission from prompt rule 5, they need no citation, and they don't count towards confidence.

Common mistakes:
- Splitting sentences on every `.`, which breaks on "e.g." and "step 1." The splitter reuses Phase 1's lookbehind trick for list numbers and only splits when the next word starts with a capital letter, digit or quote.
- Treating a citation as valid just because it parses. `[7]` parses fine; it just points at nothing.

**5. How to see it working**

```bash
uv run pytest tests/test_generation.py -k "citation or markers or gap or stray" -v
```

---

## Step 4: Verifying claims with an LLM

**1. What we are doing**

For every claim with a valid citation, we ask a second model (`gemini-3.5-flash`) whether the cited passage actually supports it. We send all of an answer's claims in one call. The reply is JSON: `supported`, `partial` or `unsupported`, plus a one-line reason.

**2. The approach and why we chose it**

A valid citation number only proves the model *pointed* somewhere. It doesn't prove the passage says what the sentence says. The classic failure is a real source with a twisted detail ("after 5 days [2]" when source 2 says 3). Checking that needs language understanding, so it needs a model.

Design choices:
- **One call per answer, not per claim.** This halves the latency and cost for typical 2–3 sentence answers.
- **Only the cited passages** go under each claim, not all 5 sources. The question is "does *this* source back *this* claim", which is narrower and easier to judge.
- **JSON mode** (`response_mime_type="application/json"`) makes the reply machine-readable.
- **A stronger model than the writer** (flash checks flash-lite), so the checker is not weaker than the work it checks.

**3. The principles behind the approach**

**Fail closed.** If the verifier's reply can't be parsed, or the call fails, the claims stay `unverified`. That scores the same as `unsupported`. A broken safety check must make the system *more* cautious, never wave answers through silently.

**Separate generation from evaluation.** The writer is optimised to produce fluent text; asking it "are you sure?" in the same breath tends to get "yes". A separate call with a different prompt and role is a cheap, imperfect version of having a reviewer.

**4. The topic, taught properly**

The verifier's view of claim 1 for the auto-close question:

```
<claim id="1">
  <text>A scheduled job closes resolved incidents after 3 days if the caller has not responded.</text>
  <passage source="2">A scheduled job closes resolved incidents after 3 days if the caller has not responded. ...</passage>
</claim>
```

Its reply, as shown by `--debug`:

```
1. [supported  ] cites 2  A scheduled job closes resolved incidents after 3 days if the caller has not responded.
     why: The text directly states that a scheduled job closes resolved incidents after 3 days if the caller has not responded.
```

`partial` exists because many real errors are a right idea with one wrong detail (a number, a name, a time). Scoring that as half-credit keeps it visible without treating it as a fabrication.

The parser tolerates the usual mess. It strips ```` ```json ```` fences, lowercases verdicts and skips malformed items. Any verdict outside the three allowed words is ignored, so that claim stays `unverified`:

```python
text = '```json\n{"verdicts": [{"claim": 1, "verdict": "Supported", "reason": "ok"},' \
       ' {"claim": 2, "verdict": "maybe"}, {"verdict": "supported"}]}\n```'
assert parse_verdicts(text) == {1: ("supported", "ok")}
```

**The honest weakness: self-leniency.** The writer and the checker are both Gemini, because this project currently has only a Gemini key. Models from the same family share blind spots and tend to rate their own style of output kindly. Across the 5 live answers it checked (6 factual claims), the verifier rejected nothing. That is consistent with good answers *and* with a lenient checker, and these few runs can't tell the two apart. Phase 4 measures it on the golden set. Pointing `MODEL_VERIFY` at another vendor is a one-line `.env` change.

**A second weakness: gap sentences are not checked.** A sentence like "The sources do not state how long the SLA is paused on weekends" is auto-accepted. In that live run, the claim was true *of the 5 chunks retrieved*, but `sla-definitions.md` does say SLAs follow a working schedule such as "8-5 weekdays". That chunk simply wasn't in the top 5. A statement that something is absent can only be judged against what was retrieved, not against the whole corpus.

Common mistakes:
- Letting the verifier see *all* sources. It will then say "supported" when the fact is in source 4 but the claim cited source 2, so the citation is wrong while the fact is right.
- Treating verifier failure as "probably fine".

**5. How to see it working**

```bash
uv run python scripts/phase3_examples.py --debug
uv run pytest tests/test_generation.py -k "verif or invalid" -v
```

---

## Step 5: The confidence score

**1. What we are doing**

We combine three signals into one number between 0 and 1, and label it high (≥ 0.8), medium (≥ 0.6) or low. The signals are: how relevant retrieval was, how much of the answer the verifier accepted, and how much of it carried citations.

**2. The approach and why we chose it**

```
confidence = 0.25 × retrieval + 0.55 × support + 0.20 × coverage
```

- `retrieval` = sigmoid(top rerank score). Strong retrieval makes a correct answer more likely.
- `support` = (supported + 0.5 × partial) / claims. This is the most direct evidence, so it gets the largest weight.
- `coverage` = claims with at least one valid citation / claims. An uncited claim is a hole in the paper trail.

Gap sentences are excluded from all of these, because they are not factual claims.

**3. The principles behind the approach**

**Be explicit about what a number is.** This is a *heuristic*, not a probability. "0.73" does not mean "73% chance of being right". The weights were chosen by reasoning, not fitted to data. Phase 4 checks whether they are useful, by testing whether high-confidence answers are actually right more often than low-confidence ones. That check is called **calibration**.

**4. The topic, taught properly**

Worked example (this exact case is `test_confidence_hand_example`): top rerank score 3.0, and five sentences — two supported, one partial, one uncited and unsupported, and one gap sentence.

```
retrieval = sigmoid(3.0)           = 1 / (1 + e^-3)       = 0.9526
support   = (1 + 1 + 0.5 + 0) / 4  = 2.5 / 4              = 0.625   (gap excluded)
coverage  = 3 cited / 4            = 0.75
score     = 0.25×0.9526 + 0.55×0.625 + 0.20×0.75
          = 0.2381 + 0.3438 + 0.1500                       = 0.7319  -> "medium"
```

Real outputs:
- The auto-close answer scored **1.00 (high)**: retrieval 1.00, support 1.00, coverage 1.00.
- The HTTP 429 + phone-number answer scored **0.98**. Its retrieval was weaker (top score 2.58, sigmoid 0.93), and it costs 0.25 × 0.07 = 0.02.

```python
retrieval = sigmoid(top_rerank) if top_rerank is not None else 0.5
checked = [c for c in claims if not c.is_gap]
...
score = W_RETRIEVAL * retrieval + W_SUPPORT * support + W_COVERAGE * coverage
```

If reranking is off, `retrieval` is a neutral 0.5 rather than a guess, which keeps the answer below "high" unless support and coverage are perfect.

Common mistakes:
- Using the LLM's own stated confidence ("I'm 90% sure"). Models are poorly calibrated about themselves, and the number isn't grounded in anything you can inspect.
- Showing a confidence number to users without knowing whether it's calibrated. That's why Phase 4 exists.

**5. How to see it working**

Every CLI answer ends with a line like `Confidence 0.98 (high)  retrieval 0.93 | support 1.00 | coverage 1.00`.

---

## Step 6: Refusal paths, escalation and failures

**1. What we are doing**

The `Answerer` turns every way things can go wrong into an explicit outcome with a reason. It never returns a half-checked answer. One extra rule: if any claim fails verification, it retries once with the stronger `escalate` model and keeps whichever attempt scores higher.

**2. The approach and why we chose it**

The five refusal reasons, each with its own user-facing message:

| reason | when | LLM calls |
|---|---|---|
| `no_results` | retrieval returned nothing | 0 |
| `retrieval_weak` | top rerank score < 0.0 (Step 2) | 0 |
| `model_declined` | the model replied `INSUFFICIENT_CONTEXT` | 1 |
| `generation_failed` | empty reply, or the API/network failed | 1 |
| `verification_failed` | no supported factual claim left, or confidence < 0.5 | 2–4 |

When only *some* claims fail, the answer survives with the bad sentences removed. The CLI says so: `Dropped 1 unsupported sentence(s)`. Showing a mostly-right answer minus its wrong sentence is more useful than refusing outright, and never showing the wrong sentence is the point of verification.

**3. The principles behind the approach**

**"I don't know" is a designed feature, not an error.** For an internal help-desk tool, a confident wrong answer (for example, a wrong approval rule for an emergency change) costs more than an honest "I don't know", which sends the engineer to a human.

**Escalate selectively.** Every question could go to the strongest model, but most don't need it. Paying for the big model only when the cheap one demonstrably failed is the standard cost/quality pattern, called a **model cascade**.

**Normalise external failures.** All vendor/network errors become one internal type, `LLMError`. The rest of the code never imports a vendor's exception classes.

**4. The topic, taught properly**

Live results from this phase. All are real runs from `scripts/phase3_examples.py` and the additional probe questions:

| question | top score | outcome | LLM calls |
|---|---|---|---|
| How long until a resolved incident closes automatically, and can the caller reopen it? | 8.91 | answered, confidence 1.00 | 2 |
| Who approves an emergency change? | 8.03 | answered (eCAB), 1.00 | 2 |
| What does HTTP 429 mean …, and what is our vendor's support phone number? | 2.58 | answered the 429 part + gap sentence, 0.98 | 2 |
| What is the response-time SLA in minutes for a priority 1 incident? | 8.42 | answered (15 minutes), 1.00 | 2 |
| What happens to the SLA when an incident is reopened, and how long is it paused on weekends? | 2.52 | answered first part + gap sentence, 0.98 | 2 |
| Which email address should users send inbound incident emails to? | 6.46 | refused, `model_declined` | 1 |
| How many times can an incident be reopened before it goes to the CIO? | 2.98 | refused, `model_declined` | 1 |
| How do I configure a Jira workflow? | −4.71 | refused, `retrieval_weak` | 0 |
| What is the maximum attachment size for inbound incident emails? | −0.93 | refused, `retrieval_weak` | 0 |
| Who is the on-call manager for the network team this week? | −4.27 | refused, `retrieval_weak` | 0 |

I checked the answered facts against the corpus by hand: "3 days" for auto-close and reopen, "15 minutes" for P1 response, and eCAB for emergency approval. All match. The P1 answer cited `inc-priority-matrix-copy-2019.md`, the near-duplicate that Phase 1's dedup kept instead of the current file. Same text, but the citation points users at a 2019 copy, so a dedup flaw from Phase 1 is now visible to users.

What did **not** happen live: no claim was rejected, so no sentence was dropped and escalation never triggered. Those paths are covered by unit tests with scripted model replies, for example `test_escalation_keeps_the_better_answer`, which asserts the call order `flash, flash, pro, flash`. Remember the verify model stays the same during an escalation.

The failure path *did* happen live. A request died with `RemoteProtocolError: Server disconnected without sending a response` after the SDK's own retries, and the whole run crashed. The fix:

```python
try:  # the SDK already retries transient errors; this catches the final failure
    resp = self._client.models.generate_content(
        model=model, contents=request.prompt, config=config
    )
except Exception as e:  # noqa: BLE001 - deliberately broad: normalise every SDK error
    raise LLMError(f"gemini:{model} failed: {type(e).__name__}: {e}") from e
```

The answerer turns `LLMError` into `generation_failed`, or, during verification, into `unverified` claims (fail closed). `BudgetExceeded` is deliberately *not* caught. Running out of budget is a policy decision the caller must see, not a glitch to paper over.

Common mistakes:
- Returning the draft when verification crashes ("better than nothing"). That silently turns off your safety check exactly when something is wrong.
- Escalating on every question. You pay big-model prices for answers the small model already got right.
- Catching every exception, including your own budget guard.

**5. How to see it working**

```bash
uv run python -m rag.generation "Which email address should users send inbound incident emails to?"
uv run pytest tests/test_generation.py -v
```

---

## Step 7: Running against a real API, model IDs and cost

**1. What we are doing**

We point the router at Gemini models that actually work for this account, and we track cost per answer.

**2. The approach and why we chose it**

The model list API returned 27 models, including `gemini-2.5-flash`. But the first real call failed:

```
404 NOT_FOUND. This model models/gemini-2.5-flash is no longer available to new users.
Please update your code to use models/gemini-3.5-flash-lite ...
```

A tiny "Reply with OK" call to each candidate showed `gemini-3.5-flash-lite`, `3.5-flash`, `3.8-flash` and `3.1-flash-lite` working. All three 2.5 models we probed returned 404. Because code only names *tasks* and the `.env` maps tasks to models (Phase 0), switching took four config lines and no code change.

**3. The principles behind the approach**

**"Listed" is not "callable".** Verify a model with a real request before building on it. Model IDs are configuration, not code, because vendors retire models on their schedule, not yours.

**Know what you're paying.** Gemini 3.x "thinking" models spend hidden reasoning tokens. The probe showed `gemini-3.5-flash` using 145 thought tokens to say "OK". Google bills those as output, so the adapter now counts `thoughts_token_count` towards cost.

**4. The topic, taught properly**

Estimated cost per answered question, in the runs that printed it, was $0.009–$0.014 (2 calls). That figure is **over-stated on purpose**. Gemini 3.x prices aren't in `pricing.py` yet, so they use the pessimistic fallback of $5/$25 per million tokens. The budget guard therefore stops early rather than late. Real prices go into `PRICES_PER_MTOK` once confirmed from Google's billing page. Cached re-runs cost $0.00000, as the second run of the auto-close question showed.

`generation_max_tokens = 2048` includes thinking tokens. A thinking model given a small limit can spend it all thinking and return an empty reply. The answerer treats that as `generation_failed` rather than crashing.

Common mistakes:
- Hard-coding a model name in ten files.
- Ignoring thinking tokens in cost estimates.
- Setting a tight output limit on a thinking model.

**5. How to see it working**

```bash
uv run python -m rag.generation "Who approves an emergency change?"
```

The last line shows the model, the number of LLM calls and the estimated cost. Run it twice: the second time the cost is $0.00000.

---

## Interview Questions & Answers

### Concept questions

**1. What does "grounded generation" mean, and why does it matter?**
Grounded generation means the model answers only from passages you supply, instead of from what it memorised in training. It matters because LLMs sound equally confident whether they're right or wrong, so you can only trust an answer you can check against a source. In my project, the model receives five numbered source passages and must cite one after every sentence, and it replies with a fixed token when the sources don't contain the answer. That turns "trust the model" into "check the citation".

**2. What is a hallucination in a RAG system, and where can it come from?**
A hallucination is a statement presented as fact that the sources don't support. In RAG it comes from three places. Retrieval can miss the right passage, so the model fills the gap from memory. The model can blend facts from two passages incorrectly. Or it can twist a detail, such as a number or a time. My system handles each in a different place: a retrieval gate for the first, and claim-level citation checking and verification for the other two.

**3. Why check citations at all? Isn't citing enough?**
A citation is just a claim about where a fact came from. The model can cite a real source while misstating what it says, or cite a source number that doesn't exist. I check in two layers. Code checks that every number points at a real source and that every sentence has one. A second LLM call checks whether the cited passage actually supports the sentence. Unchecked citations are worse than none, because they make wrong answers look trustworthy.

**4. Why split verification into a code step and an LLM step?**
The code step is free, instant and deterministic. It catches structural problems: missing citations, out-of-range numbers like [7] when there are five sources, duplicates. Only claims that pass it go to the LLM, which handles the part that needs language understanding: does this passage say this. Cheap checks first means you never pay a model to tell you something a regex could.

**5. What does "fail closed" mean, and where do you use it?**
Fail closed means that when a safety check itself breaks, the system becomes more cautious, not less. In my verifier, if the reply isn't valid JSON or the API call fails, the claims are marked "unverified", which scores the same as unsupported, and the answer is usually refused. The opposite, fail open, would show unchecked answers exactly when something is broken, which is the worst moment to drop your guard.

**6. How do you decide when to say "I don't know"?**
There are four routes to a refusal. Before any LLM call, if the best chunk's reranker score is below 0, nothing relevant was found. After generation, if the model itself says the sources are insufficient. If the API fails. And after verification, if no factual claim survived or confidence is below 0.5. Each has a reason code, so I can count them separately in evaluation and tell "retrieval missed" apart from "model unsure".

**7. What's a model cascade, and how does your system use one?**
A cascade sends every request to a cheap model first and only escalates to a stronger, more expensive model when the cheap result fails a check. My generator is gemini-3.5-flash-lite. If any of its claims fails verification, I retry once with gemini-3.8-flash and keep whichever attempt has higher confidence. This keeps the average cost close to the cheap model's while still giving hard questions a second chance.

**8. Why is temperature set to 0?**
For a help-desk answer, consistency matters more than variety: the same question should get the same answer. Temperature 0 makes outputs close to deterministic, which also makes the disk cache meaningful and evaluations repeatable. It doesn't guarantee correctness. It just removes randomness as a source of variation.

### Project questions

**9. Walk me through what happens when someone asks a question.**
Retrieval returns the top 5 chunks from hybrid search plus reranking. If the best rerank score is below 0, I refuse without calling an LLM. Otherwise flash-lite writes a paragraph with a citation after every sentence. Code splits it into claims and checks the citation numbers. Flash then judges each claim against only the passages it cites. If any claim fails, I retry once with a stronger model. Finally I compute confidence and either return the supported sentences with their sources, or refuse with a reason.

**10. How did you choose the refusal threshold?**
I wrote a calibration script that runs 12 answerable questions and 10 unanswerable ones and prints the top reranker score for each. Six of the unanswerable ones were deliberately near-domain, like Jira and VPN questions. The lowest answerable score was 2.93 and the highest unanswerable was −4.65, so any threshold in that gap separated them. I picked 0.0. I'm clear that 22 questions is a small sample, and Phase 4 re-checks it on the golden set.

**11. Give an example where the retrieval gate wasn't enough.**
"Which email address should users send inbound incident emails to?" scored 6.46, well above the threshold, because the inbound-email document is highly relevant. But it doesn't contain an address. The model correctly replied INSUFFICIENT_CONTEXT, so the system refused with "model_declined". That's why I have refusal points at different stages: relevance and answerability are different questions.

**12. How is your confidence score computed, and is it a probability?**
It's 0.25 × sigmoid of the top rerank score, plus 0.55 × the share of claims the verifier supported (partial counts half), plus 0.2 × the share of claims with a valid citation. It is not a probability. The weights are hand-chosen, and I say so in the code and the docs. For example, a top score of 3.0 with two supported claims, one partial and one uncited gives 0.73, which is "medium". Phase 4 checks calibration: whether high-confidence answers are actually right more often.

**13. What real bug did you find while building this phase?**
Two, in fact. A unit test caught that my citation regex used `\s*`, which also matches a newline. A stray `[3]` on the next line got glued onto the previous sentence's citations, so one character class meant a wrong citation silently attached. Then in the first live run, a network drop ("server disconnected") crashed the whole program. I normalised all vendor errors into one LLMError type and made the answerer turn it into a "generation_failed" refusal, or "unverified" claims during verification.

**14. What happened when you first called Gemini?**
The model list API showed gemini-2.5-flash, but the actual call returned 404 "no longer available to new users". I probed each candidate with a one-word request, found the 3.x models worked and the 2.5 ones didn't, and switched by changing four lines in .env. No code changed, because the code only asks for tasks like "generate" or "verify", never model names. The lesson: verify a model with a real call, and keep model IDs in config.

**15. Why does your verifier use a different model from your generator?**
The checker should be at least as capable as the writer, otherwise it can't catch the writer's mistakes. So flash-lite writes and the larger flash checks. I'd prefer a different vendor entirely, because models from the same family share blind spots and tend to rate their own style of text kindly. I only have a Gemini key right now, so I document that as a known weakness. Switching is a one-line .env change.

### Harder follow-ups

**16. Your verifier rejected nothing in its live runs. Is that good?**
It checked six claims across five live answers and accepted all six, which can't tell me much on its own. It's consistent with the answers being good, and the ones I checked by hand were. But it's also consistent with a lenient checker, especially since both models are Gemini. To tell them apart I need answers I know are wrong. In Phase 4 I'll plant some deliberately wrong drafts and measure how many the verifier catches. Until then, "zero rejections" is not evidence that verification works.

**17. What can your system still get wrong even when every check passes?**
Three things. First, the "The sources do not…" sentences are auto-accepted. In one live run the model said the sources didn't cover weekend SLA behaviour, which was true of the five retrieved chunks but not of the whole corpus: a definitions file mentions "8-5 weekdays" schedules. Second, it can be faithful to an outdated source. The P1 answer cited a 2019 duplicate of the priority matrix, because Phase 1's dedup kept the wrong copy. Third, the verifier itself can be wrong. Verification checks faithfulness to the sources, not truth in the world.

**18. How would you make the confidence score trustworthy?**
I'd calibrate it against labelled data. Bucket answers by score, then measure the actual correctness rate per bucket. In a calibrated system, answers scored around 0.8 are right about 80% of the time. If they're not, I'd refit the weights, for example with logistic regression on the three signals, against Phase 4's golden set. I'd also check whether one signal adds nothing, and drop it. Until then, I'd show the label to users rather than the raw number.

**19. Your threshold is 0.0 on a reranker logit. What happens if you change the reranker?**
The threshold becomes meaningless. Each cross-encoder has its own score scale, and even the same model fine-tuned differently shifts it. That's why the threshold lives in config with a comment pointing at the calibration script, and why the gate is skipped entirely when reranking is off, since RRF scores like 0.03 are on a different scale. A reranker change must come with a calibration re-run, and in a production setup I'd make that a CI check.

**20. Why not let the model refuse on its own, without a retrieval gate?**
Three reasons. Cost: the gate stopped three questions with zero LLM calls. Reliability: a model handed five somewhat-related chunks is tempted to stitch together an answer, while a gate based on a score it never sees can't be talked round. Security: if a retrieved chunk contains injected instructions, the safest chunk is one that never reaches the model. The model's own refusal is the second line of defence, not the only one.

**21. What would you change to scale this to thousands of questions a day?**
Run verification asynchronously or stream the answer with a "checking" state, because two sequential LLM calls dominate latency. Cache by normalised question as well as exact prompt. Batch the verifier across concurrent requests. Track the refusal rate per reason as a production metric, since a spike in retrieval_weak usually means a content gap, not a model problem. And move escalation behind a per-tenant budget, so one heavy user can't burn the shared spend.

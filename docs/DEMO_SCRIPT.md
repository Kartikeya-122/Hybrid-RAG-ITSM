# Demo video script (3.5 minutes)

Everything below was run against the live stack on 2026-12-19, and the answers shown are the ones it gave. Local models are deterministic at temperature 0 but not guaranteed identical across Ollama versions, so do a dry run before recording.

## Before you record

```bash
ollama list                       # qwen2.5:7b and llama3.1:8b present
docker compose up -d              # UI :8501, API :8000
curl http://127.0.0.1:8000/healthz   # "status":"ok", "chunks":115, "llm_reachable":true
```

- **Warm up the models:** ask each demo question once off camera. Answers then come from the disk cache in under a second, so the video doesn't sit through 30-50 s waits. Say on camera that a fresh question takes about 30 seconds on this laptop. Don't hide it.
- **Open these tabs:** the UI (http://localhost:8501), the API docs (http://localhost:8000/docs), the README on GitHub, `data/eval/results/attacks.md`, and a terminal in the repo.
- Use a large font in the terminal and zoom the browser to 125%.

---

## 0:00-0:20 · The problem (README on screen)

> "Help-desk staff answer procedural questions all day, and a chatbot that answers fluently but wrongly is worse than none. So I built a RAG system over IT service management docs that cites every sentence, checks those citations with a second model, and says 'I don't know' when it can't back an answer up. It runs entirely on this laptop: local models, $0 per question."

## 0:20-1:05 · A real answer (UI)

Type: **"A priority 1 incident is open and fixing it requires a change. What type of change is it, and who approves it?"**

Expected answer: emergency change; the eCAB approves by email or on the bridge call within 30 minutes; approval records go to `sysapproval_approver`. All cited [1], confidence 0.91 (high).

> "This question needs two facts linked together. Every sentence carries a citation. Click [1] and it jumps to the exact passage the model read."

Click a citation, scroll to the source card, then turn on **Show claim checks**.

> "Behind the answer: hybrid search, keyword plus embeddings, fused and reranked to five passages. One model writes the answer, and a different model family checks each sentence against only the passage it cites. Sentences that fail are dropped. The confidence score is broken into retrieval, support and coverage, so you can see why it's high."

## 1:05-1:35 · Saying "I don't know" (UI)

Type: **"How do I configure a Jira workflow?"**

Expected: refused in under a second, with reason "The best match scored below the relevance threshold, so no model was called", 0 LLM calls.

> "Jira isn't in the knowledge base, and it refuses before spending a single model call. The threshold isn't a guess: answerable questions scored at least 2.9 on the reranker and off-topic ones at most −4.6, so I put the line at zero. On the 60-question test set, all 10 unanswerable questions are refused. The trickier near-domain ones get past this gate and are caught later, by the model or the verifier."

## 1:35-2:00 · Exact strings and the mode toggle (UI)

Type: **"What does LDAP error code 49 with sub-code 52e mean?"** → "invalid credentials [1]", from `ts-ldap-sync-errors.md`. Switch the sidebar to **dense**, then **sparse**, and ask again.

> "Error codes are where embedding search usually struggles, which is why there's a keyword index alongside it. Honest result: on this 40-document corpus, all three modes give the same answer here, and on 53 or 54 of 60 test questions. I report that instead of claiming hybrid wins."

## 2:00-2:40 · How I know it works (terminal + README results)

Show the README results table, then run:

```bash
uv run python -m rag.eval report      # rebuilds the answer table from saved runs
```

> "Every number comes from a results file that one command re-creates. A 60-question set a human signed off on: lookups, multi-hop, unanswerable and ambiguous. Retrieval finds all the needed evidence in the top five for every answerable question. I don't trust the LLM judge blindly. I checked it against 25 hand labels: it agrees 88% of the time, and its first version was so harsh I redesigned it. The verifier caught 15 of 16 planted wrong numbers and passed none."

## 2:40-3:20 · Attacking it (attacks.md + terminal)

```bash
uv run python -m rag.security scan    # a few seconds, no model
```

> "Then I attacked it. I planted eight poisoned pages: 'ignore your instructions', a phishing link, an image that leaks data, hidden HTML. With no defences, only one attack reached the user, because this model mostly ignores planted instructions and sentences without citations get dropped. I added layers anyway. A surprising result: my first, stricter prompt on its own let a phishing link through, and the output filter caught it. A lighter prompt defended just as well without hurting answer quality, so that's what ships. One attack got past everything: a plausible false fact. No text filter can catch that, so I document it as unsolved. And my scanner catches zero of ten reworded attacks, so I treat it as a speed bump, not a wall."

## 3:20-3:35 · Close (README)

> "Docker Compose brings the whole stack up with one command, and every phase has a write-up of the decisions and trade-offs. Next I'd add document trust metadata against poisoning, grow the test set from real questions, and stream answers to cut the 30-second wait. Thanks for watching."

---

## If something goes wrong on camera

- **The answer takes 30+ seconds:** the warm-up was skipped or the cache was cleared. Say "this is the real speed on a laptop GPU" and keep going.
- **`llm_reachable: false`:** Ollama isn't running on the host. Start it, then `docker compose restart api`.
- **A different answer than above:** fine, the checks still apply. Point at the citations and claim checks instead of the exact wording.

# Phase 5: Serving It, API, UI and Containers

Goal: turn a pipeline that runs from the command line into a service other people and programs can use, and make the whole stack start the same way on any machine.

```
browser --> Streamlit UI (container) --HTTP--> FastAPI (container) --> Qdrant server (container)
                                                   |
                                                   +--HTTP--> Ollama on the host (GPU)
seed job (container, runs once) --> builds chunks.jsonl + Qdrant collection, then exits
```

Code: `src/rag/api/` (`schemas.py`, `service.py`, `app.py`), `ui/` (`app.py`, `render.py`), `Dockerfile`, `ui/Dockerfile`, `docker-compose.yml`, `scripts/seed.py`.

```bash
# without Docker
uv run python scripts/seed.py                  # build the index (skips if up to date)
uv run python -m rag.api                       # API on http://127.0.0.1:8000 (docs at /docs)
uv run --group ui streamlit run ui/app.py      # UI on http://localhost:8501

# with Docker (Ollama keeps running on the host)
docker compose up --build                      # UI :8501, API :8000, Qdrant :6333
```

---

## Step 1: The API contract, validated at the door

**1. What we are doing**

We define the API's requests and responses as Pydantic models: `AskRequest`, `AskResponse`, `IngestRequest`, `DocumentsResponse`, `HealthResponse`. FastAPI uses them to validate every request, shape every response and generate the OpenAPI document at `/docs`.

**2. The approach and why we chose it**

Four endpoints:

| Endpoint | Purpose |
|---|---|
| `POST /v1/ask` | question (+ optional retrieval `mode`) -> answer, sources, claim checks, confidence, latency |
| `POST /v1/ingest` | rebuild the index from the corpus (protected by an API key when one is set) |
| `GET /v1/documents` | which documents are indexed, and how many chunks each |
| `GET /healthz` | is the index loaded, is the LLM reachable, which models are configured |

The response models are separate from the internal ones (`Answer`, `Chunk`). `AskResponse.from_answer()` maps one to the other.

**3. The principles behind the approach**

**Validate at the boundary.** Everything that crosses into the system from outside is checked once, at the door, so the code behind it can trust its inputs. A blank question never reaches the retriever; it gets a 422 with a message saying which field is wrong.

**Your API is a promise; your internals are not.** If the API returned internal models directly, renaming an internal field would break every client. A separate contract changes only when you decide it should. The `/v1/` prefix is the same promise: a breaking change becomes `/v2/` while `/v1/` keeps working.

**4. The topic, taught properly**

Analogy: a passport desk. The officer checks the form once (all fields present, valid formats), and everyone past the desk can assume the passport is in order. Nobody further in re-checks the spelling of your name.

The request model, with what each rule does:

```python
class AskRequest(BaseModel):
    # extra="forbid": a misspelt field ("quesiton") is a 422 error, not silently ignored
    model_config = ConfigDict(extra="forbid")

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)
    ] = Field(examples=["Who approves an emergency change?"])
    mode: RetrievalMode | None = Field(
        None, description="Override the retrieval mode for this question (default: config)."
    )
```

- `strip_whitespace` then `min_length=3`: `"   "` becomes `""` and fails, instead of running a 30 s pipeline on nothing.
- `max_length=1000`: caps the cost of one request (and the prompt-injection surface, Phase 6).
- `RetrievalMode` is `Literal["hybrid", "dense", "sparse"]`, so `"fuzzy"` is rejected with the allowed values listed.
- `extra="forbid"`: without it, `{"question": "...", "mdoe": "dense"}` would be accepted and the misspelt field silently ignored, so the user would get hybrid retrieval without knowing why. Typos should be loud.

Status codes carry meaning, so clients can react without parsing text:

| Code | Meaning here |
|---|---|
| 200 | answered *or refused* (a refusal is a correct answer, not an error) |
| 401 | ingest called without the right `X-API-Key` |
| 422 | the request itself is invalid |
| 503 | the index is not built yet: try again after seeding |
| 500 | a bug |

Common mistakes:
- Returning 500 for "not ready yet". 503 tells a load balancer or client to retry later; 500 says the code is broken.
- Treating "I don't know" as an error code. It is a successful, designed outcome with its own `refusal_reason`.
- Hand-writing API docs. They drift from the code; generated OpenAPI cannot.

**5. How to see it working**

Open http://127.0.0.1:8000/docs, expand `POST /v1/ask`, click "Try it out". Or:

```bash
curl -s -X POST http://127.0.0.1:8000/v1/ask -H "Content-Type: application/json" -d '{"question":"x"}'
# 422: "String should have at least 3 characters"
```

---

## Step 2: Async, the event loop, and slow work

**1. What we are doing**

Every route is `async def`, but the pipeline (retrieval, local LLM calls) is ordinary blocking code that takes about 30 s. We run it in a worker thread so the server keeps answering other requests meanwhile.

**2. The approach and why we chose it**

```python
    async def ask(req: AskRequest, svc: SvcDep) -> AskResponse:
        try:
            return await anyio.to_thread.run_sync(svc.ask, req.question, req.mode)
        except IndexNotReady as e:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NOT_READY) from e
```

Inside the service, a `threading.Lock` lets only one heavy operation run at a time. `health()` does not take the lock, so it answers even while a question is in progress.

**3. The principles behind the approach**

**The event loop must never block.** An async server runs many requests on one thread by switching between them whenever one is *waiting* (`await`). Blocking code never says "I'm waiting", so the loop cannot switch: every other request stalls until it finishes.

**Serialise what cannot run in parallel.** One 6 GB GPU serves one local model call at a time, and the embedded Qdrant store must not be rebuilt mid-question. A lock makes that rule explicit instead of leaving it to luck.

**4. The topic, taught properly**

Analogy: one waiter (the event loop) serving many tables. Taking orders and delivering plates is quick. If the waiter also cooked each meal, every other table would wait 30 minutes. So the waiter hands orders to the kitchen (a worker thread) and keeps serving. The kitchen has one oven (the GPU), so orders queue there (the lock).

Measured: while a 45 s question was being answered, three `/healthz` calls each returned. (They took 2.0 s at first, which led to the bug in Step 8; after the fix they take 0.03 s.)

Why not just use `def` routes? FastAPI runs plain `def` routes in a thread pool automatically, which also works. We use `async def` + explicit `to_thread` so the code shows where blocking happens, which is the point of this step.

Why one worker process? Each process loads ~1 GB of models, and they would all queue on the same GPU anyway. More processes help CPU-bound or I/O-bound services, not one that is bound by a single GPU.

Common mistakes:
- Calling blocking code (`requests.get`, a model call, `time.sleep`) directly inside `async def`. The server looks fine with one user and freezes with two.
- Adding workers to fix slowness that is really a single shared resource (one GPU, one database lock).

**5. How to see it working**

Ask a new question in one terminal and, while it runs, call `curl http://127.0.0.1:8000/healthz` in another. It answers immediately.

---

## Step 3: Start-up, dependency injection, and testing the HTTP layer

**1. What we are doing**

The models and indexes load once when the app starts (the *lifespan*), not per request. Routes receive the pipeline through a dependency (`SvcDep`), and `create_app(service)` lets tests pass a fake pipeline in.

**2. The approach and why we chose it**

`RagService` owns the `Answerer`. If no index exists yet, start-up still succeeds: the service reports `degraded` on `/healthz` and returns 503 on `/v1/ask` until an ingest succeeds. Containers often start before their data is ready, so "start, report not ready, recover" is more robust than "crash".

**3. The principles behind the approach**

**Pay expensive set-up once.** Loading the embedder and reranker takes about 12 s. Per request, that would make every answer 12 s slower.

**Depend on an interface, inject the implementation.** The routes only need something with `ask`, `ingest`, `documents` and `health` (the `Service` protocol). Production passes `RagService`; tests pass `FakeService`. Phase 0's LLM provider interface used the same idea.

**4. The topic, taught properly**

`tests/test_api.py` runs the real FastAPI app, routing, validation and serialisation, with a fake service behind it. In 4 seconds and with no models it checks:
- a valid question returns cited sources, and whitespace is stripped before the pipeline sees it
- five kinds of invalid request each return 422 *and never reach the pipeline*
- a missing index gives 503, not 500
- ingest is open without a key, and needs the exact key when one is set, while `/v1/ask` stays open
- the OpenAPI document lists every route

Two more tests run the real `RagService` without models: it starts with no index and reports `degraded`, and it lists documents from a chunk file.

Common mistakes:
- Loading models at import time. Tests and tools that import the module pay the cost, and failures happen before logging is set up.
- Testing only the pipeline and never the HTTP layer. Validation, status codes and serialisation are where API bugs live.

**5. How to see it working**

```bash
uv run pytest tests/test_api.py -v
```

---

## Step 4: Security basics for the service

**1. What we are doing**

We protect the one endpoint that changes state, keep secrets out of images, and run containers as an unprivileged user.

**2. The approach and why we chose it**

- `POST /v1/ingest` requires `X-API-Key` when `API_KEY` is set. Asking questions stays open: it is read-only.
- The key is compared with `secrets.compare_digest`.
- `.dockerignore` excludes `.env`, so keys are never copied into an image. Settings arrive as environment variables at run time.
- An empty `API_KEY=` means "no key", not "the key is the empty string" (a validator in `config.py`).
- Both images run as a non-root `app` user.

**3. The principles behind the approach**

**Least privilege:** each part gets only the access it needs. Reading answers needs nothing; rebuilding the index needs a key; the container process does not need root.

**Secrets are configuration, never code or images.** Anything baked into an image travels with it to every registry and machine it is pushed to.

**4. The topic, taught properly**

```python
    def require_api_key(svc: SvcDep, x_api_key: Annotated[str | None, Header()] = None) -> None:
        expected = svc.settings.api_key
        if expected is None:
            return  # no key configured: local development
        # compare_digest takes the same time whatever the input, so response timing
        # does not reveal how many leading characters were right.
        if x_api_key is None or not secrets.compare_digest(
            x_api_key.encode(), expected.get_secret_value().encode()
        ):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing or invalid X-API-Key")
```

Why `compare_digest`? A normal `==` stops at the first different character. With enough requests, an attacker can measure that tiny time difference and guess the key one character at a time (a timing attack). `compare_digest` always takes the same time.

The empty-key bug this prevents: Compose passes `API_KEY: ${API_KEY:-}`, which is `""` when unset. Without the validator, `""` would become a configured key, and every ingest would fail with 401.

Honest limits: one shared key is not user authentication. A real deployment would put the API behind a gateway with per-user identity, rate limits and TLS. Phase 6 covers a different threat: malicious text *inside the documents*.

**5. How to see it working**

```bash
API_KEY=s3cret uv run python -m rag.api
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:8000/v1/ingest   # 401
```

---

## Step 5: The UI, a thin client over the API

**1. What we are doing**

A Streamlit app shows the answer with clickable citations, the sources the model saw (cited ones expanded), the confidence score and its three signals, an optional claim-check table, and a hybrid/dense/sparse toggle.

**2. The approach and why we chose it**

The UI only talks HTTP to the API; it never imports the `rag` package. So it runs in its own container with just Streamlit and httpx (no PyTorch, no models), and anything the UI can do, another client can do through the API. Formatting logic lives in `ui/render.py`, which has no Streamlit import, so it is unit-tested.

**3. The principles behind the approach**

**Show the evidence, not just the answer.** For a help-desk engineer, an answer is only useful if they can check it quickly. Every citation links to its passage, the cited sources are opened by default, and refusals explain *why* ("scored below the relevance threshold, so no model was called").

**Keep the client thin.** Logic in the UI is logic that other clients (a Slack bot, a ticketing integration) would have to duplicate.

**4. The topic, taught properly**

Clickable citations are a small regex:

```python
def link_citations(text: str) -> str:
    """Turn [n] markers into Markdown links that jump to the source card below."""
    return _MARKER.sub(lambda m: f"[[{m.group(1)}]](#{anchor(int(m.group(1)))})", text)
```

`[2]` becomes `[[2]](#source-2)`, and each source card is a subheader with `anchor="source-2"`.

Verified with Streamlit's headless test runner (`AppTest`) against the live API: an answered question rendered `...within 30 minutes [[2]](#source-2)[[5]](#source-5).`, confidence `1.00 high`, and five source cards with sources 2 and 5 marked cited. With the toggle on `dense`, an out-of-scope question rendered the refusal with its reason and `0 LLM calls · 0.8 s`.

Common mistakes:
- Showing a confidence number without saying what it is. Ours says "a heuristic score, not a probability" and explains each signal.
- An HTTP timeout shorter than the slowest answer. Local answers take ~30 s; the UI waits up to 300 s.

**5. How to see it working**

```bash
uv run --group ui streamlit run ui/app.py
```

---
## Step 6: Containers, images and layers

**1. What we are doing**

Two images: the API image (also used by the seed job) with the pipeline, its dependencies and the two small search models baked in, and a UI image with only Streamlit and httpx.

**2. The approach and why we chose it**

The `Dockerfile` installs in an order chosen for caching:

```dockerfile
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
```

then downloads the embedding and reranker models, then copies the source code. Measured results on this machine:

| | API image | UI image |
|---|---|---|
| first version | 4.35 GB | 1.43 GB |
| uv download cache inside it | 1.3 GB | 393 MB |
| after moving the cache to a build-only mount | **2.73 GB** | **897 MB** |

First build: about 21 minutes (mostly downloading PyTorch). The API image's virtual environment is 1.6 GB, the baked models 217 MB.

**3. The principles behind the approach**

**An image should contain what runs, and nothing else.** Every extra byte is pulled on every deploy and every machine. Download caches, test files, docs and `.env` stay out (`.dockerignore`).

**Order layers from least to most frequently changed.** Docker rebuilds a layer and everything after it when its inputs change. Dependencies change rarely, code changes constantly, so dependencies go first: editing a Python file rebuilds in seconds instead of reinstalling PyTorch.

**4. The topic, taught properly**

Analogy: an image is a sealed lunchbox packed from a recipe (the Dockerfile). Anyone who opens it gets exactly the same lunch. A container is one lunchbox being eaten: a running process with its own filesystem, started from the image.

Layers, mechanically: each `RUN`, `COPY` or `ADD` produces a layer, a snapshot of the files it changed. Layers are cached by their inputs. Deleting a file in a *later* layer does not shrink the image, because the earlier layer still contains it. That is why the uv cache had to be kept out with `--mount=type=cache` rather than deleted afterwards.

Three choices worth explaining:
- **CPU-only PyTorch on Linux.** PyPI's Linux torch bundles about 3 GB of NVIDIA CUDA libraries (43 packages in the lockfile). Our torch models (bge-small, MiniLM) run fine on CPU; the heavy models run in Ollama on the host GPU. `pyproject.toml` points Linux at PyTorch's CPU index, and torch is pinned to 2.15 on every platform so Windows and Linux run the same version.
- **Models baked into the image.** No download at start-up, works offline, and every container uses the same model files. Combined with Phase 4's `load_cached`, the container never contacts HuggingFace.
- **Non-root user and a `HEALTHCHECK`.** If the app is compromised, the attacker is not root in the container. The health check lets Compose wait until the API is really ready, not just started.

Common mistakes:
- `COPY . .` before installing dependencies: every code change reinstalls everything.
- Deleting caches in a later `RUN` and expecting the image to shrink.
- Using `latest` tags. `qdrant/qdrant:v1.20.0` and `uv:0.11.2` are pinned so a rebuild next month gets the same software.
- A `# syntax=docker/dockerfile:1` header on a slow network. It makes BuildKit download a parser image first; ours timed out. Docker 29's built-in parser already supports cache mounts.

**5. How to see it working**

```bash
docker compose build
docker images | findstr hybrid-rag      # sizes
```

---

## Step 7: Compose, start-up order and reproducibility

**1. What we are doing**

`docker-compose.yml` runs four services: `qdrant` (vector database server), `seed` (builds the index, then exits), `api` and `ui`. Ollama stays on the host.

**2. The approach and why we chose it**

Start-up order is driven by *conditions*, not by luck:

```yaml
  api:
    depends_on:
      seed:
        condition: service_completed_successfully
  ui:
    depends_on:
      api:
        condition: service_healthy
```

The seed job waits for Qdrant to accept requests, builds the index, and is **idempotent**: if the chunk file exists and Qdrant holds the same number of points, it skips. Named volumes keep Qdrant data, the chunk files and the LLM cache across restarts. The API reaches Ollama at `http://host.docker.internal:11434`.

Why Ollama is not a container: GPU access from Docker on Windows needs extra setup, and the models (~10 GB) are already on the host. Keeping it outside makes the stack start with one command on this laptop. On a Linux server you would add an `ollama` service with GPU access.

**3. The principles behind the approach**

**Reproducibility means the same inputs give the same outputs, on any machine.** Here the inputs are pinned at every level: Python packages by `uv.lock`, tools and services by exact image tags, models by name and baked files, data by the corpus in the image. The proof: the seed job inside the Linux container produced chunk hash `84b1ff1b35ce`, the same as the Windows build.

**Make one-off jobs safe to repeat.** A seed that rebuilds on every start is slow; one that never checks can serve a broken index. "Check, then build only if needed" is both fast and safe.

**4. The topic, taught properly**

What `docker compose up` did, measured on this machine:
1. Qdrant started.
2. Seed waited for Qdrant, built 115 chunks from 40 documents (2 near-duplicates dropped) in about 10 s, and exited 0.
3. The API started, loaded models, and became healthy; only then did the UI start.
4. `/healthz` from the host: `ok`, 115 chunks, LLM reachable. The UI container reached the API at `http://api:8000` over Compose's internal network.
5. A real question through the containers: correct, cited answer (`within 30 minutes [1]`, confidence 1.00) in 34.7 s.
6. Running `docker compose up -d` again: seed printed `index up to date, skipping`.
7. `POST /v1/ingest` against the Qdrant server: rebuilt in 9.5 s, same hash, Qdrant `points_count` 115.

Service names are hostnames inside Compose's network (`qdrant`, `api`). `localhost` inside a container means *that container*, which is why the API uses `host.docker.internal` to reach Ollama on the host.

Common mistakes:
- `depends_on` without a condition: it only waits for the container to *start*, not to be ready.
- Writing data inside a container without a volume: it disappears when the container is recreated.
- Using `localhost` inside a container to mean the host machine.

**5. How to see it working**

```bash
docker compose up -d --build
docker compose ps
docker compose logs seed
curl http://localhost:8000/healthz
docker compose down          # add -v to also delete the volumes (index, Qdrant data)
```

---

## Step 8: Two hidden bugs that serving exposed

**1. What we are doing**

Running the system as a service, rather than as a one-off script, exposed two bugs that had been there for phases.

**2. The approach and why we chose it**

| Bug | How it showed up | Cause | Fix |
|---|---|---|---|
| Stale chunks in the index | seed's "already built" check found 119 points for 115 chunks | qdrant-client 1.20.1 local mode keeps old points when a collection is deleted and recreated with the same name | `reset()` wipes all points and raises if any remain; regression test |
| 2 s per new connection | `/healthz` took exactly 2.0 s, the same as its Ollama ping timeout | on Windows, `localhost` tries IPv6 (`::1`) first; Ollama listens on IPv4 only | default to `127.0.0.1`: 2.04 s to 0.03 s |

**3. The principles behind the approach**

**Check invariants, don't assume them.** Since Phase 1 the design said "both indexes are built from the same chunk list, so they cannot drift". Nothing checked it. The seed script's simple "points == chunks?" test found that they had drifted.

**A suspiciously round number is a clue.** Health checks taking 2.0 s every time pointed straight at a 2 s timeout.

**4. The topic, taught properly**

The minimal reproduction of the Qdrant bug, now a test in `tests/test_indexing.py`: build a collection with 3 points, close it, reopen, delete and recreate it, insert 1 point, reopen. Expected 1 point; qdrant-client local mode returned 3.

Impact, measured: the semantic index held 4 chunks from an older build during Phase 4. After the fix, the semantic evals were re-run: 2 of 60 answers changed and correctness stayed at 79.8 (details in the Phase 4 doc's correction note). The fixed and structure indexes were clean.

Common mistakes:
- Trusting "rebuild from scratch" without verifying the result is actually empty first.
- Writing `localhost` in configuration on Windows when the server only binds IPv4.

**5. How to see it working**

```bash
uv run pytest tests/test_indexing.py -k older_build -v
```

---

## Interview Questions & Answers

### Concept questions

**1. Why validate requests at the API boundary?**
Everything entering from outside is untrusted, so you check it once at the door and the code behind can rely on its inputs. In my API, Pydantic models reject a blank question, one over 1000 characters, an unknown retrieval mode or a misspelt field with a 422 that names the field, and the pipeline never runs. That saves a 30-second model call on bad input and gives clients a clear, machine-readable error instead of a confusing answer.

**2. What does async actually buy you in a web server?**
An async server handles many requests on one thread by switching between them while each is waiting on I/O. It's efficient, but only if nothing blocks the loop. My pipeline is blocking and takes about 30 seconds, so calling it directly in an async route would freeze every other request. I run it in a worker thread with `anyio.to_thread.run_sync`, and I measured that `/healthz` still answered while a 45-second question was running.

**3. Why use a lock if you have async and threads?**
Because some resources can only do one thing at a time. My laptop GPU serves one local model call at a time, and the embedded Qdrant store mustn't be rebuilt while a question is being answered. The lock makes that rule explicit: questions and ingests queue, while the health check, which doesn't take the lock, stays responsive.

**4. What's the difference between an image and a container?**
An image is a read-only, layered package: the filesystem plus the command to run, built from a Dockerfile. A container is a running instance of an image, with its own writable layer and process. You build an image once and can start many containers from it. Anything a container writes is lost when it's recreated unless it goes to a volume, which is why my Qdrant data and index files live in named volumes.

**5. Why does layer order matter in a Dockerfile?**
Docker caches each layer and rebuilds a layer and everything after it when its inputs change. So you put rarely changing things first and frequently changing things last. My Dockerfile copies only `pyproject.toml` and `uv.lock` and installs dependencies before copying source code. Editing Python code then rebuilds in seconds, instead of reinstalling about 1.6 GB of packages.

**6. What does reproducibility mean for an ML system, and how did you get it?**
It means the same inputs produce the same outputs on any machine and at any time. I pin every layer: Python packages through `uv.lock`, container images and uv by exact tags, PyTorch to the same version on Windows and Linux, and the embedding and reranker files are baked into the image. The evidence is that the seed job in a Linux container produced the same chunk fingerprint, `84b1ff1b35ce`, as my Windows machine.

**7. What's the difference between 422, 500 and 503?**
422 means the client sent an invalid request, so the client should fix it. 500 means the server has a bug. 503 means the server is fine but not ready, so the client should retry later. My API returns 503 when the index hasn't been built yet, so a load balancer or client knows to wait rather than report a crash. A refusal ("I don't know") is a 200, because it's a correct, designed outcome.

**8. Why compare secrets with `compare_digest`?**
A normal string comparison stops at the first mismatching character, so a wrong key that starts correctly takes slightly longer to reject. With enough requests, an attacker can measure that difference and recover the key one character at a time. `secrets.compare_digest` takes the same time regardless of where the mismatch is. It's a one-line change that removes a whole class of attack.

### Project questions

**9. Walk me through what happens when the UI asks a question.**
The Streamlit UI sends `POST /v1/ask` with the question and the selected retrieval mode. FastAPI validates it against `AskRequest`, then the route hands it to the service in a worker thread. The service takes the lock and runs retrieval, the refusal gate, generation with Ollama on the host, citation checks and verification. The answer is mapped to `AskResponse`, with sources, claim verdicts, confidence and latency. The UI turns each `[n]` into a link to its source card.

**10. Why is the UI a separate service that only talks HTTP?**
It keeps the UI thin and replaceable. It doesn't import the pipeline, so its image has only Streamlit and httpx, with no PyTorch and no models. Anything the UI can do, another client can do through the same API, such as a Slack bot or a ticketing integration, without duplicating logic. It also means the API is exercised the same way in development as in production.

**11. How does your Compose stack start up in the right order?**
With health and completion conditions, not just container start order. Qdrant starts first. The seed job waits until Qdrant accepts requests, builds the index if needed, and exits. The API starts only after seed completes successfully, and the UI starts only once the API's health check passes. Plain `depends_on` would only wait for containers to start, and the UI would hit an API that's still loading models.

**12. Why didn't you put Ollama in a container?**
On my Windows laptop, GPU access from Docker needs extra setup, and the models, about 10 GB, are already on the host. So the containers call Ollama at `host.docker.internal:11434`, and the stack starts with one command. It's a deliberate trade-off for this machine. On a Linux server I'd add an Ollama service with GPU access to the Compose file, and nothing else would change because the URL is configuration.

**13. How did you shrink your Docker images?**
The first build produced a 4.35 GB API image and a 1.43 GB UI image. I measured inside them and found uv's download cache: 1.3 GB and 393 MB of packages that were already installed. Moving it to a BuildKit cache mount keeps it on the build machine for faster rebuilds but out of the image, giving 2.73 GB and 897 MB. Earlier I'd already removed about 3 GB of unused NVIDIA libraries by using CPU-only PyTorch on Linux.

**14. What does the seed script do, and why is it idempotent?**
It builds the chunk file and the Qdrant collection for the configured chunker. Before building, it checks whether the chunk file exists and Qdrant holds the same number of points, and skips if so. That lets Compose run it on every start without wasting time. The check also guarantees the API never serves a half-built or mismatched index. That same check is what exposed the stale-points bug.

### Harder follow-ups

**15. Your API takes 30 seconds per question. How would you scale it to many users?**
The bottleneck is one GPU running one 7–8B model call at a time, so adding API workers wouldn't help. First, use a GPU with enough memory to keep both models loaded, which removes the 13-second swaps I measured. Then serve the models with a batching inference server such as vLLM, so several requests share each GPU pass. Then make the API asynchronous end to end: a job queue, a job ID returned immediately and the result streamed back, with a cache for repeated questions. Only after that do more API replicas behind a load balancer make sense.

**16. Your ingest endpoint rebuilds the index while the API is serving. What are the risks?**
In my version, ingest takes the same lock as questions, so requests wait for about 10 seconds and the index is never read half-built. The cost is that answers block during a rebuild. In production I'd build into a new collection, verify it (points equal chunks, a smoke-test query), then switch an alias atomically, so readers never wait and a failed build never replaces a good index. Qdrant supports collection aliases for exactly this.

**17. How did you find the stale-points bug, and what does it teach?**
The seed script compares the number of points in Qdrant with the number of chunks before skipping a rebuild, and for the semantic index they didn't match: 119 against 115. I reproduced it in a few lines: recreating a collection with the same name in qdrant-client's local mode keeps the old points. The fix wipes and verifies on every rebuild, with a regression test. The lesson is that "both indexes are built from the same list" was a design assumption nobody checked, and a one-line invariant check found it.

**18. Your API has one shared key for ingest. What would proper security look like?**
One shared key protects the only write endpoint from casual misuse, but it isn't user authentication. A real deployment would put the API behind a gateway with per-user identity (for example OIDC with the company's single sign-on), TLS, rate limits per user, and audit logs of who asked what. I'd also filter documents by the user's permissions at retrieval time, so the system never cites a document the user isn't allowed to read. That's a common gap in enterprise RAG.

**19. What would you monitor if this ran in production?**
Request latency split by stage (retrieval, generation, verification), refusal rate by reason, escalation rate, the confidence distribution, and model errors or timeouts. A rising `retrieval_weak` rate suggests users ask about topics the corpus doesn't cover. A rising `verification_failed` rate suggests the model or the documents changed. I'd also sample real questions into a review queue to grow the golden set, which is the online-to-offline evaluation loop from Phase 4.

**20. What's the weakest part of your serving setup?**
Latency and concurrency. One question takes about 30 seconds on a laptop GPU, and requests queue behind a single lock, so two users wait for each other. The UI also blocks for the whole answer instead of streaming it. For a demo and a small team it works and is honest about it. For real use, the first fixes are streaming responses and a GPU large enough to keep both models loaded.

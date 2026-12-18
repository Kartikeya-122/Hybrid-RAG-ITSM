# Phase 0: Project Setup

Phase 0 builds no RAG yet. It builds the *floor* the RAG stands on: a reproducible environment, typed configuration, a swappable LLM layer, and tests that cost nothing to run. Every later phase imports from what we build here.

> **Update (Phase 4):** an `OllamaProvider` was added and is now the default for every task (`provider` can be `ollama`, `gemini` or `anthropic`). The routing idea taught here is what made that a one-adapter change: see [Phase 4, Step 8](phase-04-evaluation.md#step-8-going-local-and-the-operational-lessons).

Files covered: `pyproject.toml`, `.env.example`, `.gitignore`, `Makefile`, `src/rag/config.py`, `src/rag/logging_setup.py`, `src/rag/llm/*`, `tests/*`.

---

## Step 1: Repository structure and tooling

**1. What we are doing**

We create the repo layout, pin Python 3.12, and pick tools: `uv` for dependencies and virtualenvs, `pytest` for tests, `ruff` for lint and formatting, and a `Makefile` so everything is one command (`make test`). The code lives in `src/rag/`, tests in `tests/`, corpus in `data/corpus/`, eval data in `evals/`.

**2. The approach and why we chose it**

| Option | Pros | Cons |
|---|---|---|
| `uv` + `pyproject.toml` + lockfile (chosen) | Very fast, one lockfile, manages Python versions | Newer than pip/poetry |
| pip + requirements.txt | Universal | No lockfile semantics, no separate dev group |
| poetry | Mature | Slower, heavier |

We use the `src/` layout (`src/rag/`) rather than a top-level `rag/` folder. We pin Python 3.12 rather than the machine's 3.14 because ML libraries (torch, sentence-transformers) publish wheels for new Python versions late.

**3. The principles behind the approach**

*Reproducibility*: a teammate (or you in six months) must get the same environment from one command. A lockfile records exact versions of every transitive dependency. *Separation of concerns*: the `src/` layout forces you to install the package to import it, so tests exercise the installed code the way users would, and you can't accidentally import from the working directory. *One entry point per task*: a Makefile is documentation that executes.

**4. The topic, taught properly**

Analogy: a lockfile is a recipe that lists exact brands, not just "flour". Without it, "works on my machine" is a matter of luck.

Mechanics: `pyproject.toml` declares *what you want* (`pydantic>=2.7`). `uv sync` resolves that to exact versions, writes `uv.lock`, and installs into `.venv`. The dev group (`[dependency-groups] dev`) holds tools that production images don't need.

From this repo, `pyproject.toml`:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
markers = ["live: calls a real paid API (deselected by default)"]
addopts = "-m 'not live'"
```

This is a safety rail: any test that would call a real paid API gets the `live` marker and is skipped unless you ask for it with `pytest -m live`.

Common mistakes: committing `.venv`; forgetting to commit `uv.lock`; unpinned Python versions; putting secrets in config files that get committed.

**5. How to see it working**

```bash
uv sync          # creates .venv and installs everything
make test        # expect: 13 passed
make lint        # expect: All checks passed!
```

---

## Step 2: Typed configuration and secrets

**1. What we are doing**

`src/rag/config.py` loads settings from environment variables and a git-ignored `.env` file into a validated Pydantic `Settings` object. API keys are held as `SecretStr`. `.env.example` is committed as a template; `.env` never is.

**2. The approach and why we chose it**

| Option | Verdict |
|---|---|
| `os.getenv` scattered through code | No validation, typos fail late, hard to find all settings |
| A YAML/JSON config file | Fine for non-secrets, but tempts people to commit keys |
| `pydantic-settings` + `.env` (chosen) | Typed, validated at startup, one place, env vars override |

**3. The principles behind the approach**

*Fail fast*: a malformed `MODEL_JUDGE=anthropic` (missing model) should crash at startup with a clear error, not in the middle of a 40-minute eval. *Twelve-factor config*: configuration that varies between environments (dev, CI, Docker) lives in environment variables, not code. *Secrets hygiene*: a secret must be hard to leak by accident, so `SecretStr` prints as `**********` in logs and reprs.

**4. The topic, taught properly**

Intuition: settings are the dials on a machine. You want all dials on one panel, labelled, with limits, and you don't want the master key engraved on the panel.

Mechanics. Our most important idea is *task routing*. Instead of code saying "call Gemini Flash", code says "I need to `generate`", and config maps tasks to models:

```python
class ModelRef(BaseModel, frozen=True):
    provider: Provider
    model: str

    @classmethod
    def parse(cls, value: str) -> ModelRef:
        provider, sep, model = value.partition(":")
        if not sep or not model:
            raise ValueError(f"Expected 'provider:model', got {value!r}")
        return cls(provider=provider, model=model)
```

`partition(":")` splits at the first colon only, so model names that contain colons would still work. The `Provider` type is a `Literal["gemini", "anthropic"]`, so `openai:gpt` is rejected by Pydantic. A `field_validator` runs `ModelRef.parse` on all four `MODEL_*` settings, so bad values fail when `Settings()` is built. `model_for(task)` looks up `model_<task>` and parses it.

Why it matters: to move answer generation from Gemini to Claude you edit one line of `.env`. No code changes, no redeploy of logic.

Common mistakes: reading `.env` in tests (we pass `_env_file=None` in the `settings` fixture so a developer's real keys can't leak into tests); logging the whole settings object with plain strings for secrets; defaulting a secret to a real value.

**5. How to see it working**

```bash
uv run pytest tests/test_config.py -v
```

Expect 8 passing tests, including `test_secrets_are_masked` and the parametrized rejection of `openai:gpt`.

---

## Step 3: The LLM provider interface

**1. What we are doing**

`src/rag/llm/base.py` defines one abstract class, `LLMProvider`, with a single method `complete(model, request) -> LLMResponse`. `gemini.py` and `anthropic.py` are adapters that translate it to each vendor SDK. The rest of the system only ever sees `LLMRequest` and `LLMResponse` (Pydantic models).

**2. The approach and why we chose it**

| Option | Pros | Cons |
|---|---|---|
| Call the vendor SDK directly everywhere | Least code today | Vendor lock-in; changing provider means editing every call site |
| A framework (LangChain etc.) | Many providers built in | Large dependency, heavy abstraction, harder to teach and debug |
| Own thin interface (chosen) | ~40 lines per provider, fully understood, easy to fake in tests | We maintain the adapters |

Trade-off: our interface only supports plain text in, text out, plus token counts. Tool calling and streaming are not covered; we add them only if a phase needs them.

**3. The principles behind the approach**

*Dependency inversion*: high-level code (generation, evaluation) depends on an abstraction, not a concrete vendor. *Adapter pattern*: each vendor SDK has its own request shape, response shape and error types, and the adapter hides that. *Anti-corruption layer*: vendor types (like Gemini's `usage_metadata`) never leak past the adapter, so a vendor SDK upgrade touches one file.

**4. The topic, taught properly**

Analogy: a travel power adapter. The laptop (our code) has one plug shape; each country (vendor) has a different socket; the adapter handles the difference.

The contract:

```python
class LLMProvider(ABC):
    name: str

    @abstractmethod
    def complete(self, model: str, request: LLMRequest) -> LLMResponse: ...
```

The Anthropic adapter (`src/rag/llm/anthropic.py`) shows the translation work: Anthropic takes `system` as a separate argument, requires `max_tokens`, and returns a list of content blocks, so the adapter joins the text blocks and maps `usage.input_tokens` to our `input_tokens`. The Gemini adapter does the same job with `GenerateContentConfig` and `usage_metadata`. Both import their SDK *lazily* inside `__init__`, so importing the package, or running tests, doesn't pay SDK start-up cost or require keys.

Notice `temperature=0.0` as the default: for evaluation we want repeatable answers. (Temperature 0 reduces but doesn't fully eliminate nondeterminism on hosted models.)

Common mistakes: letting SDK exception types leak into business code; building the abstraction too wide too early (guessing at features you don't need); forgetting that vendors count tokens differently, so cost estimates are approximate.

**5. How to see it working**

You need a key in `.env` for a live call. Then:

```bash
uv run python -c "from rag.config import Settings; from rag.llm import LLMRouter, LLMRequest; r=LLMRouter(Settings()); print(r.complete('generate', LLMRequest(prompt='Say hi in 3 words')))"
```

Expect a printed `LLMResponse` with text, token counts and a tiny `cost_usd`. Without a key you get `ValueError: GEMINI_API_KEY is not set`, which is the intended fail-fast behaviour.

---

## Step 4: Router, response cache and budget guard

**1. What we are doing**

`src/rag/llm/router.py` wraps the providers with three behaviours: it picks the model by *task*, it caches identical requests on disk, and it refuses to spend past `BUDGET_USD`.

**2. The approach and why we chose it**

*Why a disk cache*: evaluation re-runs the same prompts over and over while we tweak other parts. A cache keyed on (model + full request) makes re-runs free and results repeatable. *Alternative*: Redis or a database. For one developer, files are simpler and need no service. *Why a budget guard*: a bug that loops over 50 questions × 9 configs can burn real money; a counter that raises `BudgetExceeded` makes that failure cheap.

| Concern | Our version | Production version |
|---|---|---|
| Cache | JSON files on disk | Shared Redis/DB with TTLs; provider-side prompt caching |
| Budget | In-process counter | Per-tenant quotas, gateway-enforced limits, alerts |
| Prices | Hand-maintained table in `pricing.py` | Read from vendor billing/usage data |

**3. The principles behind the approach**

*Idempotent computations can be memoized*: with temperature 0 and the same input, we treat the call as a pure function. The cache key must include everything that affects the output (model, prompt, system prompt, temperature, max tokens), otherwise you serve wrong answers. *Cost as a first-class constraint*: in LLM systems cost is a runtime resource like memory; guard it in code, not by hope. *Pessimistic fallback*: an unknown model is priced high so the guard stops early rather than late.

**4. The topic, taught properly**

Analogy: a switchboard operator who knows which department to connect you to, keeps notes on questions already answered, and stops taking calls when the day's budget is gone.

The cache key:

```python
key = hashlib.sha256(f"{ref}|{request.model_dump_json()}".encode()).hexdigest()
```

`ref` is `provider:model`, and `request.model_dump_json()` serializes every field of the request, so changing any one produces a different hash. Hand-worked example: two calls with prompt `"same"` for task `generate` produce the same key and the second is a cache hit (cost `0.0`, `cached=True`); the same prompt for task `judge` uses a different model, so a different key, and a real call.

Cost: `(input_tokens × in_price + output_tokens × out_price) / 1,000,000`. For `claude-haiku-5-5` at the table's $1.00 per million input tokens, a call with 2,000 input tokens and 300 output tokens at $5.00 per million output costs `(2000×1.00 + 300×5.00)/1e6 = $0.0035`. These prices are estimates in `pricing.py` and must be checked against the vendor's current pricing before trusting totals.

Important honesty note: the guard checks the budget *before* a call, so the final call can overshoot slightly. That's a deliberate simplification.

Common mistakes: cache keys that omit a parameter; caching nondeterministic (temperature > 0) calls and then believing results are "stable"; never invalidating the cache after changing a prompt template (the prompt text is in the key, so this is handled, but changes to *retrieved context* are too, since context is part of the prompt).

**5. How to see it working**

```bash
uv run pytest tests/test_router.py -v
```

Expect 5 passing tests: routing to the right model, cache hit on repeat, separate caches per model, budget refusal with zero provider calls, and cost maths including the fallback price.

---

## Step 5: Logging and testing without a paid LLM

**1. What we are doing**

`logging_setup.py` configures consistent logs. `llm/fake.py` provides `FakeProvider`, a deterministic stand-in used by all tests, plus a `live` pytest marker for the few tests that may call real APIs.

**2. The approach and why we chose it**

*Alternatives*: mock with `unittest.mock` (flexible, but brittle and unreadable at scale), or record/replay real responses (realistic, but needs keys to record). A hand-written fake that implements the same interface is simple and shows off why the interface exists: swapping a provider for a fake needs zero changes to the code under test.

**3. The principles behind the approach**

*Tests must be fast, free and deterministic*, or people stop running them. *Test your logic, not the vendor*: we can't unit-test whether Gemini is smart, but we can test that our router caches, routes and enforces budget. Later, quality is tested by the *evaluation suite*, which is a different kind of test (statistical, not pass/fail).

**4. The topic, taught properly**

Analogy: crash-test dummies. You test the car's safety systems without risking a person.

```python
class FakeProvider(LLMProvider):
    name = "fake"

    def __init__(self, reply="fake answer"):
        self._reply = reply
        self.calls = []

    def complete(self, model, request):
        self.calls.append((model, request))
        ...
```

It records every call in `self.calls`, so tests can assert *what was sent* (for example `fake.calls[0][0] == "claude-haiku-5-5"` proves routing worked) and *how many calls happened* (the cache test asserts `len(fake.calls) == 1`). `reply` can be a function, so later phases can make the fake answer differently per prompt.

Logging: we silence `httpx`/`httpcore` below WARNING because HTTP client logs are noisy and can include request details. We log task, model and cost per call, never prompts or keys.

Common mistakes: tests that secretly call a real API and pass only on the developer's machine; asserting on exact LLM wording; logging prompts that contain user data.

**5. How to see it working**

```bash
make test
```

Expect `13 passed` in well under a second, with no network access needed.

---

## Interview Questions & Answers

### Concept questions

**1. Why put an abstraction layer between your code and an LLM vendor?**
Because the vendor is the part most likely to change: prices, quality, rate limits and outages all differ. With an interface, switching generation from Gemini to Claude is a one-line config change instead of edits at every call site. It also lets me test with a fake instead of paying for calls. In this project the `LLMProvider` interface has one method, and each vendor lives in a single adapter file.

**2. What is the adapter pattern?**
It converts one interface into another that callers expect. Each vendor SDK has its own request shape, response shape and errors. My `AnthropicProvider` takes our `LLMRequest`, calls Anthropic's `messages.create`, and maps the result back into our `LLMResponse`, so nothing vendor-specific escapes that file.

**3. Why use Pydantic for configuration?**
It validates types and formats when the app starts, so a mistake like `MODEL_JUDGE=anthropic` (no model) fails immediately with a clear error. It also gives me `SecretStr`, which masks API keys in logs and reprs.

**4. Why are secrets kept in `.env` and not in code?**
Anything committed to Git lives in history forever, even if deleted later, and public repos get scraped for keys within minutes. So `.env` is git-ignored and I commit `.env.example` with empty values to document what's needed.

**5. What does a lockfile do, and why commit it?**
It records the exact version of every dependency, including transitive ones, so everyone installs the identical environment. Without it, "works on my machine" can come from a library that updated overnight.

**6. What does temperature control, and why default to 0 here?**
Temperature controls how random the model's token sampling is. At 0 it nearly always picks the most likely token, so outputs are as repeatable as possible, which matters for evaluation and caching. It's not a guarantee of identical output on hosted models, so I treat repeatability as "close", not "exact".

**7. What is a cache key, and what must it include?**
The key must contain every input that can change the output, otherwise you serve stale or wrong results. Mine hashes the provider, model and the full serialized request, including prompt, system prompt, temperature and max tokens.

**8. Why do tests use a fake provider instead of calling the real API?**
Real calls are slow, cost money, need keys and aren't deterministic. A fake that implements the same interface lets me test my own logic (routing, caching, budget) in milliseconds. Model quality is tested separately by the evaluation suite in Phase 4.

**9. What is the difference between unit tests and evaluation for an LLM system?**
Unit tests check deterministic code and give pass or fail. Evaluation measures the quality of non-deterministic output statistically over a set of questions. You need both: tests tell you the plumbing works, evals tell you whether the answers are any good.

### Project questions

**10. Why task routing instead of just configuring one model?**
Different jobs need different trade-offs. Answer generation can use a cheap fast model, while judging citations benefits from a stricter one. Code asks for a task (`generate`, `judge`, `verify`, `escalate`) and config decides the model, so I can tune cost and quality per job without touching code.

**11. Why did you write your own thin provider layer instead of using LangChain?**
I'm using this project to learn how the pieces work, and a 40-line adapter per vendor is easy to understand, debug and test. A framework adds a large dependency and abstractions that can hide what's actually sent to the model. The trade-off is that I maintain the adapters and only support what I need.

**12. Why a budget guard in a portfolio project?**
Eval runs multiply calls: 50 questions across several configurations is hundreds of requests, and a bug in a loop could cost real money. The guard raises `BudgetExceeded` once spend crosses a limit. It also demonstrates treating cost as a runtime constraint, which is a real production concern.

**13. Why Python 3.12 and `uv`, when 3.14 was installed?**
ML libraries like torch publish compatible builds for new Python versions late, so a very new interpreter risks install failures. `uv` pins the version, resolves quickly and produces a lockfile.

**14. Why are models named as `provider:model` strings?**
It's one string that carries both pieces, easy to set in an environment variable and to validate. `ModelRef.parse` splits it into a typed object and rejects unknown providers at startup.

**15. How is your cache different from a production setup?**
Mine writes JSON files locally, which is fine for one developer. Production would use a shared store such as Redis with expiry, and would also use the provider's own prompt caching to cut cost on long repeated prefixes. I'd also have to think about whether cached answers could be stale if the underlying documents change.

**16. What would you change before using this layer in production?**
Add retries with exponential backoff and timeouts, handle rate limits, add streaming, track cost from real billing data instead of a hand-maintained price table, add per-user quotas, and emit metrics and traces. I'd also redact sensitive data from logs.

### Harder follow-ups

**17. Your budget check happens before the call. What's wrong with that?**
A single large call can overshoot the limit, and concurrent requests could all pass the check at once. In production I'd reserve an estimated cost before dispatching, use an atomic shared counter, and cap `max_tokens` so the worst case is bounded. For a single-threaded dev tool the simple version is acceptable, and I documented it as a simplification.

**18. Can caching hide bugs in your evaluation?**
Yes. If the cache key misses an input, the eval will report stable numbers that aren't real. Also, after changing a prompt the cache is correctly bypassed because the prompt is in the key, but I'd still clear the cache before the final reported run so every number comes from fresh calls.

**19. If temperature is 0, is it safe to treat LLM calls as pure functions for caching?**
Not strictly. Hosted models can still vary due to batching, floating-point nondeterminism or silent model updates. Caching is a pragmatic choice that gives repeatability in my own runs, but it means my numbers describe the model as it behaved when cached, which is why final results should be re-run fresh and the model version recorded.

**20. How would you add a third provider, say OpenAI, and what could go wrong?**
Add `OpenAIProvider` implementing `complete`, add `"openai"` to the `Provider` literal, add prices, and register it in the router. What can go wrong is subtle differences: system prompt handling, token counting, how max tokens is defined, and error types. The test suite should include contract tests that run the same assertions against every provider's fake.

**21. Why is "no secrets in logs" harder than it sounds?**
Secrets leak through places you don't expect: exception messages that include request headers, debug logging of HTTP clients, and printing the settings object. I use `SecretStr` and quiet the HTTP loggers, but a production setup would add log scrubbing and secret scanning in CI.

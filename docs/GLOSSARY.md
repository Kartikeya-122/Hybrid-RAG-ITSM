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

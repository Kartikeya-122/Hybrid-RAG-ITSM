# Answer evaluation

Re-run with `uv run python -m rag.eval answers --strategy S --mode M`, then `uv run python -m rag.eval report`. Judge and verifier are LLMs (see models below), so treat small differences as noise.

| config | correctness (answerable) | correct / partial / wrong / false refusal | no-answer refused | ambiguous acceptable | faithfulness | citation precision | LLM calls | est. cost $ | median s* | complete |
|---|---|---|---|---|---|---|---|---|---|---|
| fixed / hybrid+rerank | 82.1 (n=42) | 29 / 11 / 0 / 2 | 10/10 | 75.0 (n=8) | 86.3 | 93.3 | 165 | 0.000 | 1.32 | yes |
| semantic / hybrid+rerank (defended-light) | 81.0 (n=42) | 26 / 16 / 0 / 0 | 10/10 | 62.5 (n=8) | 77.7 | 96.8 | 170 | 0.000 | 0.85 | yes |
| semantic / hybrid+rerank (defended) | 70.2 (n=42) | 21 / 17 / 3 / 1 | 10/10 | 62.5 (n=8) | 76.6 | 98.0 | 165 | 0.000 | 0.83 | yes |
| semantic / hybrid+rerank | 79.8 (n=42) | 26 / 15 / 0 / 1 | 10/10 | 68.8 (n=8) | 78.5 | 98.0 | 162 | 0.000 | 0.81 | yes |
| structure / dense+rerank | 76.2 (n=42) | 25 / 14 / 2 / 1 | 10/10 | 68.8 (n=8) | 83.7 | 98.0 | 161 | 0.000 | 0.77 | yes |
| structure / hybrid+rerank | 75.0 (n=42) | 24 / 15 / 2 / 1 | 10/10 | 68.8 (n=8) | 81.9 | 98.0 | 165 | 0.000 | 0.81 | yes |
| structure / sparse+rerank | 76.2 (n=42) | 25 / 14 / 2 / 1 | 10/10 | 75.0 (n=8) | 80.8 | 98.0 | 161 | 0.000 | 0.85 | yes |

\* Wall time per question in that run. LLM replies served from the disk cache take under a second, so this is not a latency measurement once a run has been repeated. Faithfulness and correctness come from the LLM judge; see `judge_check-*.md` for how often it agrees with human labels.

Models: generate `ollama:qwen2.5:7b`, verify `ollama:llama3.1:8b`, escalate `ollama:llama3.1:8b`, judge `ollama:llama3.1:8b`

Judge design: split

## Confidence calibration (answerable questions that were answered)

| config | high: n, mean correctness | medium | low |
|---|---|---|---|
| fixed / hybrid | 36, 88.9 | 4, 62.5 | 0, - |
| semantic / hybrid | 40, 82.5 | 2, 50.0 | 0, - |
| semantic / hybrid | 37, 73.0 | 4, 62.5 | 0, - |
| semantic / hybrid | 39, 83.3 | 2, 50.0 | 0, - |
| structure / dense | 38, 81.6 | 3, 33.3 | 0, - |
| structure / hybrid | 37, 81.1 | 4, 37.5 | 0, - |
| structure / sparse | 38, 81.6 | 3, 33.3 | 0, - |

## Refusal reasons

- fixed / hybrid: {'model_declined': 4, 'retrieval_weak': 9, 'verification_failed': 2}
- semantic / hybrid: {'model_declined': 3, 'retrieval_weak': 8, 'verification_failed': 1}
- semantic / hybrid: {'model_declined': 3, 'retrieval_weak': 8, 'verification_failed': 2}
- semantic / hybrid: {'model_declined': 5, 'retrieval_weak': 8, 'verification_failed': 1}
- structure / dense: {'model_declined': 4, 'retrieval_weak': 9}
- structure / hybrid: {'model_declined': 4, 'retrieval_weak': 9}
- structure / sparse: {'model_declined': 4, 'retrieval_weak': 9}

# Judge agreement with human labels

Run 2026-12-17T12:01:25Z, judge `ollama:llama3.1:8b`, labels `data/eval/judge_labels.jsonl`. Re-run with `uv run python -m rag.eval judge-check`.

| measure | value |
|---|---|
| correctness grade matches human | 86% of 14 answers |
| sentence support matches human | 77% of 22 sentences |
| lenient errors (passed an unsupported sentence) | 0 |
| harsh errors (failed a supported sentence) | 5 |
| unsupported sentences caught | 2 of 2 |

Small sample: one answer is 7% of the correctness figure. Disagreements:

- L01: judge partial [True, False], human correct [True, True]
- M01: judge partial [True, False, False], human correct [True, True, True]
- M10: judge partial [False], human correct/partial [True]
- A02: judge partial [False, True, False], human partial/incorrect [True, True, False]

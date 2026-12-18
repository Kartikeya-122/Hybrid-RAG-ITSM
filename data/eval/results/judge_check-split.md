# Judge agreement with human labels

Run 2026-12-18T05:49:21Z, judge `ollama:llama3.1:8b` (split design), labels `data/eval/judge_labels.jsonl`. Re-run with `uv run python -m rag.eval judge-check`.

| measure | value |
|---|---|
| correctness grade matches human | 88% of 25 answers |
| sentence support matches human | 79% of 38 sentences |
| lenient errors (passed an unsupported sentence) | 1 |
| harsh errors (failed a supported sentence) | 7 |
| unsupported sentences caught | 1 of 2 |

Small sample: one answer is 4% of the correctness figure. Disagreements:

- L08: judge partial [True, True, False], human partial/incorrect [True, False, True]
- L12: judge partial [True], human correct [True]
- M01: judge partial [False, True, True], human correct [True, True, True]
- M03: judge partial [False], human partial [True]
- M06: judge correct [False, True], human correct [True, True]
- A02: judge partial [False, True, False], human partial/incorrect [True, True, False]
- L15: judge correct [True], human partial [True]
- M02: judge partial [True, False, True], human correct/partial [True, True, True]
- M08: judge correct [False, True], human correct [True, True]

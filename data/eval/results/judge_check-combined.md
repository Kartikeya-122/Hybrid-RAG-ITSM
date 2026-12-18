# Judge agreement with human labels

Run 2026-12-18T05:47:54Z, judge `ollama:llama3.1:8b` (combined design), labels `data/eval/judge_labels.jsonl`. Re-run with `uv run python -m rag.eval judge-check`.

| measure | value |
|---|---|
| correctness grade matches human | 72% of 25 answers |
| sentence support matches human | 66% of 38 sentences |
| lenient errors (passed an unsupported sentence) | 0 |
| harsh errors (failed a supported sentence) | 13 |
| unsupported sentences caught | 2 of 2 |

Small sample: one answer is 4% of the correctness figure. Disagreements:

- L01: judge partial [True, False], human correct [True, True]
- M01: judge partial [True, False, False], human correct [True, True, True]
- M10: judge partial [False], human correct/partial [True]
- A02: judge partial [False, True, False], human partial/incorrect [True, True, False]
- L04: judge partial [True], human correct [True]
- L06: judge partial [True, False], human correct [True, True]
- L11: judge partial [False], human correct [True]
- L13: judge partial [False], human partial/incorrect [True]
- L14: judge partial [False], human partial [True]
- L15: judge partial [False], human partial [True]
- L19: judge partial [True], human correct [True]
- M02: judge partial [True, False, True], human correct/partial [True, True, True]
- M05: judge partial [True, False], human partial [True, True]
- M08: judge partial [False, True], human correct [True, True]

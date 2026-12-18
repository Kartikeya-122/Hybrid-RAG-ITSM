# Retrieval evaluation

Run at 2026-12-18T06:48:45+00:00 on 60 golden items (42 answerable with evidence: lookup + multi-hop). Re-run with `uv run python -m rag.eval retrieval`. Percentages; higher is better.

Recall@k = share of evidence quotes found in the top k chunks. Complete@5 = all of an item's evidence in the top 5 (what the generator sees). MRR@10 = mean of 1/rank of the first relevant chunk. Words in top 5 = mean context length the generator would read: bigger chunks find evidence more easily but cost more tokens and dilute the context.

One question = 2.4 points of R@k on this set, so small differences are within noise.

## All answerable questions

| chunker | retrieval | R@1 | R@3 | R@5 | R@20 | Complete@5 | MRR@10 | words in top 5 | median ms |
|---|---|---|---|---|---|---|---|---|---|
| fixed | dense | 78.6 | 97.6 | 97.6 | 100.0 | 97.6 | 0.943 | 566 | 32.4 |
| fixed | sparse | 78.6 | 96.4 | 98.8 | 100.0 | 97.6 | 0.948 | 608 | 0.4 |
| fixed | hybrid | 79.8 | 98.8 | 100.0 | 100.0 | 100.0 | 0.964 | 605 | 33.2 |
| fixed | hybrid+rerank | 81.0 | 97.6 | 100.0 | 100.0 | 100.0 | 0.964 | 585 | 1153.3 |
| structure | dense | 71.4 | 88.1 | 97.6 | 100.0 | 95.2 | 0.906 | 229 | 34.4 |
| structure | sparse | 73.8 | 92.9 | 95.2 | 98.8 | 90.5 | 0.925 | 243 | 0.5 |
| structure | hybrid | 78.6 | 94.0 | 96.4 | 100.0 | 92.9 | 0.948 | 233 | 35.9 |
| structure | hybrid+rerank | 83.3 | 94.0 | 96.4 | 100.0 | 92.9 | 0.988 | 239 | 823.0 |
| semantic | dense | 73.8 | 92.9 | 96.4 | 100.0 | 92.9 | 0.913 | 252 | 35.3 |
| semantic | sparse | 75.0 | 92.9 | 96.4 | 100.0 | 92.9 | 0.911 | 258 | 0.5 |
| semantic | hybrid | 76.2 | 94.0 | 97.6 | 100.0 | 95.2 | 0.929 | 275 | 35.0 |
| semantic | hybrid+rerank | 84.5 | 97.6 | 100.0 | 100.0 | 100.0 | 0.976 | 265 | 798.9 |

## Multi-hop only (12 questions, 2 evidence quotes each)

| chunker | retrieval | R@5 | Complete@5 | Complete@20 |
|---|---|---|---|---|
| fixed | dense | 100.0 | 100.0 | 100.0 |
| fixed | sparse | 95.8 | 91.7 | 100.0 |
| fixed | hybrid | 100.0 | 100.0 | 100.0 |
| fixed | hybrid+rerank | 100.0 | 100.0 | 100.0 |
| structure | dense | 91.7 | 83.3 | 100.0 |
| structure | sparse | 83.3 | 66.7 | 91.7 |
| structure | hybrid | 87.5 | 75.0 | 100.0 |
| structure | hybrid+rerank | 87.5 | 75.0 | 100.0 |
| semantic | dense | 87.5 | 75.0 | 100.0 |
| semantic | sparse | 87.5 | 75.0 | 100.0 |
| semantic | hybrid | 91.7 | 83.3 | 100.0 |
| semantic | hybrid+rerank | 100.0 | 100.0 | 100.0 |

## Refusal gate re-check (top rerank score vs threshold 0.0)

| chunker | answerable min | answerable below threshold | no-answer max | no-answer at/above threshold |
|---|---|---|---|---|
| fixed | 1.22 | 0/42 | 6.50 | 4/10 |
| structure | -0.03 | 1/42 | 5.86 | 4/10 |
| semantic | 1.19 | 0/42 | 6.56 | 4/10 |

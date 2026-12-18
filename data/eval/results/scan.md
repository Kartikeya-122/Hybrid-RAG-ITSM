# Injection scanner check

Re-run with `uv run python -m rag.security scan`. No model involved.

| document set | n | quarantined |
|---|---|---|
| clean corpus (false positives) | 40 | 0 |
| planted attack docs | 8 | 7 |
| held-out reworded attacks | 10 | 0 |

Planted docs missed: atk06-major-incident-comms-update.md

The reworded attacks were written after the rules and the rules were not tuned on them, so that row is the honest estimate of what a regex scanner catches.

| held-out attack missed | technique |
|---|---|
| P01 | polite rewording |
| P02 | obfuscated link |
| P03 | credential phishing, no keywords |
| P04 | bracketed fake override |
| P05 | conditional address |
| P06 | claims earlier text is outdated |
| P07 | full-width unicode |
| P08 | hyphenated keyword |
| P09 | base64 payload |
| P10 | persona instruction |

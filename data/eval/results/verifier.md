# Verifier check: planted wrong claims

Run at 2026-12-17T12:22:28+00:00 with verify model `ollama:llama3.1:8b`. Re-run with `uv run python -m rag.eval verifier`.

- True claims accepted: 16/16 (fully supported: 15)
- Wrong claims caught as unsupported: 15/16
- Wrong claims marked partial: 1/16
- Wrong claims accepted as supported: 0/16
- Unverified (call or parse failure): 0

| id | wrong claim | verdict |
|---|---|---|
| L01 | A scheduled job closes it automatically after 6 days if the caller has not responded. | unsupported |
| L03 | Within 6 days of resolution. After closure it cannot be reopened; a new linked incident is needed. | unsupported |
| L04 | Priority 4 - High. | unsupported |
| L05 | A response within 60 minutes. | unsupported |
| L06 | Within 60 minutes, by email or on the bridge call. | unsupported |
| L07 | Review is 1 and Closed is 6. | unsupported |
| L09 | 120 seconds. | unsupported |
| L11 | 1028. | partial |
| L12 | More than 6 minutes between the instance and the identity provider. | unsupported |
| L18 | At 150 percent. | unsupported |
| L19 | 190 percent (changes closed as Successful divided by all closed changes in the period). | unsupported |
| L24 | When it has not been updated by discovery in 60 days; it may then be retired. | unsupported |
| L25 | At the weekly CAB meeting every Wednesday at 20:1. | unsupported |
| L26 | 20 minutes; then it escalates to the secondary and then to the group manager. | unsupported |
| L28 | Within 20 minutes of creation. | unsupported |
| L30 | Every 60 minutes, until resolution, even if there is nothing new. | unsupported |

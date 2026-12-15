# Reopening Incidents

A resolved incident may be reopened by the caller within 3 days of resolution. After closure, no reopening is possible and a new incident must be created and linked using `parent_incident`.

## What happens on reopen

State returns to In Progress, `reopen_count` increments by one, and the resolution SLA restarts from its stopped value rather than from zero. The previous `close_code` and `close_notes` are preserved in the audit history.

## Escalation

If `reopen_count` reaches 2, the incident is automatically assigned to the second-line group and the team leader is notified. Repeated reopens usually indicate a work-around was applied rather than a permanent fix, so a problem record should be considered.

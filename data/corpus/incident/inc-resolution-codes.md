# Incident Resolution and Closure

## States

The `state` field on `incident` uses these values: New (1), In Progress (2), On Hold (3), Resolved (6), Closed (7) and Canceled (8).

## Resolving an incident

Before setting state to Resolved, the agent must fill in `close_code` and `close_notes`. Allowed values for `close_code` include Solved (Permanently), Solved (Work Around), Not Solved (Not Reproducible) and Closed/Resolved by Caller. The server-side business rule `incident_resolve_check` rejects the update with the message "Resolution code and notes are mandatory" if either is empty.

## Automatic closure

A scheduled job closes resolved incidents after 3 days if the caller has not responded. The number of days is controlled by the system property `glide.ui.autoclose.time`. Closed incidents are read-only.

## On Hold reasons

When state is On Hold, the `hold_reason` field is required. Valid reasons are Awaiting Caller, Awaiting Change, Awaiting Problem and Awaiting Vendor. Time on hold with Awaiting Caller pauses the resolution SLA.

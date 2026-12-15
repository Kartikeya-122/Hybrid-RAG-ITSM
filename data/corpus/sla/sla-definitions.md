# SLA Definitions

Service Level Agreements are defined in the table `contract_sla` and attached to task records, such as incidents, through `task_sla`.

## Key fields on contract_sla

- `type`: SLA, OLA or Underpinning Contract.
- `duration`: the target time, for example 4 hours.
- `schedule`: which working hours apply, for example 8-5 weekdays.
- `start_condition`, `stop_condition`, `pause_condition`: filters that decide when the timer begins, ends or pauses.
- `target`: Response or Resolution.

## task_sla stages

A `task_sla` record has a `stage` of In progress, Paused, Breached, Achieved or Cancelled. `has_breached` is set to true when elapsed business time exceeds the duration. `business_percentage` shows how much of the target has been used.

## Example

A Priority 1 resolution SLA might have duration 4 hours, schedule 24x7, start condition priority = 1, and stop condition state is Resolved or Closed.

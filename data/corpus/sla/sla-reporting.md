# SLA Reporting

## Attainment

SLA attainment is the percentage of `task_sla` records that reached stage Achieved out of all those that finished (Achieved plus Breached), for a given period. Cancelled records are excluded.

## Where to look

- The performance analytics widget "SLA Attainment by Group".
- The report on `task_sla` grouped by `sla` and `has_breached`.

## OLA and underpinning contracts

An Operational Level Agreement (OLA) is an internal agreement between support teams. An Underpinning Contract (UC) is with an external vendor. Both are modelled in `contract_sla` with the appropriate `type`, so they can be reported separately from customer-facing SLAs.

## Caution

Attainment hides severity. A group can reach 95 percent while breaching every Priority 1. Always report by priority too.

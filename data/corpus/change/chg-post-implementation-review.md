# Post Implementation Review

After a change is implemented its state moves to Review. The change owner must complete a review before the change can be Closed.

## Required fields

- `close_code`: Successful, Successful with Issues or Unsuccessful.
- `close_notes`: what happened, deviations from plan, and lessons learned.

## When a change is unsuccessful

An unsuccessful change must reference the rollback outcome and, if it caused an outage, a linked incident through the `incident` related list. The change manager decides whether a problem record is needed.

## Metrics

The change success rate is the number of changes closed as Successful divided by all closed changes in the period. The target is 95 percent. Emergency changes are reported separately.

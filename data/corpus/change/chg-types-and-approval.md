# Change Types and Approval

The `change_request` table supports three types in the `type` field: Normal, Standard and Emergency.

## Normal change

Follows the full lifecycle: New, Assess, Authorize, Scheduled, Implement, Review, Closed. A Normal change needs approval from the Change Advisory Board (CAB) before implementation. Approvals are generated as records in `sysapproval_approver`.

## Standard change

Pre-approved, low-risk and repeatable, such as resetting a service account password. Created from a Standard Change Template in `std_change_record_producer`. No CAB approval is needed, and the change goes directly to Scheduled.

## Emergency change

Used to restore service or fix a critical vulnerability. Skips the normal CAB meeting and uses the Emergency CAB (eCAB) for fast approval. Must be reviewed after implementation.

## State values

The `state` field uses numeric values: New (-5), Assess (-4), Authorize (-3), Scheduled (-2), Implement (-1), Review (0), Closed (3) and Canceled (4).

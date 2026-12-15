# Emergency Changes

An emergency change is raised when service must be restored immediately or a critical security vulnerability must be patched. It is not a way to avoid planning.

## Criteria

1. A priority 1 incident is open and the fix requires a change, or
2. A critical vulnerability with a published exploit affects a production system.

## Process

The requester raises the change with `type` set to Emergency and links the related incident. The eCAB approves by email or on the bridge call within 30 minutes. Approval records are still created in `sysapproval_approver` so there is an audit trail.

## After the fact

Within 2 business days the change owner completes the post implementation review. Emergency changes that were not related to a P1 incident are reported monthly to the change manager and reviewed for misuse.

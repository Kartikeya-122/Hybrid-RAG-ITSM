# Problem Management

A problem is the underlying cause of one or more incidents. Records are in the table `problem` with numbers like PRB0040012.

## Lifecycle

New, Assess, Root Cause Analysis, Fix in Progress, Resolved, Closed.

## Known errors

When the root cause is known but no permanent fix exists, set `known_error` to true and record the work-around in the `workaround` field. Agents then see the work-around on related incidents. Linking uses the `problem_id` field on `incident`.

## Root cause analysis

Common techniques are the five whys and fishbone diagrams. Document the result in `cause_notes`; it is mandatory before resolving.

## Problem versus incident

An incident is about restoring service quickly. A problem is about preventing recurrence. Resolving an incident never closes its problem record automatically.

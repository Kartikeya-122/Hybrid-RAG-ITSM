# SLA Breach Warnings and Escalation

Escalations are configured through SLA workflows or flows attached to the SLA definition, using timers relative to the duration.

## Typical pattern

| Percent elapsed | Action |
|---|---|
| 50 | Notify assigned_to |
| 75 | Notify assignment group manager |
| 100 | Mark breached, notify service delivery manager |

The percentage is read from `business_percentage` on `task_sla`.

## Breach handling

A breached SLA is never reversed. If the task later resolves, the `task_sla` stage stays Breached and `has_breached` stays true. This protects reporting integrity. If an SLA was breached through a data error, an administrator should cancel the SLA record and document the reason, rather than editing the flag.

## Notification event

The event `sla.warning` is fired at the warning threshold. Notifications subscribe to this event, so check that the event is registered if no mail goes out.

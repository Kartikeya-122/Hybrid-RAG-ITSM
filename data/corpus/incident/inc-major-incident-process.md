# Major Incident Process

A major incident is a priority 1 incident with significant business impact, such as a payment platform outage or a site-wide network failure. It is handled outside the normal queue.

## Declaring a major incident

The service desk lead sets the `major_incident_state` field to `proposed`. The Major Incident Manager (MIM) then accepts it, which changes the state to `accepted` and starts the bridge call. Rejected proposals return to the normal queue with a reason in `work_notes`.

## Roles

- **Major Incident Manager:** owns communication and coordination, does not do technical fixes.
- **Technical lead:** directs the resolver groups.
- **Communications lead:** posts updates every 30 minutes to the stakeholder list.

## Communication cadence

Updates are posted to the status page and the `u_stakeholders` notification list every 30 minutes until resolution, even if there is nothing new to report. Silence causes escalations to executives.

## After resolution

A problem record must be opened within one business day, and a post-incident review is held within five business days. See the problem management article for how the problem record links to the incident through the `problem_id` field.

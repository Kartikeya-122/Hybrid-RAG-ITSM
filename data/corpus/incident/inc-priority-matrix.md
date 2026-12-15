# Incident Priority Matrix

Priority on the `incident` table is calculated from two fields: `impact` and `urgency`. Both use values 1 (High), 2 (Medium) and 3 (Low). The `priority` field is read-only on the form and is derived by the data lookup rule `dl_u_priority`.

## Priority calculation

| impact | urgency | priority |
|---|---|---|
| 1 | 1 | 1 - Critical |
| 1 | 2 | 2 - High |
| 2 | 2 | 3 - Moderate |
| 2 | 3 | 4 - Low |
| 3 | 3 | 5 - Planning |

If a user needs to override the result, an administrator must first disable the lookup for that record using the `priority_lock` flag. Overrides must be justified in work notes.

## Target response times

Priority 1 incidents require a first response within 15 minutes and must trigger the major incident process. Priority 2 incidents require a response within 30 minutes. Priority 3 and 4 incidents follow standard business-hours response targets defined in the SLA definitions.

## Common mistakes

Agents often raise urgency because the caller is senior. Urgency measures business time-criticality, not seniority of the requester.

# Core ITSM Tables

| Table | Purpose |
|---|---|
| `task` | Parent table of all work items; shared fields number, state, assignment_group |
| `incident` | Unplanned interruptions; extends `task` |
| `problem` | Root cause of one or more incidents |
| `change_request` | Planned changes |
| `sc_request` | A catalog order |
| `sc_req_item` | One item in a catalog order (RITM) |
| `sc_task` | Fulfilment task (SCTASK) |
| `sys_user` | People |
| `sys_user_group` | Groups |
| `cmdb_ci` | Configuration items, the root CMDB table |
| `kb_knowledge` | Knowledge articles |

## Inheritance

Because `incident`, `problem`, `change_request`, `sc_req_item` and `sc_task` extend `task`, a rule or SLA defined on `task` applies to all of them. Dictionary entries for `number`, `state` and `priority` live on `task`.

## Number prefixes

INC for incidents, PRB for problems, CHG for changes, RITM for requested items, REQ for requests, SCTASK for catalog tasks and KB for knowledge articles.

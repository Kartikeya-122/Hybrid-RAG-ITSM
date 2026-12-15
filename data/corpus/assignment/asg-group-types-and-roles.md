# Group Types and Roles

Groups are stored in `sys_user_group` and members in `sys_user_grmember`. The `type` field controls where the group shows up in lookups. For example a group of type itil can be assigned incidents.

## Roles

Roles are granted to groups so that members inherit them. Key ITSM roles:

- `itil`: work on incidents, problems and changes.
- `itil_admin`: configure ITSM.
- `catalog_admin`: manage catalog items.
- `approver_user`: approve requests.
- `change_manager`: authorise and review changes.

## Best practice

Grant roles to groups, never to individual users. When a person changes team, their access follows group membership automatically.

## Group manager

The `manager` field on the group receives escalations. If it is empty, escalation notifications are silently dropped, so audit this field regularly.

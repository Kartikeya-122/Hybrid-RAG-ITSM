# Slow Lists and Queries

Symptom: a list view of the `incident` or `task` table takes more than ten seconds to load.

## Causes

1. **Unindexed filter.** Filtering on a field with no database index forces a table scan. Add an index through Tables > Indexes, favouring fields used in filters and order by.
2. **Contains searches.** `short_description CONTAINS foo` cannot use a normal index. Prefer `STARTSWITH` or text search.
3. **Dot-walking in the filter.** Filters such as `caller_id.department.name` join several tables. Add a helper field populated by a business rule if the filter is common.
4. **Huge row count.** The `sys_audit` and `syslog_transaction` tables grow quickly. Use table cleaners to archive or delete old rows.

## Measuring

Transaction Logs show response time per URL. The slow query log in System Diagnostics lists the SQL statement and rows examined. Compare rows examined with rows returned: a big difference means the index is missing.

## Warning

Adding too many indexes slows inserts. Add only those that measurably help.

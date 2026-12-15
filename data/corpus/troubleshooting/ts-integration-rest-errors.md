# REST Integration Errors

Outbound calls use records in `sys_rest_message` and `sys_rest_message_fn`. Inbound calls use the Table API at `/api/now/table/{tableName}`.

## HTTP 401 Unauthorized

The credentials are invalid or expired. For basic authentication check the credential record. For OAuth, the access token may have expired: confirm the refresh token is valid in `oauth_credential`.

## HTTP 403 Forbidden

Authentication worked but the integration user lacks a role or an ACL denies the operation. Add the required role, for example `itil` for incident writes.

## HTTP 429 Too Many Requests

The rate limit rule for the integration user was exceeded. Rate limits are defined in `sys_rate_limit_rule`. Reduce the polling frequency or batch the work.

## HTTP 404 on a Table API call

The table name is wrong or the record's sys_id does not exist. Inactive tables also return 404.

## Timeouts

Outbound calls time out after 60 seconds by default. A long-running endpoint should be called asynchronously through a MID Server or redesigned to return a job id.

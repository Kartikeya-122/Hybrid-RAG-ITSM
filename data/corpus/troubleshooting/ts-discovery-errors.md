# Discovery and MID Server Problems

Discovery uses a MID Server, a Java service installed in your network that talks to the instance over outbound HTTPS.

## MID Server shows Down

1. Check the `ecc_agent` record. The `status` field and `last_refreshed` show the last heartbeat.
2. On the host, confirm the service "ServiceNow MID Server" is running and read `agent0.log.0`.
3. If the log shows `HTTP 401` the MID user's password has been changed. Update `config.xml` on the host and restart.

## ECC queue backlog

Outstanding probe requests are rows in `ecc_queue` with state Ready. A growing count with no processing means the MID Server is not polling. A backlog of more than 1000 rows with output queue states stuck indicates a stalled agent: restart the service.

## Discovery finds nothing

The credential may be wrong. Windows discovery needs the account in the local Administrators group of the target; SSH needs the account to run `uname` without elevated rights. Look at the Discovery Log entry for `Credential failed`.

## Duplicate CIs

Duplicate entries in `cmdb_ci_server` come from missing identification rules. Configure the Identification and Reconciliation (IRE) engine so serial number and name identify the CI.

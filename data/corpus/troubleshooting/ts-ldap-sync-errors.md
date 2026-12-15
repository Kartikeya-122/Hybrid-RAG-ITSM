# LDAP Synchronisation Errors

User and group data is imported from Active Directory using an LDAP server record in `ldap_server_config` and an import set in `sys_import_set`.

## Error: LDAP error code 49

Message: `javax.naming.AuthenticationException: [LDAP: error code 49 - 80090308: LdapErr: DSID-0C09044E, data 52e]`.

Code 49 with sub-code `52e` means invalid credentials. The service account password has expired or been changed. Update the password in the LDAP server record and use Test Connection.

## Error: LDAP error code 32

`No such object` means the Base DN is wrong. Verify the `ou=` path of the user container in the LDAP server record.

## Error: connection timed out

The MID Server cannot reach the domain controller on port 636 (LDAPS) or 389. Ask the network team to open the firewall between the MID Server host and the DC. Check the MID Server's status first, see the Discovery article.

## Users imported but inactive

If imported users have `active` false, check the transform map field mapping for `userAccountControl`. A value of 514 indicates a disabled AD account.

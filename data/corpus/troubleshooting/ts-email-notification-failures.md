# Email Notifications Not Sent

Outgoing mail is recorded in the table `sys_email`. Start there.

## Diagnose

1. Find the message in `sys_email`. The `type` field shows send-ready, sent, send-failure or send-ignored.
2. If it is **send-ignored**, a notification rule excluded the recipient. Look at the notification record in `sysevent_email_action` and the user's notification preferences.
3. If **send-failure**, read the error in the email log. SMTP code `550 5.7.1` means the relay rejected the sender domain. Ask the mail team to allow the instance's sending address.
4. If nothing appears, the event never fired. Check `sysevent` for the event name and confirm the notification is active.

## System property

Outbound mail is disabled entirely in non-production instances by `glide.email.smtp.active` set to false. Production clones frequently inherit this setting, so verify it after a clone.

## Digest

Users who set digest mode receive one summary message instead of immediate emails, which looks like missing mail.

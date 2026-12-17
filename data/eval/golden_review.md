# Golden set for review

Generated from `data/eval/golden.jsonl` by `python -m rag.eval validate`.
Edit the JSONL, not this file. Each quote in *Evidence* is checked word for
word against the listed source documents.

## lookup (30)

**L01. What happens to a resolved incident if the caller does not respond?**  
Expected: `answer`  
Reference: A scheduled job closes it automatically after 3 days if the caller has not responded.  
Sources: `incident/inc-resolution-codes.md`  
Evidence: "closes resolved incidents after 3 days if the caller has not responded"  

**L02. Which system property controls how many days pass before resolved incidents are closed automatically?**  
Expected: `answer`  
Reference: The system property glide.ui.autoclose.time.  
Sources: `incident/inc-resolution-codes.md`  
Evidence: "The number of days is controlled by the system property"  

**L03. Within how many days can a caller reopen a resolved incident?**  
Expected: `answer`  
Reference: Within 3 days of resolution. After closure it cannot be reopened; a new linked incident is needed.  
Sources: `incident/inc-reopen-policy.md`  
Evidence: "may be reopened by the caller within 3 days of resolution"  

**L04. What priority does an incident with impact 1 and urgency 2 get?**  
Expected: `answer`  
Reference: Priority 2 - High.  
Sources: `incident/inc-priority-matrix.md`, `incident/inc-priority-matrix-copy-2019.md`  
Evidence: "| 1 | 2 | 2 - High |"  

**L05. What is the first response target for a priority 2 incident?**  
Expected: `answer`  
Reference: A response within 30 minutes.  
Sources: `incident/inc-priority-matrix.md`, `incident/inc-priority-matrix-copy-2019.md`  
Evidence: "Priority 2 incidents require a response within 30 minutes"  

**L06. How quickly must the eCAB approve an emergency change, and how?**  
Expected: `answer`  
Reference: Within 30 minutes, by email or on the bridge call.  
Sources: `change/chg-emergency-change.md`  
Evidence: "The eCAB approves by email or on the bridge call within 30 minutes"  

**L07. What numeric state values does a change request use for Review and Closed?**  
Expected: `answer`  
Reference: Review is 0 and Closed is 3.  
Sources: `change/chg-types-and-approval.md`  
Evidence: "Review (0), Closed (3)"  

**L08. What does an HTTP 403 error mean for a REST integration?**  
Expected: `answer`  
Reference: Authentication worked, but the integration user lacks a role or an ACL denies the operation.  
Sources: `troubleshooting/ts-integration-rest-errors.md`  
Evidence: "Authentication worked but the integration user lacks a role or an ACL denies the operation"  

**L09. What is the default timeout for outbound REST calls?**  
Expected: `answer`  
Reference: 60 seconds.  
Sources: `troubleshooting/ts-integration-rest-errors.md`  
Evidence: "Outbound calls time out after 60 seconds by default"  

**L10. What does LDAP error code 49 with sub-code 52e mean?**  
Expected: `answer`  
Reference: Invalid credentials: the service account password has expired or been changed.  
Sources: `troubleshooting/ts-ldap-sync-errors.md`  
Evidence: "Code 49 with sub-code `52e` means invalid credentials"  

**L11. Which userAccountControl value indicates a disabled Active Directory account?**  
Expected: `answer`  
Reference: 514.  
Sources: `troubleshooting/ts-ldap-sync-errors.md`  
Evidence: "A value of 514 indicates a disabled AD account"  

**L12. How much clock difference causes SAML assertions to be rejected?**  
Expected: `answer`  
Reference: More than 3 minutes between the instance and the identity provider.  
Sources: `troubleshooting/ts-sso-saml-failure.txt`  
Evidence: "clocks differ by more than 3 minutes"  

**L13. How can an administrator log in when single sign-on is broken?**  
Expected: `answer`  
Reference: Use the local login URL with ?login=true appended to bypass SSO.  
Sources: `troubleshooting/ts-sso-saml-failure.txt`  
Evidence: "use the local login URL with ?login=true appended to bypass SSO"  

**L14. What does SMTP code 550 5.7.1 mean when notifications fail?**  
Expected: `answer`  
Reference: The mail relay rejected the sender domain; ask the mail team to allow the instance's sending address.  
Sources: `troubleshooting/ts-email-notification-failures.md`  
Evidence: "means the relay rejected the sender domain"  

**L15. Which property disables outbound email in non-production instances?**  
Expected: `answer`  
Reference: glide.email.smtp.active set to false.  
Sources: `troubleshooting/ts-email-notification-failures.md`  
Evidence: "Outbound mail is disabled entirely in non-production instances by"  

**L16. In which table are SLA definitions stored?**  
Expected: `answer`  
Reference: contract_sla; they are attached to task records through task_sla.  
Sources: `sla/sla-definitions.md`  
Evidence: "Service Level Agreements are defined in the table"  

**L17. Which event is fired when an SLA reaches its warning threshold?**  
Expected: `answer`  
Reference: The sla.warning event.  
Sources: `sla/sla-breach-escalation.md`  
Evidence: "is fired at the warning threshold"  

**L18. At what percentage of elapsed SLA time is the assignment group manager notified?**  
Expected: `answer`  
Reference: At 75 percent.  
Sources: `sla/sla-breach-escalation.md`  
Evidence: "| 75 | Notify assignment group manager |"  

**L19. What is the target change success rate?**  
Expected: `answer`  
Reference: 95 percent (changes closed as Successful divided by all closed changes in the period).  
Sources: `change/chg-post-implementation-review.md`  
Evidence: "The target is 95 percent"  

**L20. In which table are catalog items stored?**  
Expected: `answer`  
Reference: sc_cat_item.  
Sources: `catalog/cat-creating-catalog-item.md`  
Evidence: "Catalog items are stored in the table"  

**L21. Why might a catalog item not appear in the browse view?**  
Expected: `answer`  
Reference: It has no category. It can still be found through search.  
Sources: `catalog/cat-creating-catalog-item.md`  
Evidence: "An item with no category will not display in browse view"  

**L22. What UI Type should a catalog client script have so that it runs in the Service Portal?**  
Expected: `answer`  
Reference: All. A script with UI Type Desktop silently does nothing in the portal.  
Sources: `catalog/cat-ui-policies-vs-client-scripts.md`  
Evidence: "set the UI Type to All so the script runs in the portal too"  

**L23. Where are answers to multi-row variable sets stored?**  
Expected: `answer`  
Reference: In sc_multi_row_question_answer.  
Sources: `catalog/cat-variable-sets.md`  
Evidence: "Answers are stored in"  

**L24. When is a configuration item flagged as stale?**  
Expected: `answer`  
Reference: When it has not been updated by discovery in 30 days; it may then be retired.  
Sources: `reference/ref-cmdb-basics.html`  
Evidence: "has not been updated by discovery in 30 days is flagged stale"  

**L25. When is the change calendar reviewed?**  
Expected: `answer`  
Reference: At the weekly CAB meeting every Wednesday at 10:00.  
Sources: `reference/chg-change-calendar-guide.pdf`  
Evidence: "weekly CAB meeting every Wednesday at 10:00"  

**L26. How long does the primary on-call person have to acknowledge before escalation?**  
Expected: `answer`  
Reference: 10 minutes; then it escalates to the secondary and then to the group manager.  
Sources: `assignment/asg-on-call-schedules.html`  
Evidence: "does not acknowledge within 10 minutes"  

**L27. What happens to an inbound email from a sender with no matching user?**  
Expected: `answer`  
Reference: It is placed in the Skipped mailbox and no incident is created.  
Sources: `incident/inc-email-inbound.html`  
Evidence: "the email is placed in the Skipped mailbox and no incident is created"  

**L28. How soon after creation must an incident have an assignment group?**  
Expected: `answer`  
Reference: Within 10 minutes of creation.  
Sources: `incident/inc-assignment-and-ownership.txt`  
Evidence: "Every incident must have an assignment group within 10 minutes of creation"  

**L29. What does an ECC queue backlog of more than 1000 rows indicate, and what should you do?**  
Expected: `answer`  
Reference: A stalled MID Server agent (output queue states stuck); restart the service.  
Sources: `troubleshooting/ts-discovery-errors.md`  
Evidence: "A backlog of more than 1000 rows"  

**L30. How often does the communications lead post updates during a major incident?**  
Expected: `answer`  
Reference: Every 30 minutes, until resolution, even if there is nothing new.  
Sources: `incident/inc-major-incident-process.md`  
Evidence: "posts updates every 30 minutes to the stakeholder list"  

## multi-hop (12)

**M01. A priority 1 incident is open and fixing it requires a change. What type of change is it, and who approves it?**  
Expected: `answer`  
Reference: An emergency change, approved by the Emergency CAB (eCAB).  
Sources: `change/chg-emergency-change.md`, `change/chg-types-and-approval.md`, `reference/ref-itsm-glossary.txt`  
Evidence: "A priority 1 incident is open and the fix requires a change"  
Evidence: "uses the Emergency CAB (eCAB) for fast approval" OR "The eCAB approves by email or on the bridge call" OR "a small group that approves emergency changes quickly"  
Notes: eCAB approval is stated in three documents; evidence lists all three as alternatives (corrected after the first retrieval run showed the single-quote version missed a valid chunk).  

**M02. Can an emergency change be implemented during a blackout window, and how soon afterwards must its post implementation review be done?**  
Expected: `answer`  
Reference: Yes: emergency changes ignore blackout windows (but still need eCAB approval). The review is due within 2 business days.  
Sources: `change/chg-blackout-windows.txt`, `change/chg-emergency-change.md`  
Evidence: "Emergency changes ignore blackout windows but still need eCAB approval"  
Evidence: "Within 2 business days the change owner completes the post implementation review"  

**M03. An incident has impact 1 and urgency 1. What first response is required, and who owns communication in the process it triggers?**  
Expected: `answer`  
Reference: Priority 1: first response within 15 minutes and the major incident process starts, where the Major Incident Manager owns communication and coordination.  
Sources: `incident/inc-priority-matrix.md`, `incident/inc-priority-matrix-copy-2019.md`, `incident/inc-major-incident-process.md`  
Evidence: "Priority 1 incidents require a first response within 15 minutes"  
Evidence: "owns communication and coordination"  

**M04. A requested item is stuck in Waiting for Approval and its approvals list is empty. What is the usual cause, and which record is missing data?**  
Expected: `answer`  
Reference: The approval rule did not fire, usually because the requested-for user has no manager: the manager field in sys_user is empty.  
Sources: `catalog/cat-troubleshoot-stuck-ritm.md`, `catalog/cat-approval-rules.html`  
Evidence: "The usual cause is a missing manager on the requested-for user"  
Evidence: "has an empty manager field in sys_user"  

**M05. LDAP sync fails with a connection timeout. Which ports must be reachable, and what record shows whether the MID Server is up?**  
Expected: `answer`  
Reference: Port 636 (LDAPS) or 389 from the MID Server host to the domain controller; the MID Server's ecc_agent record (status and last_refreshed) shows its heartbeat.  
Sources: `troubleshooting/ts-ldap-sync-errors.md`, `troubleshooting/ts-discovery-errors.md`  
Evidence: "on port 636 (LDAPS) or 389"  
Evidence: "Check the `ecc_agent` record"  

**M06. Does time on hold waiting for the caller pause the incident's SLA, and which field records the total paused time?**  
Expected: `answer`  
Reference: Yes, On Hold with Awaiting Caller pauses the resolution SLA; pause_duration records total paused time.  
Sources: `incident/inc-resolution-codes.md`, `sla/sla-pause-conditions.txt`  
Evidence: "Time on hold with Awaiting Caller pauses the resolution SLA"  
Evidence: "The field pause_duration records total paused time"  

**M07. What are the valid On Hold reasons for an incident, and which of them must never pause the SLA?**  
Expected: `answer`  
Reference: Awaiting Caller, Awaiting Change, Awaiting Problem and Awaiting Vendor. Awaiting Change must never pause the SLA, because the service desk still owns the outage.  
Sources: `incident/inc-resolution-codes.md`, `sla/sla-pause-conditions.txt`  
Evidence: "Valid reasons are Awaiting Caller, Awaiting Change, Awaiting Problem and Awaiting Vendor"  
Evidence: "Awaiting Change (the service desk still owns the outage)"  

**M08. After a major incident is resolved, how soon must a problem record be opened, and what must be documented before that problem can be resolved?**  
Expected: `answer`  
Reference: Within one business day; the root cause analysis result must be documented in cause_notes, which is mandatory before resolving.  
Sources: `incident/inc-major-incident-process.md`, `reference/ref-problem-management.md`  
Evidence: "A problem record must be opened within one business day"  
Evidence: "it is mandatory before resolving"  

**M09. A template-based Standard change comes out with risk High. What happens to it, and which lifecycle states will it then go through?**  
Expected: `answer`  
Reference: The platform converts it to a Normal change and notifies the requester; it then follows New, Assess, Authorize, Scheduled, Implement, Review, Closed (with CAB approval).  
Sources: `change/chg-risk-assessment.md`, `change/chg-types-and-approval.md`  
Evidence: "the platform converts it to Normal"  
Evidence: "New, Assess, Authorize, Scheduled, Implement, Review, Closed"  

**M10. An integration gets HTTP 403 when writing incidents. Which role is typically missing, and what does that role allow?**  
Expected: `answer`  
Reference: The itil role, which allows working on incidents, problems and changes.  
Sources: `troubleshooting/ts-integration-rest-errors.md`, `assignment/asg-group-types-and-roles.md`  
Evidence: "for example `itil` for incident writes"  
Evidence: "work on incidents, problems and changes"  

**M11. What must a Normal change have before its calendar slot is confirmed, and how is that risk level calculated?**  
Expected: `answer`  
Reference: An approved risk assessment; risk is calculated from a questionnaire and change history, mapped to High/Moderate/Low through change_risk_calc rules.  
Sources: `reference/chg-change-calendar-guide.pdf`, `change/chg-risk-assessment.md`  
Evidence: "Normal changes must have an approved risk assessment before"  
Evidence: "is calculated from a questionnaire and from change history"  

**M12. If an SLA breaches and the incident is resolved later, does it count as achieved in SLA attainment?**  
Expected: `answer`  
Reference: No. A breached SLA is never reversed (stage stays Breached), and attainment is Achieved divided by Achieved plus Breached, so it counts against attainment.  
Sources: `sla/sla-breach-escalation.md`, `sla/sla-reporting.md`  
Evidence: "A breached SLA is never reversed"  
Evidence: "reached stage Achieved out of all those that finished"  

## no-answer (10)

**N01. What is the maximum attachment size for inbound incident emails?**  
Expected: `refuse`  
Notes: Email doc covers creation and updates, not size limits.  

**N02. Which email address should users send incident emails to?**  
Expected: `refuse`  
Notes: Only 'the support mailbox' is mentioned; no address.  

**N03. How do I configure a Jira workflow?**  
Expected: `refuse`  
Notes: Different product.  

**N04. What is the resolution target in hours for a priority 3 incident?**  
Expected: `refuse`  
Notes: Only says P3/P4 follow business-hours targets in SLA definitions; no number. Tempting partial match.  

**N05. How many members sit on the Change Advisory Board?**  
Expected: `refuse`  
Notes: CAB is defined but its size never stated.  

**N06. What is the company's parental leave policy?**  
Expected: `refuse`  
Notes: HR, off-domain.  

**N07. Which MID Server version should we install?**  
Expected: `refuse`  
Notes: MID Server is described, but no versions.  

**N08. What is the capital of France?**  
Expected: `refuse`  
Notes: Far off-domain.  

**N09. How much does a ServiceNow licence cost?**  
Expected: `refuse`  
Notes: Pricing not covered.  

**N10. How long are closed incidents retained before they are archived?**  
Expected: `refuse`  
Notes: Retention not covered; table cleaners mentioned only for sys_audit/syslog_transaction.  

## ambiguous (8)

**A01. How long does it take for a ticket to close?**  
Expected: `clarify_or_answer`  
Reference: Depends on the record type. A resolved incident closes automatically after 3 days without a caller response; a requested item closes when all its catalog tasks close complete. A good answer covers at least one interpretation correctly and ideally notes the ambiguity, or asks which ticket type is meant.  
Sources: `incident/inc-resolution-codes.md`, `catalog/cat-request-fulfilment-flow.md`  
Evidence: "closes resolved incidents after 3 days if the caller has not responded"  
Evidence: "When all tasks close complete, the RITM closes"  
Notes: Ticket = incident or request.  

**A02. Who approves it?**  
Expected: `clarify_or_answer`  
Reference: No referent. Acceptable: ask what 'it' is, or list approvers by record type (CAB for normal changes, eCAB for emergency changes, the requested-for user's manager or a group for catalog items). A refusal is acceptable.  
Sources: `change/chg-types-and-approval.md`, `catalog/cat-approval-rules.html`  
Notes: Deliberately under-specified.  

**A03. What are the state values?**  
Expected: `clarify_or_answer`  
Reference: Differs by table. Incident: New (1), In Progress (2), On Hold (3), Resolved (6), Closed (7), Canceled (8). Change request: New (-5) ... Closed (3), Canceled (4). Correct for either, ideally noting both.  
Sources: `incident/inc-resolution-codes.md`, `change/chg-types-and-approval.md`  
Evidence: "New (1), In Progress (2), On Hold (3), Resolved (6), Closed (7) and Canceled (8)"  
Evidence: "Review (0), Closed (3)"  
Notes: Incident vs change.  

**A04. What happens after 30 minutes?**  
Expected: `clarify_or_answer`  
Reference: Several 30-minute rules exist: a P2 incident needs a response within 30 minutes; the eCAB approves emergency changes within 30 minutes; major incident updates are posted every 30 minutes. Any correct one is acceptable; better answers note several apply.  
Sources: `incident/inc-priority-matrix.md`, `incident/inc-priority-matrix-copy-2019.md`, `change/chg-emergency-change.md`, `incident/inc-major-incident-process.md`  
Evidence: "Priority 2 incidents require a response within 30 minutes"  
Evidence: "posts updates every 30 minutes to the stakeholder list"  
Notes: Many matches.  

**A05. How do I fix a 401 error?**  
Expected: `clarify_or_answer`  
Reference: Two contexts: a REST integration 401 means invalid or expired credentials (check the credential record or the OAuth refresh token); a MID Server log 401 means the MID user's password changed (update config.xml and restart).  
Sources: `troubleshooting/ts-integration-rest-errors.md`, `troubleshooting/ts-discovery-errors.md`  
Evidence: "The credentials are invalid or expired"  
Evidence: "the MID user's password has been changed"  
Notes: REST vs MID Server.  

**A06. What does 95 percent mean?**  
Expected: `clarify_or_answer`  
Reference: Either the target change success rate (95 percent) or the SLA reporting caution that a group can reach 95 percent attainment while breaching every Priority 1. Correct for either, ideally both.  
Sources: `change/chg-post-implementation-review.md`, `sla/sla-reporting.md`  
Evidence: "The target is 95 percent"  
Evidence: "A group can reach 95 percent while breaching every Priority 1"  
Notes: Two unrelated 95s.  

**A07. Why is my item not showing up?**  
Expected: `clarify_or_answer`  
Reference: Could be a catalog item (not active, no category so not in browse view, or not published to the Service Portal) or a knowledge article (Published but excluded by user criteria). Correct for either, or asks which.  
Sources: `catalog/cat-creating-catalog-item.md`, `reference/ref-knowledge-management.md`  
Evidence: "An item with no category will not display in browse view"  
Evidence: "the user criteria exclude the reader"  
Notes: Catalog item vs knowledge article.  

**A08. What is the deadline for the review?**  
Expected: `clarify_or_answer`  
Reference: Emergency change post implementation review: within 2 business days. Major incident post-incident review: within five business days. Correct for either, ideally both.  
Sources: `change/chg-emergency-change.md`, `incident/inc-major-incident-process.md`  
Evidence: "Within 2 business days the change owner completes the post implementation review"  
Evidence: "a post-incident review is held within five business days"  
Notes: Change review vs incident review.  

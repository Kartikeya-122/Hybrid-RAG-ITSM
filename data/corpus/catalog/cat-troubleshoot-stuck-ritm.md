# Troubleshooting a Stuck Requested Item

Symptom: an `sc_req_item` stays in the Waiting for Approval stage or no `sc_task` is ever created.

## Checklist

1. Open the approvals related list. If it is empty, the approval rule did not fire. The usual cause is a missing manager on the requested-for user.
2. Check the workflow context table `wf_context` for the RITM. A state of Cancelled or Error means the workflow failed. Open the Workflow Log for the message.
3. If no workflow is attached, confirm the `workflow` or `flow` field on the catalog item is populated and active.
4. Look at the System Log for the error "Could not find workflow for sc_req_item".
5. As a last resort an administrator can use Restart Workflow, but this creates duplicate tasks if some had already been created, so close open tasks first.

## Prevention

Test every new item with a user who has no manager and a user who does. Many fulfilment bugs hide in that one condition.

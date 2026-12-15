# Request Fulfilment Flow

Ordering a catalog item creates three levels of records.

| Table | Meaning |
|---|---|
| `sc_request` | The overall request (the shopping cart) |
| `sc_req_item` | One requested item (RITM), numbered RITM0010001 and up |
| `sc_task` | Individual fulfilment tasks (SCTASK) assigned to groups |

## Lifecycle

When the user checks out, one `sc_request` is created with one `sc_req_item` for each cart line. The workflow attached to the item then creates `sc_task` records. When all tasks close complete, the RITM closes and, when all RITMs are closed, the request closes.

## Stage and state

The `stage` field on `sc_req_item` shows progress such as Waiting for Approval, Fulfillment and Delivery. The `state` field is the formal task state. Reporting should use `state`, because `stage` can be customised per workflow.

## Approvals

If an approval rule applies, the RITM stays in Waiting for Approval until a record in `sysapproval_approver` is approved. A rejected approval closes the RITM as Closed Incomplete.

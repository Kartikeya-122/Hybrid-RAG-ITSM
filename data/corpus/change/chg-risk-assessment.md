# Change Risk Assessment

Risk on `change_request` is calculated from a questionnaire and from change history. The result is stored in the `risk` field with values High, Moderate and Low.

## Risk questionnaire

The assessment asks about downtime, rollback difficulty, number of affected users and whether the change has been done before. Each answer carries a weight. The total maps to a risk level through risk calculation rules in the table `change_risk_calc`.

## Impact analysis

The change form shows affected configuration items from the CMDB through the `task_ci` relation table. Changes touching a CI with a critical business service get a higher base risk.

## Rule of thumb

High risk changes always require CAB approval, even if proposed as Standard. If a template-based Standard change shows risk High, the platform converts it to Normal and notifies the requester.

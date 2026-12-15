# Event Management: Alerts Not Created

Event Management turns raw monitoring events into alerts. Raw events land in `em_event`, and alerts are stored in `em_alert`.

## Events arrive but no alert appears

1. The event state in `em_event` is Ignored: an Event Rule matched and excluded it. Review rules in `em_match_rule`.
2. The event has no matching CI. The `node` field must correspond to a CI name or IP. Unbound events still create alerts, but without a CI the service impact is not calculated.
3. The alert was suppressed by maintenance. A CI under an active CMDB maintenance schedule does not create alerts.

## Events do not arrive at all

Check the connector. A MID Server running the monitoring connector job reports status in `em_connector_instance`. A stopped connector means no events are pulled.

## Alert storms

If hundreds of alerts appear for one outage, use alert correlation rules or Alert Management rules to group alerts into one primary alert, based on CI relationships.

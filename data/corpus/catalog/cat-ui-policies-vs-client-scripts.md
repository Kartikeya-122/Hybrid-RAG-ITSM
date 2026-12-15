# Catalog UI Policies and Client Scripts

Both control form behaviour on catalog items, but they suit different jobs.

## Catalog UI policy

Declarative, no code. Use it to make a variable mandatory, hide it or make it read-only depending on another variable. Stored in `catalog_ui_policy`. Preferred because it works in both the legacy UI and the Service Portal and is easy to maintain.

## Catalog client script

JavaScript in table `catalog_script_client`. Use it only when a UI policy cannot express the logic, such as validating a value format or calling `GlideAjax` to look up data. Types are onLoad, onChange and onSubmit.

## Rule

Try a UI policy first. If you write a client script, set the UI Type to All so the script runs in the portal too. A script with UI Type Desktop will silently do nothing in the portal.

# Assignment Data Lookup

When assignment depends on many combinations, such as category, subcategory and location, a data lookup table is easier to maintain than dozens of rules.

## Setup

The lookup definition table is `dl_u_assignment`. Each row lists matching fields (category, subcategory, location) and the setter fields to fill (`assignment_group`). Create a Data Lookup Definition with Source table incident and Matcher table `dl_u_assignment`.

## Matching

The first row matching all matcher fields is used. Empty matcher cells match anything, so put specific rows above generic ones. Use the Order field to control precedence.

## Replace if set

If the option "Replace existing value" is off, the lookup will only fill empty fields. Turn it on only if you want the lookup to override a user choice.

## When to prefer rules

Use a lookup when business owners must maintain the mapping in a spreadsheet-like table without writing conditions.

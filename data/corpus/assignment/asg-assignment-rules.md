# Assignment Rules

Assignment rules automatically fill `assignment_group` and `assigned_to` when a record is created or updated. They are stored in the table `sysrule_assignment`.

## How a rule works

A rule has a Table, a Condition (for example category is Network), and the group or user to assign. Rules run in order of the `order` field, lowest first. The first matching rule with Apply conditions satisfied wins unless the field has already been set.

## Debugging

If a rule does not fire, check these in order:

1. Is `active` true?
2. Does the condition match at the moment of the insert? Fields set by later business rules are not yet populated.
3. Is `assignment_group` already filled? Rules do not overwrite a set value unless it is cleared.
4. Does a data lookup (dl_u_assignment) or business rule overwrite it afterward?

## Rule versus lookup

Use assignment rules for a handful of conditions. For large mappings of category and location to group, use a data lookup instead.

# Creating a Catalog Item

Catalog items are stored in the table `sc_cat_item`. Each item describes something a user can request, such as a laptop or software license.

## Steps

1. Open Service Catalog > Catalog Definitions > Maintain Items and click New.
2. Set `name`, `short_description`, `category` and the catalog(s) in which the item is visible.
3. Set `price` and `recurring_price` if the item has cost.
4. Add variables on the Variables related list. Variables are rows in `item_option_new`.
5. Attach a workflow or flow in the `workflow` field to define fulfilment.
6. Set `active` to true, otherwise the item will not appear in the portal.

## Visibility

Use `roles` or user criteria (`sc_cat_item_user_criteria_mtom`) to restrict who can see the item. An item with no category will not display in browse view, though it can still be found through search.

## Common mistake

Forgetting to publish the item to the Service Portal catalog leaves it visible only in the legacy UI.

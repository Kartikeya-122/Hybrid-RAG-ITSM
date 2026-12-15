# Variable Sets

A variable set is a reusable group of variables, for example the questions "Cost center", "Manager" and "Business justification" that appear on many items. Variable sets are stored in `item_option_new_set` and linked to items through `io_set_item`.

## Why use them

Changing a question once updates every item that uses the set. Without sets, the same question is copied into dozens of items and drifts out of sync.

## Types

- **Single-row:** a normal group of questions.
- **Multi-row:** a table the user can add rows to, such as a list of new hires. Answers are stored in `sc_multi_row_question_answer`.

## Limitations

Multi-row variable sets cannot be used in Flow Designer conditions directly. Use a script action to read the rows. Also avoid putting more than about 20 variables in one set, because forms with too many questions get abandoned.

# Knowledge Management

Articles live in `kb_knowledge` and are grouped by knowledge bases in `kb_knowledge_base`.

## Workflow states

Draft, Review, Published, Outdated, Retired. Only Published articles are visible to end users. The default workflow requires a reviewer, set in `kb_knowledge_base`, before publishing.

## Valid to date

Each article has a `valid_to` date. When it passes, the article is moved to Outdated by a scheduled job, and the author is notified to refresh it.

## Knowledge from incidents

Agents can create an article from a resolved incident using the Create Knowledge action. This copies `close_notes` into the article body, which should then be rewritten for a general audience.

## Access control

Use User Criteria to control who can read or contribute. A common failure is an article that is Published but invisible, because the user criteria exclude the reader.

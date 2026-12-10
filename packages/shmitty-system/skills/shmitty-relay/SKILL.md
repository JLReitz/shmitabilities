---
name: shmitty-relay
description: Write handoff instructions for a fresh agent session.
---

# Hand-off conventions

Write a handoff document that summarizes the current conversation so a fresh agent can continue the work.

## Content rules

Do not duplicate content already captured in other artifacts. Reference them by path or URL instead.

Redact any sensitive information, such as API keys, passwords, or personally identifiable information.

## Structure

```md
## Goal 

what the next session is to accomplish, stated as an outcome.

## State

What is done, what is in progress, what is untouched. Name files by path.

## Artifacts

Paths and URLs to specs, plans, tickets, reviews, and branches already holding context.

## Decisions

Choices already settled and the reason each was settled, so the next session does not relitigate.

## Open questions

Unresolved information and what it blocks.

## Next action

The single first command, file edit, or lookup the next session should perform.
```

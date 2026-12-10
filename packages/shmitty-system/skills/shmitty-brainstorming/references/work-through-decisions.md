# Work through decisions

## 1. Load the decision group

Read the claimed **decision** and its dependency group. Load related tickets only when their detail is needed.

## 2. Compute the ready set and dependency groups

Follow [Decision conventions](decision-conventions.md) at the current **weight**. Determine whether the claimed **decision** has blockers.

Leave **decisions** that depend on open **tasks** or **questions** unresolved.

Partition the open **decision** graph into dependency groups. Each group contains the **decisions** connected through decision-to-decision blocking relationships. Keep independent groups separate.

## 3. Review the claimed decision

Present the claimed **decision's** dependency group. Show ready **decisions** first, then their dependent **decisions** in dependency order. Name each unresolved blocker and present every ticket other than the claimed **decision** as context. Show a dependent **decision** once when it connects multiple paths.

For the claimed **decision**, when it is ready:

- State the design question without proposing an answer.
- Give the problem context, confirmed constraints, and known issues that affect the decision.
- Present viable directions and the tradeoffs of each with equal detail. Treat them as examples rather than a closed choice set. Use a diagram when the directions differ in structure.
- Ask how the user wants the design to work. Use an open question that permits a new direction.

Do not recommend a direction, label one as preferred or default, predict the user's preference, or ask the user to accept an agent-authored answer. Give a recommendation only when the user explicitly asks for one.

## 4. Refine the user's direction

Record the user's input in **Comments**. Resolve factual gaps through **questions** or **tasks**. State the resulting design, its mechanism, and its consequences, then ask the user to correct or complete it. Close the **decision** only after the user confirms the final description.

# Agentic development design and implementation

Open the [task directory](context-for-task.md) for the idea and read `idea.md`. The local tracker
shows which choices still block implementation. `shmitty-brainstorming` connects each choice
to [supporting evidence](research-and-evidence-gathering.md) and the [project changes](context-for-projects.md) it constrains.

## Contents

- [Idea model](#idea-model)
- [Ticket roles](#ticket-roles)
- [Initial formation](#initial-formation)
- [Ticket sessions](#ticket-sessions)
- [Decision review](#decision-review)
- [Implementation plan](#implementation-plan)
- [Tracker integration](#tracker-integration)
- [Completion and recovery](#completion-and-recovery)

## Idea model

A **story** describes a coherent outcome that an actor can observe and accept as a usable increment.
A **feature** describes a capability with independently acceptable outcomes. Either type can serve
as the parent **idea model**. The work needed to implement an outcome can span implementation steps.

The idea model's `idea.md` contains:

| Section | Content |
|---|---|
| Description | Context for the intended outcome. |
| Long-horizon outcome | Acceptance criteria for the completed implementation. |
| Facts already checked | Previously verified facts and their sources, when available. |
| Design clarification | Confirmed decisions, with ticket IDs, titles, and summaries. |
| Out of scope | Excluded work and its boundary, with ticket IDs when available. |
| Unformed questions | In-scope uncertainty that cannot yet be stated as a precise ticket. |

The configured task-tracker skill places `idea.md` and links it from the parent item. Ticket
descriptions contain ticket-specific questions and answers. `idea.md` describes the complete
intended outcome and its settled design.

## Ticket roles

| Role | Work | Result |
|---|---|---|
| Question | Find a fact in sources, source code, APIs, or existing knowledge. | An answer supported by evidence. |
| Task | Run an experiment to resolve uncertainty. | An observed result that answers the experiment's question. |
| Decision | Resolve a design choice with the user. | A confirmed final description. |
| Step | Implement a bounded part of the design. | A deliverable with completion criteria and source-linked design constraints. |

Each ticket is a child of the idea model and fits an agent session. Questions and tasks identify the
decision that needs their evidence. Follow-on questions and tasks form evidence chains that end at a
decision. A step is blocked by each open decision that constrains its deliverable.

A precise question becomes a ticket even when dependencies block its answer. An imprecise question
stays under Unformed questions until work makes the question precise.

## Initial formation

A new invocation creates the story or feature and its `idea.md`. An invocation that names an
external tracker item first loads that item's context through the selected tracker integration. The
agent reviews intended scope, restrictions, and requirements with the user, then presents the
long-horizon outcome, excluded work, and ready tickets.

User confirmation of the outcome and scope precedes decision closure. Initial formation ends when
every known detail is stated in the model or represented by an open decision. Further sessions can
identify additional decisions.

The formation session ends with `relay.md` in the idea model's task directory. The handoff records
the session state, artifacts, and next ready ticket.

## Ticket sessions

An invocation that names a child ticket selects that ticket. An invocation that names the idea model
selects its highest-priority ready ticket. The agent reads `idea.md`, the parent item, and needed
dependency context, then checks tracker state before claiming work.

The session works the selected ticket through its role-specific procedure. After posting the answer
and closing the ticket, the agent updates affected sections of `idea.md`, creates newly precise
tickets, and updates implementation steps. Tracker state is read again before each dependency
change.

The ticket flow keeps evidence, user judgment, and implementation constraints connected.

```text
┌───────────────┐ factual gap ┌──────────┐ evidence ┌──────────┐
│ Open decision │────────────►│ Question │─────────►│ Decision │
└──────┬────────┘             └──────────┘          └────┬─────┘
       │ experiment needed                               │ user confirms
       ▼                                                 ▼
┌──────────────┐ observed result                   ┌────────────┐
│ Task         │──────────────────────────────────►│ Impl. step │
└──────────────┘                                   └────────────┘
```

An unresolved question or task keeps its dependent decision open. A confirmed decision updates the
steps it constrained. The session then recomputes the ready set and uses `shmitty-relay` to replace
`relay.md`. An explicit user extension can identify additional tickets for the session.

## Decision review

The agent presents the claimed decision with its connected decision dependencies. Ready decisions
appear before dependent decisions; other tickets provide context for the claimed decision. The
design question is presented with confirmed constraints, known issues, viable directions, and
balanced tradeoffs. The user supplies the direction. A recommendation follows an explicit request
for one.

The depth of review follows the idea's completeness:

| Idea weight | Review behavior |
|---|---|
| Light | Explore breadth and reversible choices. |
| Medium | Explain missing relationships and identify fixed and flexible boundaries. |
| Heavy | Decompose the stated design, check interpretations, and identify gaps. |

The agent records user input in Comments, resolves factual gaps through questions or tasks, and
states the resulting design for correction. Confirmation of the final description closes the
decision and adds its summary to Design clarification.

## Implementation plan

Implementation work becomes a step when its deliverable fits a sentence, the affected subjects are
named, and its completion criteria derive from the long-horizon outcome. Existing implementation
items supply the starting point.

Each step records the design decisions it follows and their sources, including existing design
documents and code. Blocking relationships order dependent steps. Each acceptance criterion maps to
a step's completion condition. A newly exposed choice creates a blocking decision.

Closing a decision writes its result into each affected step. The result can create or split steps.
Brainstorming produces this implementation plan; project work executes it.

## Tracker integration

Workspace or project instructions select the local task tracker. The integration supplies parent
relationships, blocking dependencies, priorities, ready queries, claims, state changes, comments,
answers, and task-document placement. It also supplies links to external source items.

When the tracker has native fields for Description, Comments, and Answer, tickets use those fields.
Otherwise the role appears as `[<type>] - ` at the start of the title, and Comments and Answer
appear in the ticket description. Comments remain append-only until the answer is posted.

The tracker integration manages its connection, persistent records, and lifecycle. The brainstorming
workflow supplies story and feature semantics, decision review, and step constraints.
`shmitty-research` supplies factual research; `shmitty-relay` supplies the session handoff.

## Completion and recovery

Brainstorming completes when the ready set is empty, the implementation plan exists, open decisions
do not block steps, and the user confirms shared understanding. An empty ready set with unresolved
evidence blockers identifies work that still needs resolution.

A decision with an open question or task remains unresolved until its evidence arrives. A decision
awaiting user confirmation retains its current description and comments. A ticket discovered outside
the intended outcome is closed and listed under Out of scope. A newly precise uncertainty moves from
Unformed questions into a linked ticket.

The next session reads the durable model and current tracker state, then claims its selected ready
ticket. `relay.md` identifies the next action and links the artifacts needed to resume.

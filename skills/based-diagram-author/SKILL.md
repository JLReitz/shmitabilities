---
name: based-diagram-author
description: Create and revise diagrams that explain connected mechanisms, spatial relationships, branches, and feedback. Use when drawing or tidying topology, sequence, flow, or state diagrams.
---

# Diagram authoring

Show the mechanism as a connected diagram. Use placement, connections, and labels to express its relationships.

## Diagram selection

Select the form that expresses the relationship:

| Relationship | Form |
|---|---|
| Components, dependencies, ownership | Topology diagram |
| Messages and timing | Sequence diagram |
| Steps, conditions, outcomes, feedback | Flow or state diagram |

Match the diagram detail to the audience: operational nodes, edges, and labels for agent-facing content; the mechanism at the document's level of detail for human-facing content.

## Connected topology

Define the nodes and relationships before arranging the diagram. Show each shared component once within the view. Connect its incoming and outgoing paths at that node.

Keep related branches, convergence, and feedback in one view. Split a large diagram at a named subsystem or phase boundary and identify the connection between views. Repeat a node only when the view boundary requires it; retain its name and identity.

## Spatial meaning

Choose a primary direction for progress. Place alternatives beside each other, shared dependencies where their paths converge, and feedback beside the path it revisits.

Use horizontal and vertical space to expose simultaneous relationships. Select node positions from the mechanism rather than a uniform chain or grid.

Show return paths with their direction and trigger conditions.

## Connections and labels

Join lines to node boundaries. Mark branches and joins with junctions. Route unrelated crossing paths separately so a crossing cannot imply a connection.

Label each edge with the message, input, trigger, condition, result, or handoff that crosses it. Place each label beside its own line. Keep arrowheads outside box borders at the receiving end; use separate labeled paths when opposite directions have different meanings.

The review flow shares Review between the initial proposal and the revised proposal. Rework returns to Review; acceptance leads to Implement.

```text
┌──────┐ proposal ┌────────┐ accepted ┌───────────┐
│ Plan ├─────────►│ Review ├─────────►│ Implement │
└──────┘          └─┬──────┘          └───────────┘
                    │   ▲ revised proposal
           revision │   │
                    ▼   │
                  ┌─────┴──┐
                  │ Rework │
                  └────────┘
```

## Geometry

Fit boxes to their labels with consistent internal padding. Align borders, junctions, and arrowheads on the character grid. Use whitespace to separate paths and labels.

Preserve the diagram's topology during cleanup. Adjust spacing, line routes, and box dimensions while retaining node identity, direction, branches, convergence, and feedback. Review a topology change against the described mechanism.

Keep text diagrams in fenced code blocks and inspect them in a monospaced view. Preserve geometry when wrapping surrounding prose; shorten a label or rearrange a view when its width obscures the mechanism.

## Unicode line art

Use Unicode single-line box-drawing characters and small directional arrowheads for text diagrams.

| Character | Unicode | Use |
|---|---|---|
| `┌` | U+250C | Top-left corner |
| `┐` | U+2510 | Top-right corner |
| `└` | U+2514 | Bottom-left corner |
| `┘` | U+2518 | Bottom-right corner |
| `─` | U+2500 | Horizontal line |
| `│` | U+2502 | Vertical line |
| `├` | U+251C | Tee toward the right |
| `┤` | U+2524 | Tee toward the left |
| `┬` | U+252C | Tee downward |
| `┴` | U+2534 | Tee upward |
| `┼` | U+253C | Crossing |
| `▲` | U+25B2 | Upward arrowhead |
| `►` | U+25BA | Rightward arrowhead |
| `▼` | U+25BC | Downward arrowhead |
| `◄` | U+25C4 | Leftward arrowhead |

## Placement and review

Place each diagram next to the prose it explains. Include a caption or lead-in that states the relationship to inspect, and name each diagram element in the surrounding prose.

Trace each path from its source to its destination. Check branch conditions, shared-node identity, return paths, failure and recovery, label placement, and border alignment. Verify that the diagram agrees with the described behavior.

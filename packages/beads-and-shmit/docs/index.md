# beads-task-tracking

## Contents

- [Workflow](#workflow)
- [Dependencies](dependencies.md#setup)

## Workflow

The skill locates the shared Dolt server and checks the project database with `bd dolt status`. The project owns its Beads configuration. The server stores issue state and dependencies across sessions. A failed connection leaves issue state unverified until the server responds.

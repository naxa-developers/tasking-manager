---
id: KB-MAP-02
title: Reading the project page and selecting a task
status: published
priority: P0
authoritative: false
topics:
- how-to
- what-is
- role-capability-permissions
- negative-permissions
- preconditions
- states
inventory_rows:
- INV-015
- INV-016
- INV-017
- INV-018
sources:
- guide: retrieval/sources/learnosm-tm-user.json
- frontend: frontend/src/components/projectDetail/infoBox.js
- frontend: frontend/src/components/projectDetail/infoPanel.js
- frontend: frontend/src/components/taskSelection/map.js
- frontend: frontend/src/components/taskSelection/legend.js
- backend: backend/api/tasks/resources.py
- backend: backend/models/postgis/project.py
---

# Reading the project page and selecting a task

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

## How do I understand the project page?

The project page is organized into sections:

- **Description** — Why the project exists and what area it covers.
- **Instructions** — Exactly what to map, tagging guidance, what imagery to use, and the changeset comment to include.
- **Priority areas** — Highlighted polygons that indicate higher-priority zones within the overall area.
- **Activity** — Recent history of state changes on tasks.
- **Statistics** — Progress bars for mapped and validated percentages, plus totals.

Tip: Read the instructions fully, including the per-task notes if the project provides them, before selecting a task.

## How do I select a task?

On the Contribute tab you can either:

- **Pick a task on the map** — Click a task square to select it, or
- **Take a random task** — Let the system choose one for you.

If the project enforces random selection, you must use the random option and cannot choose freely.

## Task grid

Tasks are shown as a grid colored by state. A legend explains the colors for Ready, Mapped, Validated, and other states. Priority areas appear as a distinct overlay. You can filter or search tasks within the project by state.

For the meaning of each color and state, see [Task states and lifecycle](../general/03-task-states-and-lifecycle.md).

## Prerequisites

- The project must be published and visible to you. Private or draft projects may be hidden. See [Private projects and access control](../general/06-private-projects-and-access-control.md).
- You must meet any level, team, or license requirements the project sets. See [Roles and permissions — overview](../general/05-roles-and-permissions-overview.md).

## Permissions — who can select and who cannot

- **Who can:** Mappers who are permitted to map on that project. The checks include project published, license accepted if required, mapper level satisfied, team membership if required, private allowed-list if applicable, and no other lock held.
- **Who cannot:** Guests cannot select for mapping; mappers who already have a task locked cannot select another; mappers below the required level or not in a required team cannot select; mappers not on the allowed list for a private project cannot select.

When blocked, the interface shows a permission reason or you receive an error with a SubCode such as `UserAlreadyHasTaskLocked`, `PrivateProject`, `ProjectNotPublished`, or `UserNotAcceptedLicense`. See [Error codes and troubleshooting](../general/13-error-codes-and-troubleshooting.md).

## See also

- [Task states and lifecycle](../general/03-task-states-and-lifecycle.md)
- [Private projects and access control](../general/06-private-projects-and-access-control.md)
- [Mapping a task](./03-mapping-a-task.md)

## Sources

- LearnOSM Tasking Manager user guide, project detail and task selection components, and task resources.

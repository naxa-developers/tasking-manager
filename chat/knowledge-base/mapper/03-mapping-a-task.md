---
id: KB-MAP-03
title: 'Mapping a task: lock → edit → save → submit'
status: published
priority: P0
authoritative: false
topics:
- how-to
- role-capability-permissions
- negative-permissions
- preconditions
- states
- state-transitions
- restrictions
- troubleshooting
inventory_rows:
- INV-019
- INV-022
- INV-023
- INV-027
- INV-028
- INV-029
sources:
- guide: retrieval/sources/learnosm-tm-user.json
- guide: retrieval/sources/learnosm-remote.json
- backend: backend/services/mapping_service.py
- backend: backend/services/project_service.py
- backend: backend/models/postgis/statuses.py
- frontend: frontend/src/components/taskSelection/action.js
- frontend: frontend/src/components/taskSelection/changesetComment.js
---

# Mapping a task: lock → edit → save → submit

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

## Prerequisites

- You are logged in, the project is published and visible to you, and you satisfy any level, team, or license requirements (see [Roles and permissions — overview](../general/05-roles-and-permissions-overview.md)).
- You have no other task currently locked. You can only hold one lock at a time for mapping or validation.
- The task is in a mappable state (Ready or Invalidated). See [Task states and lifecycle](../general/03-task-states-and-lifecycle.md) for the authoritative list.

## Step 1 — Lock a task for mapping

Select a task as described in [Reading the project page and selecting a task](./02-project-page-and-task-selection.md) and choose Lock for mapping.

### Who can lock and who cannot

- **Who can:** Mappers who meet the prerequisites above and are permitted to map on that project. See the permission overview for the full decision tree.
- **Who cannot:** Guests; blocked users; users who have not accepted a required license; users below the required mapper level; users not in a required team; users not on the allowed list for a private project; users who already have a task locked. Mappers also cannot lock a task that is already locked by someone else or that is not in Ready/Invalidated. Each case returns a distinct SubCode (`UserAlreadyHasTaskLocked`, `InvalidTaskState`, etc.) — see [Error codes and troubleshooting](../general/13-error-codes-and-troubleshooting.md).

## Step 2 — Edit the mapping

The task remains locked while you edit. Save your edits regularly in your editor.

- Use the **changeset comment** suggested on the Instructions tab, keeping the project hashtag (for example `#hotosm-project-1234`). Add a brief note about what you did and the source you used. See [OSM concepts](./../general/02-osm-concepts-for-tasking-manager-users.md).
- Map exactly what the instructions ask for and apply tagging as described in your editor guidance.

For editor choice, imagery, presets, and GPX overlay, see [Editors and imagery](./04-editors-imagery-and-gpx.md).

## Step 3 — Submit after mapping

When you have saved to OpenStreetMap, return to the Tasking Manager and submit:

- **Mark as mapped** — Task is complete and ready for validation.
- **Mark as bad imagery** — The imagery prevents mapping (clouds, blur, no coverage). The task will be excluded from progress until a manager resets it.
- **Stop mapping** — Leave the task without marking it complete, optionally leaving a comment. The task returns to its prior state so someone else can work on it.

You can include a comment with your submission; if you mention another user with `@username` they will be notified.

### Splitting a task

If a task is very large, you may be offered a split option while it is locked for mapping by you. Splitting divides the task into smaller pieces. Tasks that are already small cannot be split. Splitting is only available while you hold the lock and the geometry is valid.

## Restrictions and edge cases

- You cannot merge tasks after they have been split.
- You must hold the lock to submit; submitting a task held by someone else fails with `TaskNotOwned` or `LockBeforeUnlocking`.
- Marking as Bad imagery still requires that you hold the mapping lock, just like marking as Mapped.

## See also

- [Task states and lifecycle](../general/03-task-states-and-lifecycle.md)
- [Editors and imagery](./04-editors-imagery-and-gpx.md)
- [Comments, task history, and managing your lock](./05-comments-history-and-lock-management.md)
- [Error codes and troubleshooting](../general/13-error-codes-and-troubleshooting.md)

## Sources

- LearnOSM Tasking Manager user and remote guides, mapping service, project service, status definitions, and task selection components.

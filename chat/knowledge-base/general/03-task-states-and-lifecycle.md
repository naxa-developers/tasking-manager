---
id: KB-GEN-03
title: Task states, transitions, and history (authoritative)
status: published
priority: P0
authoritative: true
topics:
- what-is
- states
- state-transitions
- preconditions
- restrictions
- troubleshooting
inventory_rows:
- INV-033
- INV-034
- INV-035
- INV-036
sources:
- backend: backend/models/postgis/statuses.py
- backend: backend/models/postgis/task.py
- backend: backend/services/stats_service.py
- frontend: frontend/src/components/taskSelection/legend.js
- guide: retrieval/sources/learnosm-tasking-manager.json
- wiki: retrieval/sources/osm-wiki-tasking-manager.json
---

# Task states, transitions, and history (authoritative)

This is the authoritative reference for task states in the Tasking Manager. Workflow guides link here instead of repeating the table.

## The eight task states

| State | What it means for you |
|---|---|
| **Ready** | No one is working on it yet. It can be locked for mapping. |
| **Locked for mapping** | Someone is actively mapping it. No one else can lock it. |
| **Mapped** | A mapper finished and marked it complete. Ready for validation. |
| **Locked for validation** | A validator is reviewing it. |
| **Validated** | A validator confirmed the mapping is satisfactory. |
| **Invalidated** | A validator found issues and sent it back. It can be mapped again. |
| **Bad imagery** | A mapper reported that the imagery prevents mapping (clouds, blur, no coverage). |
| **Split** | The original task was divided into smaller tasks and no longer appears as a single unit. |

## How tasks move between states

- **Ready or Invalidated → Locked for mapping** when a mapper locks a task that they are permitted to map and have no other lock.
- **Locked for mapping → Mapped, Bad imagery, or Ready** when the mapper submits after saving to OSM, reports bad imagery, or stops without completing (reverting to the prior state).
- **Mapped, Bad imagery, or Invalidated → Locked for validation** when a validator who is permitted to validate and who did not do the original mapping locks it.
- **Locked for validation → Validated or Invalidated** when the validator finishes review. Invalidated tasks return to the mapping queue.
- **Any locked task → prior state** if the mapper or validator stops without submitting.
- The system can also auto-release a stale lock, returning the task to its prior state. See [Comments, task history, and managing your lock](../../mapper/05-comments-history-and-lock-management.md).

All other transitions are not allowed. The interface only offers the actions that are valid for the current state.

## One-lock rule

You can only have **one task locked at a time** in total — mapping and validation share a single lock budget. Holding a mapping lock prevents you from locking another task for mapping *or* for validation until you finish or release the first lock, and vice-versa. The system checks your current locks before granting a new one. If you try to lock a second task you will receive `UserAlreadyHasTaskLocked` (403) and must finish or release the first lock.

## History and progress

### Task history

Every lock, state change, comment, extension, and automatic release is recorded in the **task history**, visible on the task. The history uses eight action types (authoritative `TaskAction` enumeration from `backend/models/postgis/task.py`):

| Action | What you see |
|---|---|
| **Locked for mapping** | You (or another mapper) locked the task to start mapping. |
| **Locked for validation** | A validator locked the task to start review. |
| **State change** | The task moved to a new state (for example Ready → Mapped, or Mapped → Validated). |
| **Comment** | Someone left a comment without changing the state; @-mentions may trigger a notification. |
| **Auto-unlocked for mapping** | The system released a stale mapping lock automatically, returning the task to its prior state. |
| **Auto-unlocked for validation** | The system released a stale validation lock automatically, returning the task to its prior state. |
| **Extended for mapping** | The mapper extended the lock duration while still holding it. |
| **Extended for validation** | The validator extended the lock duration while still holding it. |

You can follow a task's history to see who worked on it, what they did, and why it returned to the queue.

### Progress

Project-level progress bars and percentages are derived from task counts — mapped plus validated over total tasks minus bad imagery — not from manual edits. They update automatically when tasks change state.

## Restrictions and edge cases

- A task that has been split cannot be merged back together; the original task remains in the Split state and the new smaller tasks take its place.
- A task marked Bad imagery is excluded from the percent-mapped denominator until it is reset by a project manager.

## See also

- [Mapping a task](../../mapper/03-mapping-a-task.md)
- [Validating tasks](../../validator/01-validation-workflow.md)
- [Error codes and troubleshooting](./13-error-codes-and-troubleshooting.md)

## Sources

- Tasking Manager task model, validator and mapping services, and LearnOSM tasking guides.

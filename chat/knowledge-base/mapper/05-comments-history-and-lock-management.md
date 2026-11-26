---
id: KB-MAP-05
title: Comments, task history, and managing your lock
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
- troubleshooting
inventory_rows:
- INV-024
- INV-025
- INV-030
- INV-031
- INV-032
sources:
- guide: retrieval/sources/learnosm-tm-user.json
- backend: backend/services/mapping_service.py
- backend: backend/services/messaging/message_service.py
- backend: backend/models/postgis/task.py
- frontend: frontend/src/components/taskSelection/taskActivity.js
- frontend: frontend/src/components/taskSelection/extendSession.js
- frontend: frontend/src/components/comments
---

# Comments, task history, and managing your lock

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

## Task comments and @-mentions

From any task you can leave a comment without changing its state. Guests cannot comment.

If you mention another user with `@username` in a comment, that user receives a mention notification, unless they mentioned themselves or they have disabled that notification category. Use comments to explain what you did, ask for review, or respond to a validator's feedback.

Project-level questions and comments are similar but appear on the project's detail page. Any authenticated user who can view the project can post there; guests cannot.

### Task history

Each task shows a history of locks, state changes, comments, extensions, and automatic releases, in chronological order. Use this to understand who worked on the task and what happened, and to find validator feedback on tasks you previously mapped via the project activity or user history.

## Extending the lock

If you need more time while a task is locked by you for mapping or validation, you can extend the lock duration where the interface offers it. You must be the lock holder; extending a task locked by someone else fails. The extension is recorded in history.

## Auto-release

> **Needs verification — M-01:** Your lock can be released automatically if you do not submit in time. The system releases stale locks both when the project is next fetched and by a background job. The exact lock duration and background interval are configuration-dependent and have not been verified for this instance.

If your lock is auto-released, the task returns to the state it was in before you locked it.

## Leaving and resuming

While you have a task locked, it appears in your locked-tasks panel. You can resume mapping from there. You cannot resume a task locked by another user.

## Undoing the last action

If you or a validator made the most recent state change on a task, you may be able to undo it. What happens:

- Validated → returns to Mapped
- Bad imagery → returns to Ready
- Mapped → returns to Ready
- Otherwise, the previous state is restored from history

Undo is blocked if you were not the last actor and you are not a validator for that task.

## Permissions — who can do what

- **Who can comment:** Any authenticated user who can view the task/project.
- **Who cannot comment:** Guests.
- **Who can extend a lock:** The holder of a Locked for mapping or Locked for validation lock. Not the case for tasks you do not hold.
- **Who can undo:** The author of the last state change or a validator on that task.

## See also

- [Task states and lifecycle](../general/03-task-states-and-lifecycle.md)
- [Messages, notifications, and project Q&A](../general/09-communication-and-notifications.md)
- [Error codes and troubleshooting](../general/13-error-codes-and-troubleshooting.md)

## Sources

- Mapping and messaging services, task model and history, and task activity and session components.
